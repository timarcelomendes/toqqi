"""Etapa 5i: a saúde da carteira no Início (`GET /painel/saude`) e as renovações dos próximos 60 dias em Relatórios ›
Desfecho (`GET /relatorios/renovacoes`). A saúde de uma empresa e a da lista ficam em `empresas`."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select

from toqqi.core import relogio
from toqqi.core.db import em_conta, sem_jit
from toqqi.core.deps import Contexto, requer
from toqqi.modelos import Acao, Empresa, Responsavel, Resposta
from toqqi.modulos.acoes.regras import aberta
from toqqi.modulos.saude.calculo import saude_das_empresas
from toqqi.modulos.saude.regras import FAIXAS, RENOVACAO_DIAS

router = APIRouter(tags=["saude"])
ZERO = Decimal("0.00")
PESO = {"risco": 0, "atencao": 1, "saudavel": 2, "sem_dados": 3}
MAX_SUMINDO = 5
DETRATOR_RECENTE = 180  # dias: a nota baixa que explica o sumiço


def _ativas(s, grupo_id: int | None):
    consulta = select(Empresa.id, Empresa.nome, Empresa.valor_mensal, Empresa.renovacao_em, Empresa.responsavel_id,
                      Responsavel.nome).outerjoin(Responsavel, Responsavel.id == Empresa.responsavel_id)\
        .where(Empresa.ativa.is_(True))
    if grupo_id:
        consulta = consulta.where(Empresa.grupo_id == grupo_id)
    return s.execute(consulta).all()


@router.get("/painel/saude")
def carteira(grupo_id: int | None = None, ctx: Contexto = Depends(requer("painel.ver"))):
    """Quantas empresas ativas (e quanto de receita) em cada faixa agora, as renovações em Risco nos próximos 60 dias e
    os clientes sumindo (19/12/2026: o ritmo de compra pelas notas fiscais). Não usa o período: é o estado de hoje."""
    hoje = relogio.hoje()
    with em_conta(ctx.conta_id) as s:
        sem_jit(s)
        linhas = _ativas(s, grupo_id)
        saudes = saude_das_empresas(s, hoje, [x[0] for x in linhas])
        sumindo = _sumindo(s, linhas, saudes, hoje)
    faixas = {f: {"empresas": 0, "receita": ZERO} for f in FAIXAS}
    risco_renova = []
    for e_id, nome, valor, renovacao, _, _ in linhas:
        sd = saudes[e_id]
        faixas[sd["faixa"]]["empresas"] += 1
        faixas[sd["faixa"]]["receita"] += valor or ZERO
        if sd["faixa"] == "risco" and sd["renovacao"]:
            risco_renova.append({"empresa": {"id": e_id, "nome": nome}, "renovacao_em": renovacao,
                                 "dias": sd["renovacao"]["dias"], "valor_mensal": valor})
    risco_renova.sort(key=lambda r: r["dias"])
    return {"faixas": faixas, "empresas": len(linhas), "receita": sum((x[2] or ZERO for x in linhas), ZERO),
            "sem_valor": sum(1 for x in linhas if not x[2]),
            "renovacoes_em_risco": {"empresas": len(risco_renova),
                                    "receita": sum((r["valor_mensal"] or ZERO for r in risco_renova), ZERO),
                                    "primeira": risco_renova[0] if risco_renova else None},
            "sumindo": sumindo}


def _sumindo(s, linhas, saudes, hoje) -> dict:
    """Os clientes que pararam de comprar no ritmo de sempre (sumindo ou parou): quantos, quanto por mês e os
    MAX_SUMINDO primeiros. Primeiro os que deram nota baixa nos últimos DETRATOR_RECENTE dias (o porquê provável),
    depois os de maior valor. Cada um com o plano de ação aberto mais antigo, se houver."""
    alvos = [(e_id, nome, valor, resp_id, resp_nome) for e_id, nome, valor, _, resp_id, resp_nome in linhas
             if (saudes[e_id].get("compras") or {}).get("situacao") in ("sumindo", "parou")]
    if not alvos:
        return {"empresas": 0, "receita": ZERO, "parou": 0, "itens": []}
    ids = [a[0] for a in alvos]
    desde = datetime.combine(hoje - timedelta(days=DETRATOR_RECENTE), time(0), tzinfo=relogio.FUSO)
    detratores = {e: {"nota": nota, "comentario": comentario or None, "data": quando, "resposta_id": rid}
                  for e, nota, comentario, quando, rid in s.execute(
                      select(Resposta.empresa_id, Resposta.nota, Resposta.comentario_cliente, Resposta.data_resposta,
                             Resposta.id).distinct(Resposta.empresa_id)
                      .where(Resposta.empresa_id.in_(ids), Resposta.arquivada.is_(False), Resposta.tipo_nota == "nps",
                             Resposta.grupo == "detrator", Resposta.data_resposta >= desde)
                      .order_by(Resposta.empresa_id, Resposta.data_resposta.desc(), Resposta.id.desc()))}
    acoes = dict(s.execute(select(Acao.empresa_id, Acao.id).distinct(Acao.empresa_id)
                           .where(Acao.empresa_id.in_(ids), aberta())
                           .order_by(Acao.empresa_id, Acao.criada_em, Acao.id)).all())
    itens = []
    for e_id, nome, valor, resp_id, resp_nome in alvos:
        c = saudes[e_id]["compras"]
        itens.append({"empresa": {"id": e_id, "nome": nome}, "valor_mensal": valor, "situacao": c["situacao"],
                      "dias_sem_compra": c["dias_sem_compra"], "intervalo": c["intervalo"],
                      "ultima_compra": c["ultima_compra"],
                      "responsavel": {"id": resp_id, "nome": resp_nome} if resp_id else None,
                      "detrator": detratores.get(e_id), "acao_id": acoes.get(e_id)})
    itens.sort(key=lambda i: (i["detrator"] is None, -(i["valor_mensal"] or ZERO), -i["dias_sem_compra"]))
    return {"empresas": len(itens), "receita": sum((i["valor_mensal"] or ZERO for i in itens), ZERO),
            "parou": sum(1 for i in itens if i["situacao"] == "parou"), "itens": itens[:MAX_SUMINDO]}


@router.get("/relatorios/renovacoes")
def renovacoes(grupo_id: int | None = None, ctx: Contexto = Depends(requer("relatorios.ver"))):
    """Empresas ativas com renovação de 30 dias atrás até 60 dias à frente, com a saúde; as em Risco ou Atenção que
    renovam nos 60 dias (`destaque`) primeiro."""
    hoje = relogio.hoje()
    with em_conta(ctx.conta_id) as s:
        sem_jit(s)
        linhas = [x for x in _ativas(s, grupo_id)
                  if x[3] is not None and -30 <= (x[3] - hoje).days <= RENOVACAO_DIAS]
        saudes = saude_das_empresas(s, hoje, [x[0] for x in linhas])
    itens = []
    for e_id, nome, valor, renovacao, resp_id, resp_nome in linhas:
        sd = saudes[e_id]
        itens.append({"empresa": {"id": e_id, "nome": nome}, "renovacao_em": renovacao,
                      "dias": (renovacao - hoje).days, "valor_mensal": valor,
                      "responsavel": {"id": resp_id, "nome": resp_nome} if resp_id else None,
                      "saude": {"faixa": sd["faixa"], "nota": sd["nota"], "porques": sd["porques"][:2]},
                      "destaque": sd["destaque"]})
    itens.sort(key=lambda i: (not i["destaque"], PESO[i["saude"]["faixa"]] if i["destaque"] else 0, i["dias"]))
    return {"itens": itens, "resumo": {"empresas": len(itens),
                                       "receita": sum((i["valor_mensal"] or ZERO for i in itens), ZERO)}}
