"""Clientes recuperados (19/12/2026, prioridade 3 de claude/toqqi-oportunidades.md): a receita que o Toqqi ajudou a
segurar, ao lado da indicação e da oferta, na "Receita gerada pelo Toqqi". Só existe para quem tem notas fiscais de um
ERP (`notas_fiscais`): é a compra que mostra que o cliente voltou.

- **Caso:** a primeira resposta com nota baixa (NPS detrator ou CSAT insatisfeito, não arquivada) de uma empresa no
  período, quando a empresa já tinha comprado antes dela (uma nota antes da resposta). Uma empresa conta uma vez por
  período (nos `meses`, uma vez por mês). O caso fica no dia da resposta, como a indicação fica no dia em que chegou.
- **Tratado:** uma ação da empresa concluída entre a resposta e 90 dias depois dela (`JANELA_TRATAR`).
- **Voltou a comprar:** uma nota até 60 dias (`JANELA_VOLTA`) depois da conclusão da ação (tratado) ou da resposta (não
  tratado). Enquanto os 60 dias não acabam e não há nota, o caso fica "em aberto" e não entra nas taxas.
- **Recuperado:** tratado que voltou a comprar e não está perdido hoje. A receita recuperada é a soma do valor mensal
  de hoje dessas empresas.

As duas taxas (tratados e não tratados que voltaram) ficam lado a lado para a conta ser honesta: se quase todos voltam
de qualquer jeito, a tela mostra isso.
"""
from collections import defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from toqqi.core import relogio
from toqqi.core.filtros import entre_datas
from toqqi.core.relogio import FUSO
from toqqi.modelos import Acao, Empresa, NotaFiscal, Resposta

JANELA_TRATAR = timedelta(days=90)
JANELA_VOLTA = timedelta(days=60)
MAX_ITENS = 5
BAIXA = Resposta.grupo.in_(("detrator", "insatisfeito"))


def _dia(d: datetime) -> date:
    return d.astimezone(FUSO).date()


def casos(s, conta_id: int, de: date | None, ate: date | None, por_mes: bool = False) -> list[dict]:
    """Um caso por empresa no período (ou por empresa e mês, com `por_mes`), na ordem das respostas."""
    linhas = s.execute(
        select(Resposta.id, Resposta.empresa_id, Resposta.data_resposta, Resposta.nota, Resposta.tipo_nota)
        .where(Resposta.conta_id == conta_id, Resposta.arquivada.is_(False), Resposta.empresa_id.is_not(None), BAIXA,
               *entre_datas(Resposta.data_resposta, de, ate),
               select(NotaFiscal.id).where(NotaFiscal.empresa_id == Resposta.empresa_id,
                                           NotaFiscal.emitida_em < Resposta.data_resposta).exists())
        .order_by(Resposta.data_resposta, Resposta.id)).all()
    vistos, primeiros = set(), []
    for r in linhas:
        chave = (r.empresa_id, _dia(r.data_resposta).strftime("%Y-%m")) if por_mes else r.empresa_id
        if chave not in vistos:
            vistos.add(chave)
            primeiros.append(r)
    if not primeiros:
        return []
    ids = list({r.empresa_id for r in primeiros})
    inicio = min(r.data_resposta for r in primeiros)
    concluidas = defaultdict(list)
    for empresa_id, quando, acao_id in s.execute(
            select(Acao.empresa_id, Acao.concluida_em, Acao.id)
            .where(Acao.empresa_id.in_(ids), Acao.situacao == "concluida", Acao.concluida_em >= inicio)
            .order_by(Acao.concluida_em, Acao.id)):
        concluidas[empresa_id].append((quando, acao_id))
    compras = defaultdict(list)
    for empresa_id, quando in s.execute(
            select(NotaFiscal.empresa_id, NotaFiscal.emitida_em)
            .where(NotaFiscal.empresa_id.in_(ids), NotaFiscal.emitida_em > inicio).order_by(NotaFiscal.emitida_em)):
        compras[empresa_id].append(quando)
    empresas = {e.id: e for e in s.scalars(select(Empresa).where(Empresa.id.in_(ids)))}
    agora = relogio.agora()
    saida = []
    for r in primeiros:
        acao = next(((q, a) for q, a in concluidas[r.empresa_id]
                     if r.data_resposta <= q <= r.data_resposta + JANELA_TRATAR), None)
        desde = acao[0] if acao else r.data_resposta
        volta = next((q for q in compras[r.empresa_id] if desde < q <= desde + JANELA_VOLTA), None)
        e = empresas[r.empresa_id]
        saida.append({
            "empresa_id": e.id, "empresa": e.nome, "valor_mensal": e.valor_mensal, "perdida": e.perdida_em is not None,
            "resposta_id": r.id, "data_resposta": r.data_resposta, "nota": r.nota, "tipo_nota": r.tipo_nota,
            "acao_id": acao[1] if acao else None, "tratado": acao is not None,
            "voltou_em": volta, "voltou": volta is not None,
            "em_aberto": volta is None and agora <= desde + JANELA_VOLTA,
        })
    return saida


def recuperado(c: dict) -> bool:
    return c["tratado"] and c["voltou"] and not c["perdida"]


def receita(lista: list[dict]) -> Decimal:
    return sum((Decimal(c["valor_mensal"] or 0) for c in lista if recuperado(c)), Decimal(0))


def resumo(lista: list[dict]) -> dict:
    """O bloco do panorama: a trilha (em risco → tratados → voltaram) e a comparação com os não tratados."""
    tratados = [c for c in lista if c["tratado"]]
    nao = [c for c in lista if not c["tratado"]]
    itens = sorted((c for c in lista if recuperado(c)), key=lambda c: -(c["valor_mensal"] or 0))[:MAX_ITENS]
    return {
        "em_risco": len(lista),
        "tratados": len(tratados),
        "voltaram": sum(c["voltou"] for c in tratados),
        "recuperados": sum(recuperado(c) for c in lista),
        "tratados_fechados": sum(not c["em_aberto"] for c in tratados),
        "nao_tratados": len(nao),
        "nao_tratados_voltaram": sum(c["voltou"] for c in nao),
        "nao_tratados_fechados": sum(not c["em_aberto"] for c in nao),
        "itens": [{"empresa": {"id": c["empresa_id"], "nome": c["empresa"]}, "valor_mensal": c["valor_mensal"],
                   "nota": c["nota"], "tipo_nota": c["tipo_nota"], "data_resposta": c["data_resposta"],
                   "voltou_em": c["voltou_em"], "acao_id": c["acao_id"]} for c in itens],
    }


def tem_notas(s, conta_id: int) -> bool:
    return bool(s.scalar(select(select(NotaFiscal.id).where(NotaFiscal.conta_id == conta_id).exists())))


def por_mes(lista: list[dict]) -> dict[str, Decimal]:
    meses: dict[str, Decimal] = defaultdict(Decimal)
    for c in lista:
        if recuperado(c):
            meses[_dia(c["data_resposta"]).strftime("%Y-%m")] += Decimal(c["valor_mensal"] or 0)
    return meses

