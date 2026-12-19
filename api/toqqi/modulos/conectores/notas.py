"""Notas fiscais dos ERPs (19/12/2026, claude/toqqi-oportunidades.md): o valor mensal automático das empresas e a
pesquisa adiada ("enviar N dias depois da nota").

- `registrar`: grava a nota (aviso ou histórico) uma vez só por (conta, provedor, chave). A chave é a do ERP: no Bling,
  `nfe:<id>` ou `nfce:<id>` (a mesma no aviso e no histórico, então nada conta em dobro).
- `ligar_empresas`: liga as notas sem empresa à empresa do Toqqi pelo cliente no ERP (`cliente_externo`, ex.:
  `bling:123`): a empresa do contato com esse código ou, sem contato, a empresa com esse código.
- `recalcular`: valor mensal = soma das notas dos últimos 12 meses ÷ meses desde a primeira delas (no mínimo 3, no
  máximo 12; quem comprou uma vez ontem não vira um cliente do valor inteiro por mês). Só escreve na empresa sem
  valor ou com o valor já automático (`valor_mensal_auto`), nunca na perdida; a mudança vai para o histórico da empresa
  com a origem `notas`. Quem muda o valor à mão desliga o automático (gatilho `empresas_valor_manual`).
- `enviar_adiadas` (tarefa `conectores`): as pesquisas guardadas com `pesquisar_em` vencido saem pelo mesmo caminho do
  aviso (`integracoes.pesquisas.disparar`, com o `id_evento` da nota). Cada nota é marcada antes do envio: a pesquisa
  sai no máximo uma vez. Conector desligado, ou com "Pesquisar quando uma nota for emitida" desligado, descarta.
- `recalcular_diario` (tarefa `conectores`, a cada rodada): liga e recalcula as contas com notas (a janela de 12
  meses anda; só grava o que mudou). `atualizar_conta` também passa as indicações abertas cuja pessoa recebeu a
  primeira nota para "Virou cliente" (`crescimento.indicacoes.reconhecer_pelas_notas`).
"""
import math
from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.db import em_conta, modo_sistema
from toqqi.core.errors import AppError
from toqqi.modelos import Conector, Conta, Empresa, NotaFiscal
from toqqi.modulos.empresas.desfecho import marcar

JANELA = timedelta(days=365)
MESES_MIN, MESES_MAX = 3, 12
LOTE_ADIADAS = 200
DIAS_OPCOES = (0, 1, 2, 3, 5, 7, 10, 15)


def registrar(s: Session, *, provedor: str, chave: str, cliente_externo: str, emitida_em: datetime | None,
              valor: Decimal | None = None, numero: str | None = None, pesquisa: list[dict] | None = None,
              pesquisar_em: datetime | None = None) -> bool:
    """Grava a nota; False se ela já estava gravada (aviso repetido, ou já veio pelo histórico)."""
    nova = s.scalar(
        insert(NotaFiscal).values(provedor=provedor, chave=chave[:120], cliente_externo=cliente_externo[:120],
                                  numero=(str(numero)[:60] if numero else None), valor=valor,
                                  emitida_em=emitida_em or relogio.agora(), pesquisa=pesquisa,
                                  pesquisar_em=pesquisar_em if pesquisa else None)
        .on_conflict_do_nothing(constraint="notas_fiscais_conta_id_provedor_chave_key").returning(NotaFiscal.id))
    return nova is not None


def ligar_empresas(s: Session) -> None:
    s.execute(text("""
        WITH achadas AS (
            SELECT n.id, coalesce(
                (SELECT c.empresa_id FROM contatos c
                  WHERE c.codigo_externo = n.cliente_externo AND c.empresa_id IS NOT NULL ORDER BY c.id LIMIT 1),
                (SELECT e.id FROM empresas e WHERE e.codigo_externo = n.cliente_externo ORDER BY e.id LIMIT 1)
            ) AS empresa_id
              FROM notas_fiscais n
             WHERE n.empresa_id IS NULL
        )
        UPDATE notas_fiscais n SET empresa_id = a.empresa_id
          FROM achadas a
         WHERE n.id = a.id AND a.empresa_id IS NOT NULL
    """))


def valor_mensal(total: Decimal, primeira: datetime, agora: datetime) -> Decimal:
    meses = math.ceil(max((agora - primeira).days, 0) / 30.4375)
    meses = min(max(meses, MESES_MIN), MESES_MAX)
    return (Decimal(total) / meses).quantize(Decimal("0.01"))


def recalcular(s: Session, empresa_ids: list[int] | None = None) -> int:
    """Recalcula o valor mensal automático; devolve quantas empresas mudaram."""
    agora = relogio.agora()
    consulta = (select(NotaFiscal.empresa_id, func.sum(NotaFiscal.valor), func.min(NotaFiscal.emitida_em))
                .where(NotaFiscal.empresa_id.is_not(None), NotaFiscal.valor.is_not(None),
                       NotaFiscal.emitida_em >= agora - JANELA)
                .group_by(NotaFiscal.empresa_id))
    if empresa_ids is not None:
        if not empresa_ids:
            return 0
        consulta = consulta.where(NotaFiscal.empresa_id.in_(empresa_ids))
    novos = {e: valor_mensal(total, primeira, agora) for e, total, primeira in s.execute(consulta)}
    if not novos:
        return 0
    mudou = 0
    marcado = False
    for e in s.scalars(select(Empresa).where(Empresa.id.in_(list(novos)), Empresa.perdida_em.is_(None))
                       .order_by(Empresa.id)):
        if e.valor_mensal is not None and not e.valor_mensal_auto:
            continue  # alguém digitou o valor: manda o que foi digitado
        v = novos[e.id]
        if e.valor_mensal == v and e.valor_mensal_auto:
            continue
        if not marcado:
            marcar(s, "notas", None)
            marcado = True
        e.valor_mensal, e.valor_mensal_auto = v, True
        mudou += 1
    s.flush()
    return mudou


def atualizar_conta(conta_id: int, empresa_ids: list[int] | None = None) -> int:
    from toqqi.modulos.crescimento.indicacoes import reconhecer_pelas_notas
    with em_conta(conta_id) as s:
        ligar_empresas(s)
        mudou = recalcular(s, empresa_ids)
        reconhecer_pelas_notas(s)
        return mudou


def empresas_do_cliente(s: Session, cliente_externo: str) -> list[int]:
    ligar_empresas(s)
    return list(s.scalars(select(NotaFiscal.empresa_id).where(NotaFiscal.cliente_externo == cliente_externo,
                                                             NotaFiscal.empresa_id.is_not(None)).distinct()))


def recalcular_diario() -> dict:
    with modo_sistema() as s:
        contas = list(s.scalars(select(NotaFiscal.conta_id).distinct().order_by(NotaFiscal.conta_id)))
    mudou = 0
    for conta_id in contas:
        mudou += atualizar_conta(conta_id)
    return {"empresas_atualizadas": mudou}


def enviar_adiadas() -> dict:
    """As pesquisas adiadas que venceram. Devolve {enviadas, descartadas}."""
    from toqqi.modulos.envios.processamento import processar_lista
    from toqqi.modulos.integracoes.chave import ContextoIntegracao
    from toqqi.modulos.integracoes.esquemas import PesquisaIn
    from toqqi.modulos.integracoes import pesquisas

    agora = relogio.agora()
    with modo_sistema() as s:
        devidas = s.execute(select(NotaFiscal.conta_id, NotaFiscal.id)
                            .where(NotaFiscal.pesquisar_em <= agora, NotaFiscal.pesquisada_em.is_(None))
                            .order_by(NotaFiscal.pesquisar_em, NotaFiscal.id).limit(LOTE_ADIADAS)).all()
    por_conta: dict[int, list[int]] = defaultdict(list)
    for conta_id, nota_id in devidas:
        por_conta[conta_id].append(nota_id)
    enviadas = descartadas = 0
    envios: list = []
    for conta_id, ids in por_conta.items():
        with em_conta(conta_id) as s:
            conta_nome = s.scalar(select(Conta.nome))
            ligados = {p for p, o in s.execute(select(Conector.provedor, Conector.opcoes))
                       if (o or {}).get("pesquisar_ao_faturar")}
            notas = s.execute(select(NotaFiscal.id, NotaFiscal.provedor, NotaFiscal.pesquisa)
                              .where(NotaFiscal.id.in_(ids), NotaFiscal.pesquisada_em.is_(None))
                              .with_for_update(skip_locked=True)).all()
            s.execute(update(NotaFiscal).where(NotaFiscal.id.in_([n.id for n in notas]))
                      .values(pesquisada_em=agora))
        erros = []
        ci = ContextoIntegracao(conta_id=conta_id, conta_nome=conta_nome)
        for n in notas:
            if n.provedor not in ligados:
                descartadas += 1
                continue
            for pedido in n.pesquisa or []:
                try:
                    envios += pesquisas.disparar(ci, PesquisaIn(**pedido))[2]
                    enviadas += 1
                except (AppError, ValueError) as e:
                    erros.append((n.provedor, getattr(e, "mensagem", None) or str(e)))
        if erros:
            with em_conta(conta_id) as s:
                for provedor, msg in erros[-1:]:
                    c = s.scalar(select(Conector).where(Conector.provedor == provedor))
                    if c is not None:
                        c.erro = f"Nota emitida sem pesquisa: {msg}"[:300]
    if envios:
        processar_lista(envios)
    return {"enviadas": enviadas, "descartadas": descartadas}
