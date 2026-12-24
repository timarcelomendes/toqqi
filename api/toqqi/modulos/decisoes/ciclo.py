"""O ciclo do Toqqi em números (docs/api-decisoes.md §11): ouvir, entender, agir e resultado, cada um com o seu número
(o menu), os três gráficos do Início e a tela Resultado. Cada parte só com a permissão dela."""
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.db import em_conta
from toqqi.core.deps import Contexto
from toqqi.modelos import Assinatura, Decisao, Empresa, NotaFiscal
from toqqi.modulos.decisoes import configuracao, servico
from toqqi.modulos.decisoes.compras import _meses
from toqqi.modulos.decisoes.regras import JANELA_RESULTADO, PROPRIOS, ROTULOS_TIPO
from toqqi.modulos.painel import servico as painel
from toqqi.modulos.respostas.temas import ROTULOS

DIAS = 90
MESES = 6
MESES_RESULTADO = 12
MAX_MOTIVOS = 4
MIN_COMPARAR = 5


def _motivos(s: Session, f) -> list[dict]:
    """De que falam as reclamações dos últimos 90 dias: a parte de cada tema."""
    linhas = sorted(((t, rec) for t, _, _, rec in painel._mencoes(s, f.respostas()) if rec and t in ROTULOS),
                    key=lambda x: (-x[1], x[0]))
    total = sum(n for _, n in linhas)
    return [{"chave": t, "rotulo": ROTULOS[t], "reclamacoes": n, "pct": round(100 * n / total)}
            for t, n in linhas[:MAX_MOTIVOS]]


def _voltas(s: Session, hoje: date) -> list[dict]:
    """Quem voltou a comprar depois de uma decisão nos últimos 12 meses: uma vez por empresa, na primeira volta, com o
    maior valor em jogo."""
    desde = _meses(hoje, MESES_RESULTADO)[0]
    linhas = s.execute(select(Decisao.id, Decisao.tipo, Decisao.empresa_id, Empresa.nome, Decisao.valor_em_jogo,
                              Decisao.executada_em, Decisao.resultado)
                       .join(Empresa, Empresa.id == Decisao.empresa_id)
                       .where(Decisao.situacao == "executada", Decisao.resultado.is_not(None),
                              Decisao.resultado["voltou"].as_boolean().is_(True),
                              Decisao.resultado["perdida"].as_boolean().is_(False))
                       .order_by(Decisao.executada_em, Decisao.id)).all()
    por: dict[int, dict] = {}
    for x in linhas:
        em = datetime.fromisoformat(x.resultado["voltou_em"]).astimezone(relogio.FUSO).date()
        if em < desde:
            continue
        valor = Decimal(x.valor_em_jogo or 0)
        atual = por.get(x.empresa_id)
        if atual is None:
            por[x.empresa_id] = {
                "decisao_id": x.id, "tipo_rotulo": ROTULOS_TIPO[x.tipo], "valor": valor, "voltou_em": em,
                "empresa": {"id": x.empresa_id, "nome": x.nome},
                "conversa_em": x.executada_em.astimezone(relogio.FUSO).date()}
        else:
            atual["valor"] = max(atual["valor"], valor)
    return sorted(por.values(), key=lambda v: (v["voltou_em"], v["decisao_id"]), reverse=True)


def _por_mes(voltas: list[dict], hoje: date) -> list[dict]:
    """O valor por mês dos clientes que já tinham voltado ao fim de cada um dos últimos 6 meses."""
    return [{"mes": f"{m:%Y-%m}",
             "valor": sum((v["valor"] for v in voltas if v["voltou_em"].replace(day=1) <= m), Decimal(0))}
            for m in _meses(hoje, MESES)]


def ciclo(ctx: Contexto) -> dict:
    hoje = relogio.hoje()
    ve_painel, decide = "painel.ver" in ctx.permissoes, servico.PERMISSAO in ctx.permissoes
    ouvir = entender = resultado = nps = None
    with em_conta(ctx.conta_id) as s:
        if ve_painel:
            f = painel.Filtro(ctx.conta_id, hoje - timedelta(days=DIAS - 1), hoje, None, True)
            taxa = painel._taxa_resposta(s, f)
            ouvir = {"percentual": taxa["percentual"], "responderam": taxa["responderam"],
                     "convidados": taxa["convidados"]}
            entender = {"motivos": _motivos(s, f)}
            nps = [{"mes": x["mes"], "nps": x["nps"], "total": x["total"]}
                   for x in painel._evolucao_12m(s, f, hoje)[-MESES:]]
        agir = servico._resumo(s, ctx, configuracao.obter(s, criar=False), relogio.agora())
        if decide:
            voltas = _voltas(s, hoje)
            resultado = {"clientes": len(voltas), "valor": sum((v["valor"] for v in voltas), Decimal(0)),
                         "por_mes": _por_mes(voltas, hoje)}
    return {"ouvir": ouvir, "entender": entender, "resultado": resultado, "nps": nps,
            "agir": {"pendentes": agir["pendentes"], "valor_em_jogo": agir["valor_em_jogo"]}}


def _comparacao(s: Session, agora) -> dict | None:
    """Com conversa e sem conversa, na mesma régua: decisões de mais de 60 dias atrás e se houve alguma compra nos 60
    dias seguintes. Uma vez por empresa (a primeira decisão). None com menos de 5 de cada lado."""
    fim = func.coalesce(Decisao.executada_em, Decisao.decidida_em, Decisao.expira_em)
    linhas = s.execute(select(Decisao.empresa_id, Decisao.situacao, fim.label("fim")).where(
        Decisao.empresa_id.is_not(None), Decisao.situacao.in_(("executada", "recusada", "expirada")),
        Decisao.tipo.not_in(("retorno_concluido", *PROPRIOS)), fim <= agora - JANELA_RESULTADO)
        .order_by(fim, Decisao.id)).all()
    vistas, grupos = set(), {"com": [], "sem": []}
    for x in linhas:
        if x.empresa_id in vistas:
            continue
        vistas.add(x.empresa_id)
        grupos["com" if x.situacao == "executada" else "sem"].append(x)
    if min(len(g) for g in grupos.values()) < MIN_COMPARAR:
        return None
    saida = {}
    for nome, itens in grupos.items():
        voltaram = sum(bool(s.scalar(select(select(NotaFiscal.id).where(
            NotaFiscal.empresa_id == x.empresa_id, NotaFiscal.emitida_em > x.fim,
            NotaFiscal.emitida_em <= x.fim + JANELA_RESULTADO).exists()))) for x in itens)
        saida[nome] = {"total": len(itens), "voltaram": voltaram}
    return saida


def resultado(ctx: Contexto) -> dict:
    """A tela Resultado: quanto voltou, mês a mês, quem voltou, com conversa e sem, e o que ainda está em medição."""
    hoje, agora = relogio.hoje(), relogio.agora()
    with em_conta(ctx.conta_id) as s:
        voltas = _voltas(s, hoje)
        situacoes = Counter()
        for sit, medida in s.execute(select(Decisao.situacao, Decisao.resultado.is_not(None))
                                     .where(Decisao.tipo.not_in(PROPRIOS))):
            situacoes[sit] += 1
            situacoes["medindo"] += sit == "executada" and not medida
        tem_notas = bool(s.scalar(select(select(NotaFiscal.id).exists())))
        plano = None
        if "assinatura.gerenciar" in ctx.permissoes:
            a = s.execute(select(Assinatura.valor, Assinatura.ciclo).where(Assinatura.situacao == "ativa")
                          .order_by(Assinatura.id.desc()).limit(1)).first()
            if a is not None:
                plano = round(a.valor / 12, 2) if a.ciclo == "anual" else a.valor
        return {"valor": sum((v["valor"] for v in voltas), Decimal(0)), "clientes": len(voltas),
                "por_mes": _por_mes(voltas, hoje), "voltaram": voltas[:50], "medindo": situacoes["medindo"],
                "executadas": situacoes["executada"], "pendentes": situacoes["pendente"], "tem_notas": tem_notas,
                "comparacao": _comparacao(s, agora) if tem_notas else None, "plano_mensal": plano}
