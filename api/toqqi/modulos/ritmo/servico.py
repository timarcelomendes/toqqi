"""O que as telas simples leem (docs/api-ritmo.md): as linhas dos clientes, um cliente, todos eles com busca, o que
disseram e o toque por conta própria."""
from collections import defaultdict
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.auditoria import registrar
from toqqi.core.db import em_conta
from toqqi.core.deps import Contexto
from toqqi.core.errors import AppError, nao_encontrado
from toqqi.core.filtros import inicio_do_dia
from toqqi.core.texto import sem_acento
from toqqi.modelos import (
    Acao,
    Conta,
    Contato,
    Decisao,
    Empresa,
    EmpresaHistorico,
    Envio,
    Formulario,
    Responsavel,
    Resposta,
)
from toqqi.modulos.conversas import servico as conversas
from toqqi.modulos.decisoes import ciclo, compras, configuracao, execucao, geracao
from toqqi.modulos.decisoes import servico as decisoes
from toqqi.modulos.decisoes.regras import IMA, NOTICIA
from toqqi.modulos.empresas import desfecho
from toqqi.modulos.envios.configuracao import obter as obter_envios
from toqqi.modulos.envios.configuracao import pre_condicoes
from toqqi.modulos.envios.fila import SAIU
from toqqi.modulos.envios.panorama import estado_do_automatico, panorama
from toqqi.modulos.formularios.logica import sem_citacoes
from toqqi.modulos.formularios.validacao import pergunta_principal, perguntas_respondiveis, tipo_nota_de
from toqqi.modulos.painel import servico as painel
from toqqi.modulos.respostas import temas
from toqqi.modulos.respostas.indicadores import bloco_nps
from toqqi.modulos.respostas.registro import renderizar
from toqqi.modulos.ritmo import leitura
from toqqi.modulos.ritmo.leitura import DIAS_CLIENTE, dia
from toqqi.modulos.whatsapp import franquia

MAX_HISTORIA = 40
MAX_CONTATOS = 20
POR_PAGINA = 60
MAX_TEMAS, VOZES_POR_PAGINA = 3, 12
MSG_ESPERA = "Este cliente já espera um toque. Dê o que está pronto."
MSG_SEM_CANAL = "Este contato não tem por onde ser procurado."


def linhas(ctx: Contexto) -> dict:
    with em_conta(ctx.conta_id) as s:
        return {**leitura.carteira(s, relogio.hoje()), "pesquisa": _como_anda(s, ctx),
                # 0041: a notícia que ainda falta contar (docs/api-conversas.md)
                "conversa": conversas.em_curso(s, relogio.agora()) if decisoes._decide_tudo(ctx) else None}


def _como_anda(s: Session, ctx: Contexto) -> dict | None:
    """A pesquisa, para a tela Hoje dizer o que falta: se está saindo, se alguma já saiu e se alguém respondeu."""
    if "envios.ver" not in ctx.permissoes:
        return None
    cfg = obter_envios(s, criar=False)
    return {"estado": estado_do_automatico(cfg, cfg.envios_ativos and pre_condicoes(s, cfg)["pronto"]),
            "mandada": s.scalar(select(select(Envio.id).where(Envio.tipo == "convite",
                                                              Envio.situacao.in_(SAIU)).exists())),
            "respondida": s.scalar(select(select(Resposta.id).where(Resposta.arquivada.is_(False)).exists()))}


# ---- a história de um cliente ---------------------------------------------------------------------------------------

def _toque_json(d: Decisao, quem: str | None, com: str | None, resolucao: str | None, hoje: date) -> dict:
    r = d.resultado or {}
    voltou = datetime.fromisoformat(r["voltou_em"]) if r.get("voltou_em") else None
    if d.tipo == NOTICIA:  # 0041: contada numa conversa; a frase diz qual foi
        return {"tipo": "noticia", "id": d.id, "dia": (hoje - dia(d.executada_em)).days, "quem": quem, "com": com,
                "canal": d.canal, "texto": d.texto, "frase": d.titulo, "conversa": d.conversa_id}
    return {"tipo": "toque", "id": d.id, "dia": (hoje - dia(d.executada_em)).days, "quem": quem, "com": com,
            "canal": d.canal, "texto": d.texto, "resolucao": resolucao,
            "voltou": r.get("voltou") if d.resultado else None,
            "voltou_em": (dia(voltou) - dia(d.executada_em)).days if voltou else None}


def _quem_disse(r: Resposta, contato: str | None) -> str | None:
    """Pelo ímã (0041), só se sabe quem foi quando a pessoa escreveu o nome."""
    return (r.respostas or {}).get("p_nome") if r.canal == IMA else contato


def _historia(s: Session, empresa_id: int, hoje: date) -> list[dict]:
    """O que ele disse, os toques que levou, os problemas resolvidos e as idas e vindas, do mais novo ao mais antigo."""
    itens = [{"tipo": "resposta", "id": r.id, "dia": (hoje - dia(r.data_resposta)).days, "quem": _quem_disse(r, nome),
              "nota": r.nota, "tipo_nota": r.tipo_nota, "grupo": r.grupo, "canal": r.canal,
              "texto": r.comentario_cliente.strip() or None}
             for r, nome in s.execute(
                 select(Resposta, Contato.nome).outerjoin(Contato, Contato.id == Resposta.contato_id)
                 .where(Resposta.empresa_id == empresa_id, Resposta.arquivada.is_(False))
                 .order_by(Resposta.data_resposta.desc(), Resposta.id.desc()).limit(MAX_HISTORIA))]
    com_toque = set()
    for d, quem, com, resolucao in s.execute(
            select(Decisao, Responsavel.nome, Contato.nome, Acao.resolucao)
            .outerjoin(Responsavel, Responsavel.id == Decisao.responsavel_id)
            .outerjoin(Contato, Contato.id == Decisao.contato_id).outerjoin(Acao, Acao.id == Decisao.acao_id)
            .where(Decisao.empresa_id == empresa_id, Decisao.situacao == "executada")
            .order_by(Decisao.executada_em.desc(), Decisao.id.desc()).limit(MAX_HISTORIA)):
        com_toque.add(d.acao_id)
        itens.append(_toque_json(d, quem, com, resolucao, hoje))
    for a, quem in s.execute(
            select(Acao, Responsavel.nome).outerjoin(Responsavel, Responsavel.id == Acao.responsavel_id)
            .where(Acao.empresa_id == empresa_id, Acao.situacao == "concluida", Acao.resolucao.is_not(None))
            .order_by(Acao.concluida_em.desc(), Acao.id.desc()).limit(MAX_HISTORIA)):
        if a.id not in com_toque and a.resolucao.strip():
            itens.append({"tipo": "resolvido", "id": a.id, "dia": (hoje - dia(a.concluida_em)).days, "quem": quem,
                          "texto": a.resolucao.strip()})
    for m in s.scalars(select(EmpresaHistorico).where(EmpresaHistorico.empresa_id == empresa_id,
                                                      EmpresaHistorico.tipo.in_(("perdida", "reativada")))):
        itens.append({"tipo": m.tipo, "id": m.id, "dia": (hoje - m.data).days,
                      "texto": desfecho.MOTIVOS.get(m.motivo)})
    # no mesmo dia, o toque aparece antes (mais novo) do que a resposta que o pediu
    return sorted(itens, key=lambda x: (x["dia"], x["tipo"] == "resposta", -x["id"]))[:MAX_HISTORIA]


def _contatos(s: Session, empresa_id: int) -> list[Contato]:
    return list(s.scalars(select(Contato).where(Contato.empresa_id == empresa_id)
                          .order_by(Contato.ativo.desc(), Contato.id).limit(MAX_CONTATOS)))


def _quem(ctx: Contexto) -> str:
    return ctx.usuario.get("nome") or "gestor"


def _pronto(s: Session, ctx: Contexto, cfg, empresa: Empresa, contato: Contato,
            agora: datetime) -> dict | None:
    """O toque pronto para este contato, na forma de uma decisão (sem gravar)."""
    v = geracao.montar_toque(s, s.get(Conta, ctx.conta_id), empresa, contato, _quem(ctx), agora)
    if v is None:
        return None
    r = s.get(Responsavel, v["responsavel_id"]) if v["responsavel_id"] else None
    d = Decisao(conta_id=ctx.conta_id, situacao="pendente", ajustada=False, **v)
    x = SimpleNamespace(Decisao=d, empresa_nome=empresa.nome, contato_nome=contato.nome,
                        contato_telefone=contato.telefone, contato_email=contato.email,
                        responsavel_nome=r.nome if r else None, responsavel_email=r.email if r else None,
                        responsavel_teams=r.teams_webhook if r else None)
    item = {**decisoes.item_json(s, x, ctx, cfg, agora), "grafico": None}
    if geracao.contato_recente(s, contato.id, agora):  # já recebeu uma mensagem há pouco: só por telefone
        item["canais"] = [c for c in item["canais"] if c["valor"] == "ligacao"]
        item["mensagens"] = {c: m for c, m in item["mensagens"].items() if c == "ligacao"}
        item["recente"] = True
    return item


def cliente(ctx: Contexto, empresa_id: int) -> dict:
    hoje, agora = relogio.hoje(), relogio.agora()
    with em_conta(ctx.conta_id) as s:
        e = s.get(Empresa, empresa_id)
        if e is None:
            raise nao_encontrado("Cliente não encontrado.")
        cfg = configuracao.obter(s, criar=False)
        linha = leitura.empresas(s, Empresa.id == empresa_id)[0]
        dias = compras._por_dia(s, hoje - timedelta(days=leitura.DIAS_RITMO), [empresa_id]).get(empresa_id, [])
        ultima = compras.ultima_nota(s)
        em_dia = ultima is None or (hoje - ultima).days <= compras.DIAS_NOTAS_EM_DIA
        c = leitura.cliente_json(linha, dias, hoje, em_dia, DIAS_CLIENTE,
                                 leitura.respostas(s, hoje, DIAS_CLIENTE, [empresa_id]).get(empresa_id, []),
                                 leitura.toques(s, hoje, DIAS_CLIENTE).get(empresa_id))
        espera = s.execute(decisoes._consulta().where(
            Decisao.empresa_id == empresa_id, *decisoes._vistas(ctx, cfg), *decisoes._pendentes(agora))
            .order_by(Decisao.valor_em_jogo.desc().nulls_last(), Decisao.id).limit(1)).one_or_none()
        marcado = s.execute(decisoes._consulta().where(
            Decisao.empresa_id == empresa_id, Decisao.situacao == "aceita", *decisoes._vistas(ctx, cfg))
            .order_by(Decisao.executar_em, Decisao.id).limit(1)).one_or_none()
        contatos = _contatos(s, empresa_id)
        ativa = e.ativa and e.perdida_em is None
        prontos = []
        if decisoes._decide_tudo(ctx) and ativa and espera is None and marcado is None:
            for contato in geracao.quem_ouve(s, empresa_id, agora)[0]:
                if (item := _pronto(s, ctx, cfg, e, contato, agora)) is not None:
                    prontos.append(item)
        pesquisas = [x.proximo_envio for x in contatos if x.ativo and x.recebe_pesquisas and x.proximo_envio]
        return {
            "hoje": hoje, "dias": DIAS_CLIENTE, "cliente": c,
            "empresa": {"id": e.id, "ativa": e.ativa, "perdida_em": e.perdida_em, "cliente_desde": e.cliente_desde,
                        "motivo_perda": desfecho.MOTIVOS.get(e.motivo_perda)},
            "historia": _historia(s, empresa_id, hoje),
            "decisao": decisoes._com_graficos(s, [decisoes.item_json(s, espera, ctx, cfg, agora)], agora)[0]
            if espera is not None else None,
            "marcado": decisoes.item_json(s, marcado, ctx, cfg, agora) if marcado is not None else None,
            "prontos": prontos,
            "pesquisa_em": max(hoje, min(pesquisas)) if pesquisas and obter_envios(s, criar=False).envios_ativos
            else None,
            "contatos": [{"id": x.id, "nome": x.nome, "telefone": x.telefone, "email": x.email, "ativo": x.ativo}
                         for x in contatos],
            "equipe": [{"id": r.id, "nome": r.nome, "tem_email": bool(r.email)} for r in s.scalars(
                select(Responsavel).order_by(Responsavel.nome, Responsavel.id).limit(decisoes.MAX_RESPONSAVEIS))],
        }


# ---- o toque por conta própria --------------------------------------------------------------------------------------

def dar_toque(ctx: Contexto, empresa_id: int, dados) -> tuple[dict, execucao.Execucao]:
    """Um toque sem esperar decisão do Toqqi: cria e já aceita, com os mesmos limites (quem saiu da lista e quem recebeu
    mensagem há menos de 14 dias só por telefone)."""
    agora = relogio.agora()
    with em_conta(ctx.conta_id) as s:
        e = s.get(Empresa, empresa_id, with_for_update=True)
        contato = s.get(Contato, dados.contato_id)
        if e is None or contato is None or contato.empresa_id != e.id:
            raise nao_encontrado("Cliente não encontrado.")
        if not e.ativa or e.perdida_em is not None or not contato.ativo:
            raise AppError(409, "inativo", "Este cliente está inativo.")
        if s.scalar(select(select(Decisao.id).where(
                Decisao.empresa_id == e.id, Decisao.tipo != NOTICIA, or_(Decisao.situacao == "aceita", *[
                    (Decisao.situacao == "pendente") & (Decisao.expira_em > agora)])).exists())):
            raise AppError(409, "ja_espera", MSG_ESPERA)
        v = geracao.montar_toque(s, s.get(Conta, ctx.conta_id), e, contato, _quem(ctx), agora)
        if v is None:
            raise AppError(422, "sem_canal", MSG_SEM_CANAL)
        d = Decisao(conta_id=ctx.conta_id, situacao="pendente", **v)
        s.add(d)
        s.flush()
        registrar(s, "toque_pedido", "info", {"decisao": d.id, "tipo": d.tipo}, usuario_id=ctx.usuario_id)
        return decisoes.aceitar_na_sessao(s, ctx, d, dados, configuracao.obter(s, criar=False), "tela")


# ---- todos os clientes, com busca -----------------------------------------------------------------------------------

def clientes(ctx: Contexto, busca: str, pagina: int) -> dict:
    """Todos os clientes, com o que diz como cada um está: primeiro quem pede um toque, depois quem mais compra. A busca
    acha pelo nome do cliente ou de um contato, com ou sem acento, e traz também quem não é mais cliente."""
    hoje, agora = relogio.hoje(), relogio.agora()
    procura = sem_acento(busca.strip()).lower()
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, criar=False)
        por = compras._por_dia(s, hoje - timedelta(days=leitura.DIAS_RITMO))
        em_dia = compras.quedas(s, hoje, por).motivo in (None, "sem_notas")
        falas, dados = leitura.respostas(s, hoje, leitura.DIAS), leitura.toques(s, hoje, leitura.DIAS)
        pede = {}
        for x in s.execute(decisoes._consulta().where(
                Decisao.empresa_id.is_not(None), *decisoes._vistas(ctx, cfg), *decisoes._pendentes(agora))
                .order_by(Decisao.valor_em_jogo.desc().nulls_last(), Decisao.id)):
            pede.setdefault(x.Decisao.empresa_id, x.Decisao)
        contatos = defaultdict(list)
        if procura:
            for i, nome in s.execute(select(Contato.empresa_id, Contato.nome).where(
                    Contato.empresa_id.is_not(None)).order_by(Contato.ativo.desc(), Contato.id)):
                if procura in sem_acento(nome).lower():
                    contatos[i].append(nome)
        atuais = [Empresa.ativa.is_(True), Empresa.perdida_em.is_(None)]
        achados = []
        for e in leitura.empresas(s, *([] if procura else atuais)):
            if procura and procura not in sem_acento(e.nome).lower() and e.id not in contatos:
                continue
            r = leitura.cliente_json(e, por.get(e.id, []), hoje, em_dia, 0, falas.get(e.id, []), dados.get(e.id))
            d, ultima = pede.get(e.id), r["respostas"][0] if r["respostas"] else None
            achados.append({
                **{k: r[k] for k in ("id", "nome", "situacao", "passo", "proxima", "por_mes", "marcado")},
                "nota": ultima, "atual": True,
                "contato": contatos[e.id][0] if procura and procura not in sem_acento(e.nome).lower() else None,
                "pede": None if d is None else {"tipo": d.tipo, "sinal": (d.dados or {}).get("sinal"),
                                                "dias": (d.dados or {}).get("dias")}})
        if procura:
            vivos = set(s.scalars(select(Empresa.id).where(*atuais, Empresa.id.in_([c["id"] for c in achados]))))
            for c in achados:
                c["atual"] = c["id"] in vivos
        ordem = list(pede)
        achados.sort(key=lambda c: (not c["atual"], ordem.index(c["id"]) if c["id"] in pede else len(ordem),
                                    -(c["por_mes"] or 0), sem_acento(c["nome"]).lower(), c["id"]))
        inicio = (pagina - 1) * POR_PAGINA
        return {"hoje": hoje, "total": len(achados), "mais": len(achados) > inicio + POR_PAGINA,
                "clientes": achados[inicio:inicio + POR_PAGINA]}


# ---- o que eles disseram --------------------------------------------------------------------------------------------

HUMORES = {"feliz": ("promotor", "satisfeito"), "neutro": ("neutro",), "triste": ("detrator", "insatisfeito")}


def vozes(ctx: Contexto, humor: str | None, tema: str | None, pagina: int) -> dict:
    """As respostas dos últimos seis meses: quantos estão felizes, mais ou menos e tristes, do que os tristes falam e o
    que cada um escreveu. As contagens não mudam com o filtro."""
    hoje = relogio.hoje()
    base = [Resposta.conta_id == ctx.conta_id, Resposta.arquivada.is_(False), Resposta.grupo.is_not(None),
            Resposta.data_resposta >= inicio_do_dia(hoje - timedelta(days=DIAS_CLIENTE))]
    with em_conta(ctx.conta_id) as s:
        conta = {(tipo, grupo): n for tipo, grupo, n in s.execute(
            select(Resposta.tipo_nota, Resposta.grupo, func.count()).where(*base)
            .group_by(Resposta.tipo_nota, Resposta.grupo))}
        soma = {h: sum(n for (_, g), n in conta.items() if g in grupos) for h, grupos in HUMORES.items()}
        nps = bloco_nps(*(conta.get(("nps", g), 0) for g in ("promotor", "neutro", "detrator")))
        sq = select(func.unnest(Resposta.temas).label("tema")).where(
            *base, Resposta.grupo.in_(HUMORES["triste"])).subquery()
        citados = s.execute(select(sq.c.tema, func.count()).group_by(sq.c.tema)
                            .order_by(func.count().desc(), sq.c.tema).limit(MAX_TEMAS)).all()
        filtro = [*base, func.btrim(Resposta.comentario_cliente) != ""]
        if humor:
            filtro.append(Resposta.grupo.in_(HUMORES[humor]))
        if tema:
            filtro.append(Resposta.temas.any(tema))
        linhas_ = s.execute(select(Resposta, Contato.nome, Empresa.nome)
                            .outerjoin(Contato, Contato.id == Resposta.contato_id)
                            .outerjoin(Empresa, Empresa.id == Resposta.empresa_id).where(*filtro)
                            .order_by(Resposta.data_resposta.desc(), Resposta.id.desc())
                            .offset((pagina - 1) * VOZES_POR_PAGINA).limit(VOZES_POR_PAGINA + 1)).all()
        return {
            "hoje": hoje, "dias": DIAS_CLIENTE, "total": sum(soma.values()), "humores": soma,
            "nps": nps["valor"] if nps["total"] else None,
            "temas": [{"chave": t, "rotulo": temas.ROTULOS.get(t, t), "vezes": n} for t, n in citados],
            "mais": len(linhas_) > VOZES_POR_PAGINA,
            "vozes": [{"id": r.id, "dia": (hoje - dia(r.data_resposta)).days, "quem": _quem_disse(r, quem),
                       "nota": r.nota, "tipo_nota": r.tipo_nota, "canal": r.canal,
                       "texto": r.comentario_cliente.strip(),
                       "empresa": {"id": r.empresa_id, "nome": empresa} if r.empresa_id else None}
                      for r, quem, empresa in linhas_[:VOZES_POR_PAGINA]],
        }


# ---- a pesquisa -----------------------------------------------------------------------------------------------------

def pesquisa(ctx: Contexto) -> dict:
    """A pergunta que os clientes recebem, como eles a veem, a regra dos envios e o que sai no próximo dia de envio."""
    p, hoje = panorama(ctx), relogio.hoje()
    with em_conta(ctx.conta_id) as s:
        cfg, conta = obter_envios(s, criar=False), s.get(Conta, ctx.conta_id)
        f = s.get(Formulario, cfg.formulario_id) if cfg.formulario_id else None
        perguntas = perguntas_respondiveis(f.perguntas) if f is not None else []
        principal = pergunta_principal(perguntas)
        vista = principal or (perguntas[0] if perguntas else None)
        falta = next((i for i in pre_condicoes(s, cfg)["itens"] if not i["ok"]), None)
        sai = next((i for i, d in enumerate(p["agenda"]) if d["pesquisas"] or d["lembretes"]), None)
        return {
            "hoje": hoje,
            "pergunta": None if vista is None else {
                "texto": sem_citacoes(renderizar(vista["titulo"], {"empresa": conta.nome, "nome": "", "assunto": "",
                                                                   "referencia": ""}) or "", "…"),
                "tipo_nota": tipo_nota_de(principal), "formulario_id": f.id,
                "cor": (f.tema or {}).get("cor")},
            "estado": p["automatico"]["estado"],
            "falta": falta and {"mensagem": falta["mensagem"], "acao": falta["acao"]},
            "regra": {"intervalo_dias": cfg.intervalo_dias, "canal": cfg.canal, "lembretes": cfg.lembretes},
            "tem_whatsapp": franquia.disponivel(s) is not None,
            "pode_mudar": "configuracoes.gerenciar" in ctx.permissoes,
            "sai": None if sai is None else {"em": sai, "pesquisas": p["agenda"][sai]["pesquisas"],
                                             "lembretes": p["agenda"][sai]["lembretes"]},
            # a mesma conta do painel: de quem foi convidado nos últimos 90 dias, quantos responderam
            "respostas": painel._taxa_resposta(s, painel.Filtro(ctx.conta_id, hoje - timedelta(days=ciclo.DIAS - 1),
                                                                hoje, None, True)),
        }
