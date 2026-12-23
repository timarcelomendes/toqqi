"""O que as notas fiscais do ERP contam sobre cada cliente (docs/api-decisoes.md §10): quem parou de comprar, quem está
comprando bem menos, e o gráfico do porquê (compras por mês) que acompanha a decisão.

Quem entra (`quedas`): empresa ativa, não perdida, com notas com valor em 3 meses ou mais entre 31 e 210 dias atrás. O
normal dela é a soma desses 180 dias ÷ 6.
- **parou:** nenhuma nota há 30 dias ou mais, e há pelo menos o dobro do intervalo de costume (a mediana entre os dias
  de compra); depois de 120 dias não é mais "parou agora". Em jogo: o normal por mês.
- **caiu:** os últimos 30 dias somam menos de 60% do normal, para quem compra pelo menos a cada 20 dias. Em jogo: o
  que falta para o normal.

O Toqqi só conclui algo com as notas em dia. Uma integração que caiu faria todos os clientes parecerem parados: sem
nenhuma nota da conta nos últimos 7 dias, ou quando mais da metade dos clientes (com 6 ou mais) aparece em queda ao
mesmo tempo, a lista volta vazia, com o motivo.
"""
import statistics
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.filtros import inicio_do_dia
from toqqi.modelos import Empresa, NotaFiscal

DIAS_ATUAL = 30
DIAS_NORMAL = 180
MIN_MESES = 3
DIAS_PAROU, DIAS_PAROU_MAX = 30, 120
FATOR_INTERVALO = 2
FATOR_QUEDA = Decimal("0.6")
FATOR_VOLTOU = Decimal("0.8")
MAX_INTERVALO_QUEDA = 20
DIAS_NOTAS_EM_DIA = 7
MIN_CLIENTES_GERAL = 6
MESES_GRAFICO = 6

DIA = cast(func.timezone(relogio.FUSO_NOME, NotaFiscal.emitida_em), Date)


@dataclass
class Queda:
    empresa_id: int
    nome: str
    sinal: str  # parou | caiu
    normal: Decimal  # por mês
    atual: Decimal  # últimos 30 dias
    valor: Decimal  # em jogo, por mês
    dias: int  # desde a última compra
    ultima_em: date
    intervalo: int  # dias entre compras, de costume


@dataclass
class Leitura:
    quedas: list[Queda]
    clientes: int  # com histórico para comparar
    motivo: str | None = None  # sem_notas | notas_paradas | queda_geral


def _por_dia(s: Session, de: date, empresa_ids: list[int] | None = None) -> dict[int, list[tuple[date, Decimal]]]:
    conds = [NotaFiscal.empresa_id.is_not(None), NotaFiscal.valor > 0, NotaFiscal.emitida_em >= inicio_do_dia(de)]
    if empresa_ids is not None:
        conds.append(NotaFiscal.empresa_id.in_(empresa_ids))
    por: dict[int, list] = {}
    for e, d, v in s.execute(select(NotaFiscal.empresa_id, DIA, func.sum(NotaFiscal.valor)).where(*conds)
                             .group_by(NotaFiscal.empresa_id, DIA).order_by(NotaFiscal.empresa_id, DIA)):
        por.setdefault(e, []).append((d, v))
    return por


def _avaliar(dias: list[tuple[date, Decimal]], hoje: date) -> tuple[bool, dict | None]:
    """(tem histórico para comparar, a queda ou None)."""
    corte = hoje - timedelta(days=DIAS_ATUAL)
    antes = [(d, v) for d, v in dias if d <= corte]
    if len({(d.year, d.month) for d, _ in antes}) < MIN_MESES:
        return False, None
    normal = sum((v for _, v in antes), Decimal(0)) / (DIAS_NORMAL // 30)
    atual = sum((v for d, v in dias if corte < d <= hoje), Decimal(0))
    ultima = max(d for d, _ in dias)
    parado = (hoje - ultima).days
    intervalo = round(statistics.median((b[0] - a[0]).days for a, b in zip(dias, dias[1:], strict=False)))
    base = {"normal": normal.quantize(Decimal(1)), "atual": atual, "dias": parado, "ultima_em": ultima,
            "intervalo": max(1, intervalo)}
    if parado >= max(DIAS_PAROU, FATOR_INTERVALO * intervalo):
        if parado > DIAS_PAROU_MAX:
            return False, None  # já não é cliente de agora
        return True, {**base, "sinal": "parou", "valor": base["normal"]}
    if intervalo <= MAX_INTERVALO_QUEDA and atual < normal * FATOR_QUEDA:
        return True, {**base, "sinal": "caiu", "valor": (normal - atual).quantize(Decimal(1))}
    return True, None


def ultima_nota(s: Session) -> date | None:
    """O dia da última nota com valor da conta."""
    return s.scalar(select(func.max(DIA)).where(NotaFiscal.valor > 0))


def quedas(s: Session, hoje: date, por: dict[int, list[tuple[date, Decimal]]] | None = None) -> Leitura:
    """Os clientes da conta que pararam ou caíram, de maior valor em jogo primeiro. `por`: as compras por dia dos
    últimos 210 dias, quando quem chama já leu."""
    ultima = ultima_nota(s)
    if ultima is None:
        return Leitura([], 0, "sem_notas")
    if por is None:
        por = _por_dia(s, hoje - timedelta(days=DIAS_ATUAL + DIAS_NORMAL))
    ativas = {e.id: e.nome for e in s.execute(select(Empresa.id, Empresa.nome).where(
        Empresa.id.in_(por), Empresa.ativa.is_(True), Empresa.perdida_em.is_(None)))} if por else {}
    lista, clientes = [], 0
    for empresa_id, dias in por.items():
        if empresa_id not in ativas:
            continue
        com_historico, q = _avaliar(dias, hoje)
        clientes += com_historico
        if q is not None and q["valor"] > 0:
            lista.append(Queda(empresa_id=empresa_id, nome=ativas[empresa_id], **q))
    if (hoje - ultima).days > DIAS_NOTAS_EM_DIA:
        return Leitura([], clientes, "notas_paradas")
    if clientes >= MIN_CLIENTES_GERAL and len(lista) * 2 > clientes:
        return Leitura([], clientes, "queda_geral")
    lista.sort(key=lambda q: (-q.valor, q.empresa_id))
    return Leitura(lista, clientes)


def queda_de(s: Session, empresa: Empresa, hoje: date) -> Queda | None:
    """A queda de uma empresa só, sem os limites da lista (um toque pedido pelo gestor não espera a leitura do dia)."""
    dias = _por_dia(s, hoje - timedelta(days=DIAS_ATUAL + DIAS_NORMAL), [empresa.id]).get(empresa.id)
    q = _avaliar(dias, hoje)[1] if dias else None
    ultima = ultima_nota(s)
    if q is None or q["valor"] <= 0 or ultima is None or (hoje - ultima).days > DIAS_NOTAS_EM_DIA:
        return None
    return Queda(empresa_id=empresa.id, nome=empresa.nome, **q)


# ---- o gráfico do porquê --------------------------------------------------------------------------------------------

def _meses(hoje: date, n: int) -> list[date]:
    meses = [hoje.replace(day=1)]
    while len(meses) < n:
        meses.insert(0, (meses[0] - timedelta(days=1)).replace(day=1))
    return meses


def graficos(s: Session, empresa_ids: list[int], hoje: date) -> dict[int, dict]:
    """{empresa: compras por mês dos últimos 6 meses, o normal dela e, como o mês atual ainda não acabou, quanto ela
    costuma ter comprado até este mesmo dia}. Só empresas com compras em 2 meses ou mais antes deste."""
    ids = sorted(set(empresa_ids))
    if not ids:
        return {}
    meses = _meses(hoje, MESES_GRAFICO)
    saida = {}
    for empresa_id, dias in _por_dia(s, meses[0], ids).items():
        soma = {m: Decimal(0) for m in meses}
        ate = {m: Decimal(0) for m in meses}
        for d, v in dias:
            m = d.replace(day=1)
            if m in soma:
                soma[m] += v
                ate[m] += v if d.day <= hoje.day else 0
        com_compra = [m for m in meses[:-1] if soma[m] > 0]
        if len(com_compra) < 2:
            continue
        base = [m for m in meses[:-1] if m >= com_compra[0]]  # não conta os meses de antes da primeira compra
        saida[empresa_id] = {
            "meses": [{"mes": f"{m:%Y-%m}", "valor": float(soma[m])} for m in meses if m >= com_compra[0]],
            "normal": float(round(sum(soma[m] for m in base) / len(base), 2)),
            "normal_ate_hoje": float(round(sum(ate[m] for m in base) / len(base), 2)),
            "ate": hoje.isoformat(), "ultima_em": dias[-1][0].isoformat(),
        }
    return saida


def voltou_ao_normal(s: Session, empresa_id: int, desde, ate, normal: float):
    """Quem tinha caído só "voltou" quando 30 dias seguidos, depois da conversa, somam 80% do normal. A hora da nota
    que completou, ou None."""
    alvo = Decimal(str(normal)) * FATOR_VOLTOU
    notas = s.execute(select(NotaFiscal.emitida_em, NotaFiscal.valor).where(
        NotaFiscal.empresa_id == empresa_id, NotaFiscal.valor > 0, NotaFiscal.emitida_em > desde,
        NotaFiscal.emitida_em <= ate).order_by(NotaFiscal.emitida_em)).all()
    for i, (em, _) in enumerate(notas):
        if sum((v for d, v in notas[:i + 1] if d > em - timedelta(days=DIAS_ATUAL)), Decimal(0)) >= alvo:
            return em
    return None


def achados(s: Session) -> dict:
    """O dinheiro em jogo que as notas já mostram, antes de qualquer resposta (o fim do "Começar")."""
    leitura = quedas(s, relogio.hoje())
    notas = s.scalar(select(func.count()).select_from(NotaFiscal)) or 0
    empresas = s.scalar(select(func.count()).select_from(Empresa).where(Empresa.ativa.is_(True))) or 0
    return {"empresas": empresas, "notas": notas, "comparaveis": leitura.clientes, "motivo": leitura.motivo,
            "clientes": len(leitura.quedas), "valor": sum((q.valor for q in leitura.quedas), Decimal(0)),
            "maiores": [{"empresa": {"id": q.empresa_id, "nome": q.nome}, "sinal": q.sinal, "valor": q.valor,
                         "dias": q.dias} for q in leitura.quedas[:3]]}
