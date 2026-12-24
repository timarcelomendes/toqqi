"""A linha de cada cliente (docs/api-ritmo.md): o que ele comprou, o que ele disse e os toques que levou, em dias atrás,
e quando deve comprar de novo. O ritmo é o mesmo que diz quem parou de comprar (`decisoes.compras`): a mediana dos dias
entre as compras.
"""
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import pairwise

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.filtros import inicio_do_dia
from toqqi.modelos import Decisao, Empresa, Responsavel, Resposta, Segmento
from toqqi.modulos.decisoes import compras
from toqqi.modulos.decisoes.regras import NOTICIA

DIAS, DIAS_CLIENTE = 120, 180
DIAS_RITMO = compras.DIAS_ATUAL + compras.DIAS_NORMAL
DIAS_VOLTOU = 45
DIAS_TRISTE = 45  # até quando a nota baixa mais recente ainda pesa
MAX_CLIENTES, MAX_FORA = 40, 15
SEM_LINHA = ("sumiu", "sem_compras")

Dias = list[tuple[date, Decimal]]


def dia(momento: datetime) -> date:
    return momento.astimezone(relogio.FUSO).date()


def ritmo(dias: Dias, hoje: date, em_dia: bool = True, voltou: bool = False) -> dict:
    """{situacao, passo, por_compra, proxima, por_mes}. Situação: no_ritmo, parou, caiu, voltou (depois de um toque, há
    menos de 45 dias: ainda não somou o de sempre), novo (ainda não dá para saber o costume), sumiu (parou há mais de
    120 dias) ou sem_compras. Com as notas da conta paradas (`em_dia` False), ninguém é acusado: a situação é
    indefinido."""
    if not dias:
        return {"situacao": "sem_compras", "passo": None, "por_compra": None, "proxima": None, "por_mes": None}
    tem_historico, queda = compras._avaliar(dias, hoje)
    passo = max(1, round(statistics.median((b[0] - a[0]).days for a, b in pairwise(dias)))) if len(dias) > 2 else None
    antigas = [v for d, v in dias if d <= hoje - timedelta(days=compras.DIAS_ATUAL)]
    parado = (hoje - dias[-1][0]).days
    if not em_dia:
        situacao = "indefinido"
    elif queda is not None:
        situacao = "voltou" if voltou and queda["sinal"] == "caiu" else queda["sinal"]
    elif parado > compras.DIAS_PAROU_MAX:
        situacao = "sumiu"
    else:
        situacao = "no_ritmo" if tem_historico else "novo"
    espera = passo is not None and situacao in ("no_ritmo", "caiu", "voltou", "novo") and parado <= 2 * passo
    return {"situacao": situacao, "passo": passo, "proxima": max(1, passo - parado) if espera else None,
            "por_compra": float(round(statistics.median(antigas or [v for _, v in dias]), 2)),
            "por_mes": float(queda["normal"]) if queda is not None else
            float(round(sum(antigas, Decimal(0)) / (compras.DIAS_NORMAL // 30), 2)) if tem_historico else None}


def compras_json(dias: Dias, hoje: date, janela: int) -> list[list]:
    """[[dias atrás, valor], …], da mais recente para a mais antiga."""
    return [[(hoje - d).days, float(round(v, 2))] for d, v in reversed(dias) if (hoje - d).days <= janela]


def empresas(s: Session, *condicoes) -> list:
    return s.execute(select(Empresa.id, Empresa.nome, Empresa.valor_mensal, Segmento.nome.label("segmento"),
                            Responsavel.id.label("responsavel_id"), Responsavel.nome.label("responsavel"))
                     .outerjoin(Segmento, Segmento.id == Empresa.segmento_id)
                     .outerjoin(Responsavel, Responsavel.id == Empresa.responsavel_id).where(*condicoes)).all()


def respostas(s: Session, hoje: date, janela: int, ids: list[int] | None = None) -> dict[int, list]:
    """{empresa: [[dias atrás, nota, tipo da nota], …]}, da mais recente para a mais antiga."""
    conds = [Resposta.empresa_id.is_not(None), Resposta.arquivada.is_(False), Resposta.nota.is_not(None),
             Resposta.data_resposta >= inicio_do_dia(hoje - timedelta(days=janela))]
    if ids is not None:
        conds.append(Resposta.empresa_id.in_(ids))
    por = defaultdict(list)
    for e, quando, nota, tipo in s.execute(select(Resposta.empresa_id, Resposta.data_resposta, Resposta.nota,
                                                  Resposta.tipo_nota).where(*conds)
                                           .order_by(Resposta.data_resposta.desc(), Resposta.id.desc())):
        por[e].append([(hoje - dia(quando)).days, nota, tipo])
    return por


def triste(falas: list) -> bool:
    """A última nota foi baixa (NPS até 6, satisfação até 2 de 5), há pouco."""
    if not falas or falas[0][0] > DIAS_TRISTE:
        return False
    _, nota, tipo = falas[0]
    return nota <= (2 if tipo == "csat" else 6)


def toques(s: Session, hoje: date, janela: int) -> dict[int, dict]:
    """{empresa: {dados: [dias atrás, …], marcado: dias à frente ou None, voltou: voltou a comprar há pouco}}: as
    decisões que saíram e a que tem hora para sair."""
    por = defaultdict(lambda: {"dados": [], "marcado": None, "voltou": False})
    for e, situacao, saiu, sai, resultado in s.execute(
            select(Decisao.empresa_id, Decisao.situacao, Decisao.executada_em, Decisao.executar_em, Decisao.resultado)
            .where(Decisao.empresa_id.is_not(None), Decisao.tipo != NOTICIA,
                   or_(and_(Decisao.situacao == "executada",
                            Decisao.executada_em >= inicio_do_dia(hoje - timedelta(days=janela))),
                       Decisao.situacao == "aceita"))
            .order_by(Decisao.executada_em.desc().nulls_first(), Decisao.id.desc())):
        if situacao == "executada":
            por[e]["dados"].append((hoje - dia(saiu)).days)
            volta = (resultado or {}).get("voltou_em")
            por[e]["voltou"] |= bool(volta) and (hoje - dia(datetime.fromisoformat(volta))).days <= DIAS_VOLTOU
        else:
            por[e]["marcado"] = max(0, (dia(sai) - hoje).days) if sai is not None else 0
    return por


def cliente_json(e, dias: Dias, hoje: date, em_dia: bool, janela: int, falas: list, dados: dict) -> dict:
    r = ritmo(dias, hoje, em_dia, bool(dados and dados["voltou"]))
    if e.valor_mensal is not None:
        r["por_mes"] = float(e.valor_mensal)
    return {"id": e.id, "nome": e.nome, "segmento": e.segmento,
            "responsavel": {"id": e.responsavel_id, "nome": e.responsavel} if e.responsavel_id else None, **r,
            "compras": compras_json(dias, hoje, janela), "respostas": falas,
            "toques": dados["dados"] if dados else [], "marcado": dados["marcado"] if dados else None}


def carteira(s: Session, hoje: date) -> dict:
    """As linhas de quem pede um toque hoje, dos maiores que saíram do ritmo e de quem mais compra, com quantos são os
    outros (`situacoes`) e quantos deles ainda estão tristes. Numa conta sem notas fiscais, quem ainda não disse nada
    completa a lista: a foto da turma começa cheia."""
    por = compras._por_dia(s, hoje - timedelta(days=DIAS_RITMO))
    leitura = compras.quedas(s, hoje, por)
    em_dia = leitura.motivo in (None, "sem_notas")
    falas, dados = respostas(s, hoje, DIAS), toques(s, hoje, DIAS)
    vez = set(s.scalars(select(Decisao.empresa_id).where(
        Decisao.empresa_id.is_not(None), Decisao.tipo != NOTICIA,
        or_(Decisao.situacao == "pendente", Decisao.situacao == "aceita",
            Decisao.decidida_em >= inicio_do_dia(hoje)))))
    todos = [cliente_json(e, por.get(e.id, []), hoje, em_dia, DIAS, falas.get(e.id, []), dados.get(e.id))
             for e in empresas(s, Empresa.ativa.is_(True), Empresa.perdida_em.is_(None))]
    todos.sort(key=lambda c: (-(c["por_mes"] or 0), c["nome"].lower(), c["id"]))
    com_linha = [c for c in todos if c["id"] in vez or c["compras"] or c["respostas"] or c["toques"]]
    com_linha = [c for c in com_linha if c["id"] in vez or c["situacao"] not in SEM_LINHA or c["respostas"]]
    primeiros = [c for c in com_linha if c["id"] in vez]
    fora = [c for c in com_linha if c["id"] not in vez and c["situacao"] in ("parou", "caiu")][:MAX_FORA]
    tristes = [c for c in com_linha if c["id"] not in vez and triste(c["respostas"])]
    mostra = {c["id"] for c in primeiros + fora}
    outros = [c for c in com_linha if c["id"] not in mostra and c["situacao"] not in ("parou", "caiu")]
    if leitura.motivo == "sem_notas":
        ja = {c["id"] for c in com_linha}
        outros += [c for c in todos if c["id"] not in ja]
    return {"hoje": hoje, "dias": DIAS, "motivo": leitura.motivo, "notas_ate": compras.ultima_nota(s),
            "total": len(todos), "situacoes": dict(Counter(c["situacao"] for c in todos)),
            "tristes": {"total": len(tristes), "nome": tristes[0]["nome"] if tristes else None},
            "clientes": primeiros + fora + outros[:max(0, MAX_CLIENTES - len(mostra))]}
