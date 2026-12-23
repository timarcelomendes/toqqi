"""As linhas dos clientes para as telas Hoje e do cliente, a busca e o toque por conta própria (docs/api-ritmo.md)."""
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from sqlalchemy import String, cast, or_, select
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.auditoria import registrar
from toqqi.core.db import em_conta
from toqqi.core.deps import Contexto
from toqqi.core.errors import AppError, nao_encontrado
from toqqi.modelos import Acao, Conta, Contato, Decisao, Empresa, EmpresaHistorico, Responsavel, Resposta
from toqqi.modulos.decisoes import compras, configuracao, execucao, geracao
from toqqi.modulos.decisoes import servico as decisoes
from toqqi.modulos.empresas import desfecho
from toqqi.modulos.envios.configuracao import obter as obter_envios
from toqqi.modulos.ritmo import leitura
from toqqi.modulos.ritmo.leitura import DIAS_CLIENTE, dia

MAX_HISTORIA = 40
MAX_CONTATOS = 20
MAX_ACHADOS = 8
MSG_ESPERA = "Este cliente já espera um toque. Dê o que está pronto."
MSG_SEM_CANAL = "Este contato não tem por onde ser procurado."


def linhas(ctx: Contexto) -> dict:
    with em_conta(ctx.conta_id) as s:
        return leitura.carteira(s, relogio.hoje())


# ---- a história de um cliente ---------------------------------------------------------------------------------------

def _toque_json(d: Decisao, quem: str | None, com: str | None, resolucao: str | None, hoje: date) -> dict:
    r = d.resultado or {}
    voltou = datetime.fromisoformat(r["voltou_em"]) if r.get("voltou_em") else None
    return {"tipo": "toque", "id": d.id, "dia": (hoje - dia(d.executada_em)).days, "quem": quem, "com": com,
            "canal": d.canal, "texto": d.texto, "resolucao": resolucao,
            "voltou": r.get("voltou") if d.resultado else None,
            "voltou_em": (dia(voltou) - dia(d.executada_em)).days if voltou else None}


def _historia(s: Session, empresa_id: int, hoje: date) -> list[dict]:
    """O que ele disse, os toques que levou, os problemas resolvidos e as idas e vindas, do mais novo ao mais antigo."""
    itens = [{"tipo": "resposta", "id": r.id, "dia": (hoje - dia(r.data_resposta)).days, "quem": nome, "nota": r.nota,
              "tipo_nota": r.tipo_nota, "grupo": r.grupo, "texto": r.comentario_cliente.strip() or None}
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
                Decisao.empresa_id == e.id, or_(Decisao.situacao == "aceita", *[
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


# ---- procurar -------------------------------------------------------------------------------------------------------

def procurar(ctx: Contexto, busca: str) -> dict:
    """Os clientes pelo nome deles ou de um contato (até 8, os de maior valor primeiro); sem busca, os maiores."""
    termo = f"%{busca.strip()}%"
    nome = cast(Empresa.nome, String)
    with em_conta(ctx.conta_id) as s:
        achou = dict(s.execute(
            select(Contato.empresa_id, Contato.nome).where(Contato.empresa_id.is_not(None), Contato.nome.ilike(termo))
            .order_by(Contato.id.desc()).limit(200)).all()) if busca.strip() else {}
        linhas_ = s.execute(select(Empresa.id, Empresa.nome).where(
            or_(nome.ilike(termo), Empresa.id.in_(achou)) if busca.strip() else Empresa.ativa.is_(True))
            .order_by(Empresa.ativa.desc(), Empresa.valor_mensal.desc().nulls_last(), nome, Empresa.id)
            .limit(MAX_ACHADOS)).all()
        return {"clientes": [{"id": i, "nome": n,
                              "contato": achou.get(i) if busca.strip().lower() not in n.lower() else None}
                             for i, n in linhas_]}
