"""Decisões do Toqqi pela tela (docs/api-decisoes.md §2 e §7): a lista para decidir e a das tomadas, aceitar (como o
Toqqi decidiu ou ajustando), recusar com o motivo, a configuração (níveis, delegação, limites, pausa), as Regras da
casa e o Boletim do decisor. Também o aceite permanente e o e-mail "Para você decidir", na tarefa `decisoes`.

Quem vê e quem aceita: com `decisoes.aceitar` (o administrador tem todas; o gestor ganha por padrão), todas as
decisões da conta. Sem ela, só as dos tipos que o gestor delegou ao responsável, quando a pessoa é o responsável da
empresa (o e-mail do usuário é o do responsável) e pode tratar planos de ação (`acoes.tratar`).
"""
import logging
import statistics
import time as relogio_real
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import and_, false, func, or_, select, update
from sqlalchemy.orm import Session

from toqqi.core import email, relogio
from toqqi.core.auditoria import registrar
from toqqi.core.config import config
from toqqi.core.db import em_conta, modo_sistema
from toqqi.core.deps import Contexto
from toqqi.core.email import Link
from toqqi.core.errors import AppError, nao_encontrado
from toqqi.core.filtros import entre_datas, inicio_do_dia
from toqqi.core.paginacao import Pagina
from toqqi.modelos import Conta, Contato, Decisao, Empresa, RegraCasa, Responsavel, Usuario
from toqqi.modulos.assinatura.regras import liberada
from toqqi.modulos.decisoes import compras, configuracao, execucao, geracao
from toqqi.modulos.decisoes.regras import (
    AVISO_A_CADA,
    AVISO_ATE,
    AVISO_DAS,
    CAMADAS,
    CANAIS,
    DESFAZER_RECUSA,
    MAX_FOLGA,
    MAX_REGRAS,
    MAX_TEXTO,
    MIN_PARA_PERMANENTE,
    MOTIVOS,
    NIVEIS,
    ROTULOS_NIVEL,
    ROTULOS_TIPO,
    TIPOS,
    NOTICIA,
    PROPRIOS,
    TOQUE,
    celular,
    delegado,
    nivel,
    texto_pede_caso_a_caso,
)
from toqqi.modulos.envios.configuracao import provedor_ok

log = logging.getLogger("toqqi.decisoes")

PERMISSAO = "decisoes.aceitar"
MAX_PROXIMAS, MAX_PROXIMAS_PEDIDAS = 3, 20
MAX_RESPONSAVEIS = 50
MAX_LISTA_EMAIL = 5
MIN_TEXTO = 10
DIAS_BOLETIM = 90
MSG_EXPIRADA = "Esta decisão expirou: o prazo para decidir acabou."
MSG_DECIDIDA = "Esta decisão já foi decidida."
MSG_SEM_PERMISSAO = "Seu perfil não pode aceitar esta decisão."
TOMADAS = ("aceita", "recusada", "expirada", "executada", "falhou")


# ---- quem vê, quem aceita -------------------------------------------------------------------------------------------

def _decide_tudo(ctx: Contexto) -> bool:
    return PERMISSAO in ctx.permissoes


def _escopo(ctx: Contexto, cfg):
    """A condição das decisões que a pessoa vê (pede a junção com Responsavel); None = todas."""
    if _decide_tudo(ctx):
        return None
    tipos = [t for t in TIPOS if delegado(cfg, t)]
    if not tipos or "acoes.tratar" not in ctx.permissoes:
        return false()
    return and_(Decisao.tipo.in_(tipos), Responsavel.email == ctx.email)


def _pode_aceitar(ctx: Contexto, d: Decisao, cfg, email_responsavel: str | None) -> bool:
    if _decide_tudo(ctx):
        return True
    return (delegado(cfg, d.tipo) and "acoes.tratar" in ctx.permissoes and bool(email_responsavel)
            and email_responsavel.lower() == ctx.email.lower())


# ---- formato --------------------------------------------------------------------------------------------------------

def _consulta():
    return (select(Decisao, Empresa.nome.label("empresa_nome"), Contato.nome.label("contato_nome"),
                   Contato.telefone.label("contato_telefone"), Contato.email.label("contato_email"),
                   Responsavel.nome.label("responsavel_nome"), Responsavel.email.label("responsavel_email"),
                   Responsavel.teams_webhook.label("responsavel_teams"))
            .select_from(Decisao)
            .outerjoin(Empresa, Empresa.id == Decisao.empresa_id)
            .outerjoin(Contato, Contato.id == Decisao.contato_id)
            .outerjoin(Responsavel, Responsavel.id == Decisao.responsavel_id))


def _manchete(d: Decisao, empresa: str | None, contato: str | None, hoje: date) -> str:
    """O caso numa frase (o título da decisão diz o que fazer; a manchete, o que aconteceu)."""
    dados, quem = d.dados or {}, empresa or contato or "O cliente"
    if d.tipo == geracao.QUEDA:
        if dados.get("sinal") == "caiu" and dados.get("normal"):
            menos = round(100 * (1 - dados["atual"] / dados["normal"]))
            return f"{quem} está comprando {menos}% menos."
        dias = (hoje - date.fromisoformat(dados["ultima_em"])).days if dados.get("ultima_em") else None
        return f"{quem} não compra há {dias} dias." if dias else f"{quem} parou de comprar."
    if d.tipo == geracao.CONCLUIDO:
        return f"O problema de {quem} foi resolvido. Falta contar."
    if d.tipo in PROPRIOS:
        return f"{d.titulo}."
    if dados.get("ima"):
        return f"{quem} deu um toque."
    c = dados.get("compras") or {}
    frase = f"{quem} deu nota {dados['nota']}" if dados.get("nota") is not None else f"{quem} está insatisfeito"
    if c.get("anterior") and c["atual"] < c["anterior"] * 0.8:
        frase += f" e está comprando {round(100 * (1 - c['atual'] / c['anterior']))}% menos"
    return frase + "."


def _mensagens(s: Session, d: Decisao, contato: Contato, canais: list[str], responsavel: str | None,
               empresa: str | None) -> dict:
    """Para cada canal que serve, a mensagem que sai e as outras versões prontas: a tela mostra o texto certo ao trocar
    de canal, antes de aceitar."""
    conta_nome = s.scalar(select(Conta.nome).where(Conta.id == d.conta_id))
    v = {"nome": geracao.primeiro_nome(contato.nome), "empresa": conta_nome or "", "empresa_cliente": empresa or "",
         "representante": geracao.primeiro_nome(responsavel)}
    saida = {}
    for canal in canais:
        texto, assunto = geracao.modelo_mensagem(canal, bool(responsavel), d.tipo, d.dados or {})
        extras = geracao.variantes(canal, bool(responsavel), d.tipo, d.dados or {})
        saida[canal] = {"original": geracao.montar_texto(texto, v), "assunto": assunto,
                        **{k: geracao.montar_texto(t, v) for k, t in extras.items()}}
        if canal == d.canal:
            saida[canal].update(original=d.texto or saida[canal]["original"], assunto=d.assunto or assunto)
    return saida


def _com_graficos(s: Session, itens: list[dict], agora: datetime) -> list[dict]:
    ids = [i["empresa"]["id"] for i in itens if i["empresa"] and i["situacao"] == "pendente"]
    por = compras.graficos(s, ids, agora.astimezone(relogio.FUSO).date())
    for i in itens:
        i["grafico"] = por.get(i["empresa"]["id"]) if i["empresa"] and i["situacao"] == "pendente" else None
    return itens


def _ref(id_, nome):
    return {"id": id_, "nome": nome} if id_ is not None else None


def _na_folga(d: Decisao) -> bool:
    """O toque de agora, esperando os segundos em que ainda dá para desfazer."""
    return (d.situacao == "aceita" and d.executar_em is not None and d.decidida_em is not None
            and d.executar_em - d.decidida_em <= timedelta(seconds=MAX_FOLGA))


def item_json(s: Session, x, ctx: Contexto, cfg, agora: datetime) -> dict:
    d: Decisao = x.Decisao
    pendente = d.situacao == "pendente" and d.expira_em > agora
    contato = s.get(Contato, d.contato_id) if pendente and d.contato_id else None
    canais = geracao.canais_possiveis(s, contato, d.tipo) if pendente else []
    return {
        "id": d.id, "camada": d.camada, "camada_rotulo": CAMADAS[d.camada], "tipo": d.tipo,
        "tipo_rotulo": ROTULOS_TIPO[d.tipo], "titulo": d.titulo,
        "manchete": _manchete(d, x.empresa_nome, x.contato_nome, agora.astimezone(relogio.FUSO).date()),
        "porque": d.porque, "dados": d.dados,
        "valor_em_jogo": d.valor_em_jogo, "canal": d.canal, "canal_rotulo": CANAIS[d.canal],
        "canais": [{"valor": c, "rotulo": CANAIS[c]} for c in canais],
        # 0040: o número da conversa (wa.me), para quem dá o toque do próprio WhatsApp
        "celular": celular(x.contato_telefone) if "whatsapp" in canais else None,
        "mensagens": (_mensagens(s, d, contato, canais, x.responsavel_nome, x.empresa_nome) if contato else {}),
        "texto": d.texto, "assunto": d.assunto, "texto_origem": d.texto_origem,
        "escrevendo": d.ia_situacao == "pendente" and pendente,
        "alternativa": d.alternativa, "expira_em": d.expira_em,
        "situacao": "expirada" if d.situacao == "pendente" and not pendente else d.situacao,
        "ajustada": d.ajustada, "aceite": d.aceite, "decidida_por": d.decidida_por_nome, "decidida_em": d.decidida_em,
        "motivo_recusa": d.motivo_recusa, "motivo_rotulo": MOTIVOS.get(d.motivo_recusa) if d.motivo_recusa else None,
        "motivo_detalhe": d.motivo_detalhe, "executar_em": d.executar_em, "executada_em": d.executada_em,
        "erro": d.erro, "resultado": d.resultado, "criada_em": d.criada_em,
        "acao_id": d.acao_id, "resposta_id": d.resposta_id,
        "empresa": _ref(d.empresa_id, x.empresa_nome),
        "contato": ({"id": d.contato_id, "nome": x.contato_nome,
                     "telefone": x.contato_telefone if {"whatsapp", "ligacao"} & {d.canal, *canais} else None}
                    if d.contato_id else None),
        "responsavel": ({"id": d.responsavel_id, "nome": x.responsavel_nome, "tem_email": bool(x.responsavel_email),
                         "tem_teams": bool(x.responsavel_teams)} if d.responsavel_id else None),
        "link_whatsapp": (execucao.link_whatsapp(x.contato_telefone, d.texto)
                          if d.canal == "whatsapp" and (d.situacao == "executada" or _na_folga(d)) else None),
        "pede_caso_a_caso": texto_pede_caso_a_caso(d.texto, d.assunto) if pendente else False,
        "pode_desfazer": (d.situacao == "aceita" and d.executar_em is not None and d.executar_em > agora
                          and _pode_aceitar(ctx, d, cfg, x.responsavel_email)),
        "pode_aceitar": pendente and _pode_aceitar(ctx, d, cfg, x.responsavel_email),
    }


def _uma(s: Session, ctx: Contexto, decisao_id: int, cfg) -> dict:
    x = s.execute(_consulta().where(Decisao.id == decisao_id).execution_options(populate_existing=True)).one_or_none()
    if x is None:
        raise nao_encontrado("Decisão não encontrada.")
    agora = relogio.agora()
    return _com_graficos(s, [item_json(s, x, ctx, cfg, agora)], agora)[0]


def _vistas(ctx: Contexto, cfg) -> list:
    """As decisões que a pessoa vê nas listas e na fila. As notícias de uma conversa têm a tela delas."""
    escopo = _escopo(ctx, cfg)
    return [Decisao.conta_id == ctx.conta_id, Decisao.tipo != NOTICIA] + ([escopo] if escopo is not None else [])


def _pendentes(agora: datetime) -> list:
    return [Decisao.situacao == "pendente", Decisao.expira_em > agora]


def _resumo(s: Session, ctx: Contexto, cfg, agora: datetime) -> dict:
    conds = _vistas(ctx, cfg) + _pendentes(agora)
    n, valor = s.execute(_consulta().with_only_columns(func.count(), func.coalesce(func.sum(Decisao.valor_em_jogo), 0))
                         .where(*conds)).one()
    return {"pendentes": n, "valor_em_jogo": Decimal(valor), "pausado": cfg.pausado,
            "pode_configurar": _decide_tudo(ctx)}


# ---- lista, resumo, uma ---------------------------------------------------------------------------------------------

def listar(ctx: Contexto, aba: str, pg: Pagina) -> dict:
    agora = relogio.agora()
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, criar=False)
        conds = _vistas(ctx, cfg)
        if aba == "pendentes":
            conds += _pendentes(agora)
            ordem = [Decisao.valor_em_jogo.desc().nulls_last(), Decisao.expira_em, Decisao.id]
        else:
            conds.append(or_(Decisao.situacao.in_(TOMADAS), Decisao.expira_em <= agora))
            ordem = [func.coalesce(Decisao.decidida_em, Decisao.atualizada_em).desc(), Decisao.id.desc()]
        total = s.scalar(_consulta().with_only_columns(func.count()).where(*conds))
        linhas = s.execute(_consulta().where(*conds).order_by(*ordem).limit(pg.por_pagina).offset(pg.offset)).all()
        itens = _com_graficos(s, [item_json(s, x, ctx, cfg, agora) for x in linhas], agora)
        return {**pg.resultado(itens, total),
                "resumo": _resumo(s, ctx, cfg, agora)}


def resumo(ctx: Contexto, quantas: int = MAX_PROXIMAS) -> dict:
    """O cartão "Para você decidir" do Início e o número do menu: quantas, o valor em jogo e as de maior valor."""
    agora = relogio.agora()
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, criar=False)
        base = _resumo(s, ctx, cfg, agora)
        linhas = s.execute(_consulta().where(*_vistas(ctx, cfg), *_pendentes(agora))
                           .order_by(Decisao.valor_em_jogo.desc().nulls_last(), Decisao.expira_em, Decisao.id)
                           .limit(quantas)).all() if base["pendentes"] else []
        # quem pode falar com o cliente, para trocar na própria frase da decisão
        pessoas = s.execute(select(Responsavel.id, Responsavel.nome, Responsavel.email)
                            .order_by(Responsavel.nome, Responsavel.id).limit(MAX_RESPONSAVEIS)).all() \
            if linhas and _decide_tudo(ctx) else []
        return {**base, "proximas": _com_graficos(s, [item_json(s, x, ctx, cfg, agora) for x in linhas], agora),
                "responsaveis": [{"id": r.id, "nome": r.nome, "tem_email": bool(r.email)} for r in pessoas]}


def obter(ctx: Contexto, decisao_id: int) -> dict:
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, criar=False)
        x = s.execute(_consulta().where(Decisao.id == decisao_id, *_vistas(ctx, cfg))).one_or_none()
        if x is None:
            raise nao_encontrado("Decisão não encontrada.")
        agora = relogio.agora()
        return _com_graficos(s, [item_json(s, x, ctx, cfg, agora)], agora)[0]


# ---- aceitar e recusar ----------------------------------------------------------------------------------------------

def _decisao_para_decidir(s: Session, ctx: Contexto, decisao_id: int, cfg) -> Decisao:
    d = s.get(Decisao, decisao_id, with_for_update=True)
    if d is None:
        raise nao_encontrado("Decisão não encontrada.")
    email_resp = (s.scalar(select(Responsavel.email).where(Responsavel.id == d.responsavel_id))
                  if d.responsavel_id else None)
    if not _pode_aceitar(ctx, d, cfg, email_resp):
        if not _decide_tudo(ctx) and not (delegado(cfg, d.tipo) and email_resp
                                          and email_resp.lower() == ctx.email.lower()):
            raise nao_encontrado("Decisão não encontrada.")  # nem vê
        raise AppError(403, "sem_permissao", MSG_SEM_PERMISSAO)
    if d.situacao != "pendente":
        raise AppError(409, "ja_decidida", MSG_DECIDIDA)
    if d.expira_em <= relogio.agora():
        raise AppError(409, "expirada", MSG_EXPIRADA)
    return d


def _regra(s: Session, ctx: Contexto, texto: str | None, origem: str, d: Decisao | None) -> None:
    if not texto:
        return
    if (s.scalar(select(func.count()).select_from(RegraCasa)) or 0) >= MAX_REGRAS:
        raise AppError(422, "dados_invalidos", "Confira os campos destacados.",
                       {"regra": f"A conta já tem {MAX_REGRAS} regras da casa. Apague uma antes de guardar outra."})
    s.add(RegraCasa(texto=texto, origem=origem, tipo=d.tipo if d and d.tipo in TIPOS else None,
                    decisao_id=d.id if d else None,
                    criada_por=ctx.usuario_id, criada_em=relogio.agora()))
    s.flush()
    registrar(s, "regra_casa_criada", "info", {"origem": origem, "decisao": d.id if d else None},
              usuario_id=ctx.usuario_id)


def _invalido(campo: str, mensagem: str) -> AppError:
    return AppError(422, "dados_invalidos", "Confira os campos destacados.", {campo: mensagem})


def aceitar(ctx: Contexto, decisao_id: int, dados, origem: str = "tela") -> tuple[dict, execucao.Execucao]:
    """Aceita como o Toqqi decidiu ou com os ajustes (mensagem, assunto, canal). `origem`: tela | email (o link do
    e-mail "Para você decidir"). Devolve a decisão e o que sai depois do commit."""
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, criar=False)
        return aceitar_na_sessao(s, ctx, _decisao_para_decidir(s, ctx, decisao_id, cfg), dados, cfg, origem)


def aceitar_na_sessao(s: Session, ctx: Contexto, d: Decisao, dados, cfg,
                      origem: str) -> tuple[dict, execucao.Execucao]:
    agora = relogio.agora()
    contato = s.get(Contato, d.contato_id) if d.contato_id else None
    canal = dados.canal or d.canal
    if canal != d.canal and canal not in geracao.canais_possiveis(s, contato, d.tipo):
        raise _invalido("canal", "Este canal não serve para este contato.")
    texto = (dados.texto or "").strip()
    conta = s.get(Conta, ctx.conta_id)
    responsavel = s.get(Responsavel, d.responsavel_id) if d.responsavel_id else None
    empresa = s.get(Empresa, d.empresa_id) if d.empresa_id else None
    antes = responsavel
    if dados.responsavel_id is not None and dados.responsavel_id != d.responsavel_id:
        responsavel = s.get(Responsavel, dados.responsavel_id) if _decide_tudo(ctx) else None
        if responsavel is None:
            raise _invalido("responsavel_id", "Escolha outra pessoa para falar com o cliente.")
    trocou = responsavel is not antes
    if not texto:
        if canal == d.canal and not trocou:
            texto = d.texto or ""
        elif canal == d.canal and antes is not None:  # a mesma mensagem, com o nome de quem vai falar
            texto = geracao.com_outro_nome(d.texto, antes, responsavel)
        else:  # trocou de canal sem escrever: o modelo do canal novo
            modelo, _ = geracao.modelo_mensagem(canal, responsavel is not None, d.tipo, d.dados or {})
            texto = geracao.montar_texto(modelo, geracao.valores(conta.nome, contato, responsavel, empresa))
    if canal in ("whatsapp", "email") and len(texto) < MIN_TEXTO:
        raise _invalido("texto", "Escreva a mensagem (pelo menos uma frase).")
    if len(texto) > MAX_TEXTO:
        raise _invalido("texto", f"Use no máximo {MAX_TEXTO} caracteres.")
    assunto = d.assunto
    if canal == "email":
        assunto = ((dados.assunto or "").strip() or d.assunto
                   or geracao.ASSUNTO_PADRAO.get(d.tipo, geracao.ASSUNTO_PADRAO[geracao.TIPO]))
    ajustada = texto != (d.texto or "") or canal != d.canal or trocou or (
        canal == "email" and assunto != d.assunto)
    if trocou:
        d.responsavel_id = responsavel.id
    if canal != d.canal or trocou:
        d.titulo = geracao._titulo(canal, responsavel, contato, empresa, d.tipo) if contato else d.titulo
    d.canal, d.texto, d.assunto = canal, texto, assunto
    d.ajustada, d.aceite = ajustada, "caso_a_caso"
    d.decidida_por, d.decidida_por_nome, d.decidida_em = ctx.usuario_id, ctx.usuario.get("nome"), agora
    d.ia_situacao = None if d.ia_situacao == "pendente" else d.ia_situacao
    d.atualizada_em = agora
    _regra(s, ctx, dados.regra, "ajuste", d)
    d.executar_em = execucao.adiar(dados.quando, agora)
    if d.executar_em is None and dados.folga:  # sai agora, com uns segundos para desfazer
        if motivo := execucao.impedimento(s, d, contato, agora):  # o que impede aparece na hora, não depois da folga
            execucao._falhar(d, motivo)
        else:
            d.executar_em = agora + timedelta(seconds=dados.folga)
    if d.situacao == "falhou":
        execucao_ = execucao.NADA
    elif d.executar_em is not None:  # para depois: a tarefa executa na hora marcada (e até lá dá para desfazer)
        d.situacao, execucao_ = "aceita", execucao.NADA
    else:
        execucao_ = execucao.executar(s, d, agora, ctx.email)
    registrar(s, "decisao_aceita", "sucesso",
              {"decisao": d.id, "tipo": d.tipo, "canal": d.canal, "ajustada": ajustada, "aceite": "caso_a_caso",
               "situacao": d.situacao, "origem": origem}, usuario_id=ctx.usuario_id)
    s.flush()
    return _uma(s, ctx, d.id, cfg), execucao_


def desfazer(ctx: Contexto, decisao_id: int) -> dict:
    """Volta atrás numa decisão aceita que ainda não saiu (marcada para depois, ou nos segundos de folga) ou recusada há
    menos de 10 minutos: ela espera o aceite de novo, por pelo menos mais um dia. O texto ajustado fica. O toque por
    conta própria não era uma decisão do Toqqi: ele some (`situacao: desfeita`)."""
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, criar=False)
        d = s.get(Decisao, decisao_id, with_for_update=True)
        email_resp = (s.scalar(select(Responsavel.email).where(Responsavel.id == d.responsavel_id))
                      if d is not None and d.responsavel_id else None)
        if d is None or not _pode_aceitar(ctx, d, cfg, email_resp):
            raise nao_encontrado("Decisão não encontrada.")
        agora = relogio.agora()
        nao_saiu = d.situacao == "aceita" and d.executar_em is not None and d.executar_em > agora
        if not nao_saiu and not (d.situacao == "recusada" and agora - d.decidida_em <= DESFAZER_RECUSA):
            raise AppError(409, "ja_saiu", "Esta decisão já saiu: não dá mais para desfazer.")
        registrar(s, "decisao_desfeita", "info", {"decisao": d.id, "tipo": d.tipo}, usuario_id=ctx.usuario_id)
        if d.tipo == TOQUE:
            antes = _uma(s, ctx, d.id, cfg)
            s.delete(d)
            return {**antes, "situacao": "desfeita", "pode_desfazer": False, "link_whatsapp": None}
        d.situacao, d.executar_em, d.aceite, d.ajustada = "pendente", None, None, False
        d.decidida_por = d.decidida_por_nome = d.decidida_em = d.motivo_recusa = d.motivo_detalhe = None
        d.expira_em = max(d.expira_em, agora + timedelta(days=1))
        d.atualizada_em = agora
        s.flush()
        return _uma(s, ctx, d.id, cfg)


def achados(ctx: Contexto) -> dict:
    with em_conta(ctx.conta_id) as s:
        return compras.achados(s)


def recusar(ctx: Contexto, decisao_id: int, dados) -> dict:
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, criar=False)
        d = _decisao_para_decidir(s, ctx, decisao_id, cfg)
        agora = relogio.agora()
        d.situacao, d.motivo_recusa, d.motivo_detalhe = "recusada", dados.motivo, dados.detalhe
        d.decidida_por, d.decidida_por_nome, d.decidida_em = ctx.usuario_id, ctx.usuario.get("nome"), agora
        d.ia_situacao = None if d.ia_situacao == "pendente" else d.ia_situacao
        d.atualizada_em = agora
        _regra(s, ctx, dados.regra, "recusa", d)
        registrar(s, "decisao_recusada", "info", {"decisao": d.id, "tipo": d.tipo, "motivo": dados.motivo},
                  usuario_id=ctx.usuario_id)
        s.flush()
        return _uma(s, ctx, d.id, cfg)


# ---- configuração e Regras da casa ----------------------------------------------------------------------------------

def _regras_json(s: Session) -> list[dict]:
    linhas = s.execute(select(RegraCasa, Usuario.nome).outerjoin(Usuario, Usuario.id == RegraCasa.criada_por)
                       .order_by(RegraCasa.criada_em, RegraCasa.id)).all()
    return [{"id": r.id, "texto": r.texto, "origem": r.origem, "tipo": r.tipo, "decisao_id": r.decisao_id,
             "criada_em": r.criada_em, "criada_por": nome} for r, nome in linhas]


def config_json(s: Session, cfg) -> dict:
    sem_ajuste = dict(s.execute(select(Decisao.tipo, func.count()).where(
        Decisao.aceite == "caso_a_caso", Decisao.ajustada.is_(False), Decisao.situacao.in_(("aceita", "executada")))
        .group_by(Decisao.tipo)).all())
    tipos = []
    for tipo, info in TIPOS.items():
        n = sem_ajuste.get(tipo, 0)
        nv = nivel(cfg, tipo)
        tipos.append({"tipo": tipo, "rotulo": info["rotulo"], "descricao": info["descricao"], "camada": info["camada"],
                      "nivel": nv, "delegar": delegado(cfg, tipo),
                      "permanente_por": (cfg.permanente_por or {}).get(tipo) if nv == "permanente" else None,
                      "aceitas_sem_ajuste": n, "sugerir_permanente": nv == "caso_a_caso" and n >= MIN_PARA_PERMANENTE})
    return {"pausado": cfg.pausado, "valor_caso_a_caso": cfg.valor_caso_a_caso, "max_por_dia": cfg.max_por_dia,
            "tipos": tipos, "niveis": [{"valor": v, "rotulo": ROTULOS_NIVEL[v]} for v in NIVEIS],
            "motivos": [{"valor": k, "rotulo": r} for k, r in MOTIVOS.items()],
            "min_para_permanente": MIN_PARA_PERMANENTE, "regras": _regras_json(s), "max_regras": MAX_REGRAS}


def ver_config(ctx: Contexto) -> dict:
    with em_conta(ctx.conta_id) as s:
        return config_json(s, configuracao.obter(s, criar=False))


def salvar_config(ctx: Contexto, dados) -> dict:
    campos = dados.model_fields_set
    with em_conta(ctx.conta_id) as s:
        cfg = configuracao.obter(s, travar=True)
        antes = config_json(s, cfg)
        if "pausado" in campos and dados.pausado is not None:
            cfg.pausado = dados.pausado
        if "valor_caso_a_caso" in campos:
            cfg.valor_caso_a_caso = dados.valor_caso_a_caso
        if "max_por_dia" in campos and dados.max_por_dia is not None:
            cfg.max_por_dia = dados.max_por_dia
        niveis, delegar, permanente = dict(cfg.niveis or {}), dict(cfg.delegar or {}), dict(cfg.permanente_por or {})
        for tipo, t in (dados.tipos or {}).items():
            if t.nivel is not None:
                if t.nivel == "permanente" and nivel(cfg, tipo) != "permanente":
                    permanente[tipo] = {"id": ctx.usuario_id, "nome": ctx.usuario.get("nome"),
                                        "em": relogio.agora().isoformat()}
                elif t.nivel != "permanente":
                    permanente.pop(tipo, None)
                niveis[tipo] = t.nivel
            if t.delegar is not None:
                delegar[tipo] = t.delegar
        cfg.niveis, cfg.delegar, cfg.permanente_por = niveis, delegar, permanente
        cfg.atualizado_em = relogio.agora()
        s.flush()
        depois = config_json(s, cfg)
        mudou = sorted(c for c in ("pausado", "valor_caso_a_caso", "max_por_dia") if depois[c] != antes[c])
        mudou += [f"{t['tipo']}.{k}" for t, a in zip(depois["tipos"], antes["tipos"], strict=True)
                  for k in ("nivel", "delegar") if t[k] != a[k]]
        if mudou:
            registrar(s, "config_decisoes", "atencao" if any(m.endswith(".nivel") for m in mudou) else "info",
                      {"campos": mudou, "niveis": {t["tipo"]: t["nivel"] for t in depois["tipos"]}},
                      usuario_id=ctx.usuario_id)
        return depois


def criar_regra(ctx: Contexto, dados) -> dict:
    with em_conta(ctx.conta_id) as s:
        if (s.scalar(select(func.count()).select_from(RegraCasa)) or 0) >= MAX_REGRAS:
            raise _invalido("texto", f"A conta já tem {MAX_REGRAS} regras da casa. Apague uma antes de criar outra.")
        s.add(RegraCasa(texto=dados.texto, origem="gestor", tipo=dados.tipo, criada_por=ctx.usuario_id,
                        criada_em=relogio.agora()))
        s.flush()
        registrar(s, "regra_casa_criada", "info", {"origem": "gestor"}, usuario_id=ctx.usuario_id)
        return {"regras": _regras_json(s)}


def remover_regra(ctx: Contexto, regra_id: int) -> dict:
    with em_conta(ctx.conta_id) as s:
        r = s.get(RegraCasa, regra_id)
        if r is None:
            raise nao_encontrado("Regra não encontrada.")
        s.delete(r)
        s.flush()
        registrar(s, "regra_casa_removida", "info", {"origem": r.origem}, usuario_id=ctx.usuario_id)
        return {"regras": _regras_json(s)}


# ---- Boletim do decisor ---------------------------------------------------------------------------------------------

def _contagens(linhas: list) -> dict:
    situacoes = Counter(x.situacao for x in linhas)
    decididas = [x for x in linhas if x.decidida_em is not None and x.aceite == "caso_a_caso"]
    horas = [(x.decidida_em - x.criada_em).total_seconds() / 3600 for x in decididas]
    aceitas = [x for x in linhas if x.aceite is not None]
    fechados = [x for x in linhas if x.resultado]
    recuperados = [x for x in fechados if x.resultado.get("voltou") and not x.resultado.get("perdida")]
    # o valor conta uma vez por empresa (o retorno ao detrator e o do plano concluído medem a mesma volta)
    por_empresa: dict = {}
    for x in recuperados:
        chave = ("empresa", x.empresa_id) if x.empresa_id is not None else ("decisao", id(x))
        por_empresa[chave] = max(por_empresa.get(chave, Decimal(0)), Decimal(x.valor_em_jogo or 0))
    return {
        "total": len(linhas),
        "pendentes": situacoes["pendente"],
        "aceitas": len(aceitas),
        "aceitas_permanente": sum(x.aceite == "permanente" for x in aceitas),
        "ajustadas": sum(x.ajustada for x in aceitas),
        "recusadas": situacoes["recusada"],
        "motivos": dict(Counter(x.motivo_recusa for x in linhas if x.motivo_recusa)),
        "expiradas": situacoes["expirada"],
        "executadas": situacoes["executada"],
        "falharam": situacoes["falhou"],
        "horas_ate_decidir": round(statistics.median(horas), 1) if horas else None,
        "resultados": {
            "fechados": len(fechados),
            "em_aberto": sum(x.situacao == "executada" and not x.resultado for x in linhas),
            "voltaram": sum(bool(x.resultado.get("voltou")) for x in fechados),
            "recuperados": len(recuperados),
            "valor_recuperado": sum(por_empresa.values(), Decimal(0)),
            "sem_compras": sum(bool(x.resultado.get("sem_compras")) for x in fechados),
        },
    }


def boletim(ctx: Contexto, de: date | None, ate: date | None) -> dict:
    hoje = relogio.hoje()
    ate = ate or hoje
    de = de or (ate - timedelta(days=DIAS_BOLETIM - 1))
    with em_conta(ctx.conta_id) as s:
        linhas = s.execute(select(Decisao.tipo, Decisao.situacao, Decisao.aceite, Decisao.ajustada,
                                  Decisao.motivo_recusa, Decisao.criada_em, Decisao.decidida_em,
                                  Decisao.valor_em_jogo, Decisao.resultado, Decisao.empresa_id)
                           .where(Decisao.tipo.not_in(PROPRIOS), *entre_datas(Decisao.criada_em, de, ate))).all()
    por_tipo = []
    for tipo, info in TIPOS.items():
        do_tipo = [x for x in linhas if x.tipo == tipo]
        por_tipo.append({"tipo": tipo, "rotulo": info["rotulo"], **_contagens(do_tipo)})
    return {"de": de, "ate": ate, **_contagens(linhas), "por_tipo": por_tipo,
            "motivos_rotulos": MOTIVOS}


# ---- prestação de contas (resumo semanal e relatório mensal) ----------------------------------------------------

DIAS_RESULTADO = 90
MAX_ITENS_PRESTACAO = 5


def _plural(n: int, um: str, varios: str) -> str:
    return f"{n} {um if n == 1 else varios}"


def _resultado_curto(resultado: dict | None, situacao: str) -> str:
    if situacao == "aceita":
        return "aceita, saindo no horário de envios"
    if situacao == "falhou":
        return "não saiu"
    if not resultado:
        return "medindo o resultado"
    if resultado.get("voltou"):
        voltou = datetime.fromisoformat(resultado["voltou_em"]).astimezone(relogio.FUSO)
        frase = f"voltou a comprar em {voltou:%d/%m}"
    elif resultado.get("sem_compras"):
        frase = "sem notas fiscais para medir"
    else:
        frase = "não voltou a comprar em 60 dias"
    if resultado.get("nota_depois") is not None:
        frase += f", nota seguinte {resultado['nota_depois']}"
    return frase


def prestacao(s: Session, de: date, ate: date) -> dict | None:
    """"O que o Toqqi decidiu e o que deu" no período (resumo semanal e relatório mensal), na sessão da conta: as
    decisões criadas no período e como foram decididas, o resultado das executadas nos 90 dias até o fim do período e
    as últimas executadas. None quando não há nada a contar."""
    linhas = s.execute(select(Decisao.situacao, Decisao.aceite, Decisao.ajustada)
                       .where(Decisao.tipo.not_in(PROPRIOS), *entre_datas(Decisao.criada_em, de, ate))).all()
    fim = inicio_do_dia(ate + timedelta(days=1))
    executadas = s.execute(select(Decisao.empresa_id, Decisao.valor_em_jogo, Decisao.resultado, Decisao.dados)
                           .where(Decisao.situacao == "executada", Decisao.tipo.not_in(PROPRIOS),
                                  Decisao.executada_em < fim,
                                  Decisao.executada_em >= fim - timedelta(days=DIAS_RESULTADO))).all()
    itens = s.execute(select(Decisao.id, Decisao.tipo, Decisao.canal, Decisao.situacao, Decisao.resultado,
                             Decisao.executada_em, Decisao.decidida_em, Empresa.nome, Contato.nome)
                      .outerjoin(Empresa, Empresa.id == Decisao.empresa_id)
                      .outerjoin(Contato, Contato.id == Decisao.contato_id)
                      .where(Decisao.situacao.in_(("aceita", "executada", "falhou")), Decisao.tipo.not_in(PROPRIOS),
                             *entre_datas(Decisao.decidida_em, de, ate))
                      .order_by(Decisao.decidida_em.desc(), Decisao.id.desc()).limit(MAX_ITENS_PRESTACAO)).all()
    if not linhas and not executadas and not itens:
        return None
    situacoes = Counter(x.situacao for x in linhas)
    aceitas = [x for x in linhas if x.aceite is not None]
    fechadas = [x for x in executadas if x.resultado]
    voltaram = [x for x in fechadas if x.resultado.get("voltou") and not x.resultado.get("perdida")]
    valor: dict = {}
    for i, x in enumerate(voltaram):
        chave = x.empresa_id if x.empresa_id is not None else f"d{i}"
        valor[chave] = max(valor.get(chave, Decimal(0)), Decimal(x.valor_em_jogo or 0))
    melhoraram = sum(1 for x in fechadas if x.resultado.get("nota_depois") is not None
                     and (x.dados or {}).get("nota") is not None
                     and x.resultado["nota_depois"] > (x.dados or {})["nota"])
    return {
        "de": de, "ate": ate, "total": len(linhas), "pendentes": situacoes["pendente"], "aceitas": len(aceitas),
        "ajustadas": sum(bool(x.ajustada) for x in aceitas),
        "permanente": sum(x.aceite == "permanente" for x in aceitas),
        "recusadas": situacoes["recusada"], "expiradas": situacoes["expirada"],
        "resultados": {"medidas": len(fechadas), "em_aberto": len(executadas) - len(fechadas),
                       "voltaram": len(voltaram), "valor_recuperado": sum(valor.values(), Decimal(0)),
                       "melhoraram": melhoraram,
                       "sem_compras": bool(fechadas) and all(x.resultado.get("sem_compras") for x in fechadas)},
        "itens": [{"id": x[0], "tipo_rotulo": TIPOS[x[1]]["rotulo"], "canal": CANAIS[x[2]],
                   "quem": " · ".join(n for n in (x[7], x[8]) if n) or "Cliente",
                   "data": (x[5] or x[6]).astimezone(relogio.FUSO).date(),
                   "resultado": _resultado_curto(x[4], x[3])} for x in itens],
    }


def frases_prestacao(p: dict) -> list[str]:
    """As frases da seção (as mesmas no e-mail e no PDF)."""
    frases = []
    if p["total"]:
        partes = []
        if p["aceitas"]:
            extra = [t for t in (_plural(p["ajustadas"], "com ajuste", "com ajustes") if p["ajustadas"] else "",
                                 f"{p['permanente']} pelo aceite permanente" if p["permanente"] else "") if t]
            partes.append(_plural(p["aceitas"], "aceita", "aceitas") + (f" ({', '.join(extra)})" if extra else ""))
        for chave, um, varios in (("recusadas", "recusada", "recusadas"), ("expiradas", "expirada", "expiradas"),
                                  ("pendentes", "esperando você", "esperando você")):
            if p[chave]:
                partes.append(_plural(p[chave], um, varios))
        juntas = ", ".join(partes[:-1]) + (" e " if len(partes) > 1 else "") + partes[-1] if partes else ""
        inicio = f"O Toqqi tomou {_plural(p['total'], 'decisão', 'decisões')}"
        frases.append(inicio + (f": {juntas}." if juntas else "."))
    r = p["resultados"]
    if r["medidas"]:
        if r["sem_compras"]:
            frase = (f"{_plural(r['medidas'], 'decisão fechou', 'decisões fecharam')} o resultado nos últimos 90 dias, "
                     "sem notas fiscais do ERP para medir as compras.")
        else:
            frase = f"Nos últimos 90 dias, {r['voltaram']} de {r['medidas']} clientes voltaram a comprar"
            frase += f" ({_reais(r['valor_recuperado'])}/mês recuperados)." if r["valor_recuperado"] else "."
        if r["melhoraram"]:
            frase += f" {_plural(r['melhoraram'], 'cliente deu', 'clientes deram')} uma nota melhor depois."
        frases.append(frase)
    if r["em_aberto"]:
        frases.append(f"{_plural(r['em_aberto'], 'decisão ainda está', 'decisões ainda estão')} em medição "
                      "(o Toqqi acompanha as compras por 60 dias).")
    return frases


def linha_item(x: dict) -> str:
    return f"{x['quem']} · {x['canal']} em {x['data']:%d/%m} · {x['resultado']}"


# ---- aceite permanente (tarefa) -------------------------------------------------------------------------------------

def aceitar_permanentes(so_da_conta: int | None = None) -> int:
    """Tarefa: as pendentes dos tipos com aceite permanente, com a mensagem pronta (a IA não está escrevendo), dentro do
    valor do aceite caso a caso e sem promessa no texto (desconto, prazo, reembolso…: essas esperam o gestor)."""
    agora = relogio.agora()
    if so_da_conta is not None:
        contas = [so_da_conta]
    else:
        with modo_sistema() as s:
            contas = list(s.scalars(select(Decisao.conta_id).where(
                Decisao.situacao == "pendente", Decisao.expira_em > agora).distinct()))
    total = 0
    for conta_id in contas:
        try:
            execucoes = []
            with em_conta(conta_id) as s:
                cfg = configuracao.obter(s, criar=False)
                tipos = [t for t in TIPOS if nivel(cfg, t) == "permanente"]
                if cfg.pausado or not tipos:
                    continue
                for d in s.scalars(select(Decisao).where(
                        Decisao.situacao == "pendente", Decisao.expira_em > agora, Decisao.tipo.in_(tipos),
                        or_(Decisao.ia_situacao.is_(None), Decisao.ia_situacao != "pendente"))
                        .order_by(Decisao.criada_em, Decisao.id).with_for_update(skip_locked=True)):
                    if cfg.valor_caso_a_caso is not None and (d.valor_em_jogo or 0) > cfg.valor_caso_a_caso:
                        continue
                    if texto_pede_caso_a_caso(d.texto, d.assunto):
                        continue
                    por = (cfg.permanente_por or {}).get(d.tipo) or {}
                    d.aceite, d.ajustada = "permanente", False
                    d.decidida_por, d.decidida_em = por.get("id"), agora
                    d.decidida_por_nome = f"{por.get('nome') or 'O gestor'} (aceite permanente)"
                    d.atualizada_em = agora
                    execucoes.append(execucao.executar(s, d, agora))
                    registrar(s, "decisao_aceita", "sucesso",
                              {"decisao": d.id, "tipo": d.tipo, "canal": d.canal, "ajustada": False,
                               "aceite": "permanente", "situacao": d.situacao})
                    total += 1
            for e in execucoes:
                execucao.despachar(e)
        except Exception:  # noqa: BLE001 - uma conta não derruba as outras
            log.exception("Decisões: falha no aceite permanente da conta %s", conta_id)
    return total


# ---- e-mail "Para você decidir" (tarefa) ----------------------------------------------------------------------------

def _url(caminho: str) -> str:
    return f"{config().FRONTEND_URL.rstrip('/')}{caminho}"


def _reais(v) -> str:
    return "R$ " + f"{Decimal(v or 0):,.0f}".replace(",", ".")


def _linha_email(x) -> str:
    valor = f"{_reais(x.valor_em_jogo)}/mês" if x.valor_em_jogo else None
    prazo = f"vale até {x.expira_em.astimezone(relogio.FUSO):%d/%m às %H:%M}"
    return " · ".join(p for p in (x.titulo, valor, prazo) if p)


def avisar_conta(conta_id: int, agora: datetime) -> int:
    """O e-mail "Para você decidir" de uma conta, se há decisões novas e o último saiu há 3 h ou mais. Devolve quantos
    e-mails saíram."""
    from toqqi.modulos.decisoes import link
    from toqqi.modulos.relatorios.emails import destinatarios_com_id

    with em_conta(conta_id) as s:
        conta = s.get(Conta, conta_id)
        if conta is None or not liberada(conta, agora):
            return 0
        cfg = configuracao.obter(s, travar=True)
        if cfg.pausado or (cfg.avisado_em is not None and agora - cfg.avisado_em < AVISO_A_CADA):
            return 0
        novas = list(s.scalars(select(Decisao.id).where(*_pendentes(agora), Decisao.avisada_em.is_(None))))
        if not novas:
            return 0
        n, valor = s.execute(select(func.count(), func.coalesce(func.sum(Decisao.valor_em_jogo), 0))
                             .where(*_pendentes(agora))).one()
        lista = s.execute(select(Decisao.id, Decisao.titulo, Decisao.valor_em_jogo, Decisao.expira_em)
                          .where(*_pendentes(agora))
                          .order_by(Decisao.valor_em_jogo.desc().nulls_last(), Decisao.expira_em, Decisao.id)
                          .limit(MAX_LISTA_EMAIL)).all()
        para = destinatarios_com_id(s, "recebe_decisoes", PERMISSAO)
        s.execute(update(Decisao).where(Decisao.id.in_(novas)).values(avisada_em=agora))
        cfg.avisado_em = agora
        conta_nome = conta.nome
    if not para:
        return 0
    assunto = ("1 decisão para você" if n == 1 else f"{n} decisões para você") + (
        f" ({_reais(valor)}/mês em jogo)" if valor else "")
    abertura = (("O Toqqi tomou uma decisão e espera o seu aceite." if n == 1 else
                 f"O Toqqi tomou {n} decisões e espera o seu aceite.") + " Nada sai sem você. Toque numa decisão para "
                "ver a mensagem e aceitar, sem precisar entrar.")
    rodape = (f"Você recebe este e-mail porque aceita as decisões do Toqqi na {conta_nome}. Os links são só seus: não "
              "encaminhe este e-mail. Para parar, desligue em Minha conta.", "Minha conta", _url("/minha-conta"))
    for usuario_id, destino in para:
        paragrafos = [abertura, *[Link(_linha_email(x), link.url(conta_id, x.id, usuario_id)) for x in lista]]
        if n > len(lista):
            paragrafos.append(f"E mais {n - len(lista)} no Toqqi.")
        email.enviar(destino, assunto, paragrafos, ("Decidir no Toqqi", _url("/inicio")), rodape,
                     conta_id=conta_id, tipo="decisao")
    return len(para)


def avisar_todas() -> int:
    agora = relogio.agora()
    hora = agora.astimezone(relogio.FUSO).hour
    if not (AVISO_DAS <= hora < AVISO_ATE) or not provedor_ok():
        return 0
    with modo_sistema() as s:
        contas = list(s.scalars(select(Decisao.conta_id).where(*_pendentes(agora), Decisao.avisada_em.is_(None))
                                .distinct()))
    total = 0
    for conta_id in contas:
        try:
            total += avisar_conta(conta_id, agora)
        except Exception:  # noqa: BLE001 - uma conta não derruba as outras
            log.exception("Decisões: falha no e-mail \"Para você decidir\" da conta %s", conta_id)
    return total


# ---- a tarefa -------------------------------------------------------------------------------------------------------

def _passo(nome: str, funcao, *args):
    try:
        return funcao(*args)
    except Exception as e:  # noqa: BLE001 - um passo com erro não para os outros
        from toqqi.core import erros

        log.exception("Decisões: o passo %s falhou.", nome)
        erros.registrar_excecao(e, "tarefa", f"decisoes.{nome}")
        return {"erro": type(e).__name__}


def executar_tarefa() -> dict:
    """Tarefa `decisoes`: expira as velhas, gera as novas, escreve as mensagens pela IA, aceita as de aceite permanente,
    executa as agendadas, mede os resultados e manda o e-mail "Para você decidir"."""
    inicio = relogio_real.monotonic()
    return {
        "expiradas": _passo("expirar", execucao.expirar),
        "criadas": _passo("gerar", geracao.gerar_todas),
        "textos": _passo("textos", geracao.escrever_pendentes, inicio),
        "permanentes": _passo("permanentes", aceitar_permanentes),
        "agendadas": _passo("agendadas", execucao.executar_agendadas),
        "resultados": _passo("resultados", execucao.medir_resultados),
        "emails": _passo("emails", avisar_todas),
    }
