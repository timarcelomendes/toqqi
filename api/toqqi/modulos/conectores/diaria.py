"""Sincronização diária do Omie, do RD Station CRM, do Pipedrive e do HubSpot (20/12/2026, antes de abrir para
clientes: até aqui só o Bling sincronizava sozinho, e os outros dependiam do botão "Sincronizar agora").

Tarefa `conectores`: cada conexão cuja última sincronização foi há mais de 24 h (ou nunca), fora do Plano Grátis
(que não tem integrações), roda a mesma sincronização do botão, em nome do sistema (sem usuário). Traz só quem falta:
nunca apaga nem sobrescreve. Uma conexão que falha guarda o erro nela (a tela mostra) e fica para a rodada seguinte.
Por rodada, no máximo LOTE conexões e TEMPO_MAX segundos: as que sobrarem ficam para a próxima rodada da tarefa. A
tentativa fica em `opcoes.diaria_em`, para uma conexão com erro (token trocado, por exemplo) não ser tentada a cada
rodada: ela volta só 24 h depois da última tentativa.
"""
import logging
import time
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select

from toqqi.core import relogio
from toqqi.core.db import em_conta, modo_sistema
from toqqi.core.deps import Contexto
from toqqi.core.errors import AppError
from toqqi.modelos import Conector, Conta
from toqqi.modulos.assinatura import gratis

log = logging.getLogger("toqqi.conectores.diaria")

INTERVALO = timedelta(hours=24)
LOTE = 10
TEMPO_MAX = 240.0  # segundos por rodada da tarefa


def _sincronizadores() -> dict:
    """provedor → função(ctx) que sincroniza (a mesma do botão)."""
    from toqqi.modulos.conectores import crm, servico, servico_omie

    return {
        servico.PROVEDOR: servico.sincronizar,
        servico_omie.PROVEDOR: servico_omie.sincronizar,
        crm.PIPEDRIVE.chave: lambda ctx: crm.sincronizar(ctx, crm.PIPEDRIVE),
        crm.HUBSPOT.chave: lambda ctx: crm.sincronizar(ctx, crm.HUBSPOT),
    }


def _contexto(conta_id: int, situacao: str) -> Contexto:
    return Contexto(usuario_id=None, conta_id=conta_id, sessao_id=uuid.UUID(int=0), email="", perfil="admin",
                    superadmin=False, permissoes=[], usuario={"nome": "Toqqi"}, conta={"situacao": situacao})


def _ultima(sincronizado_em: datetime | None, opcoes: dict | None) -> datetime | None:
    """A última sincronização ou tentativa automática, a mais recente."""
    tentativa = None
    try:
        tentativa = datetime.fromisoformat((opcoes or {}).get("diaria_em") or "")
    except ValueError:
        pass
    datas = [d for d in (sincronizado_em, tentativa) if d is not None]
    return max(datas) if datas else None


def _marcar_tentativa(conta_id: int, provedor: str, agora: datetime) -> None:
    with em_conta(conta_id) as s:
        c = s.scalar(select(Conector).where(Conector.provedor == provedor))
        if c is not None:
            c.opcoes = {**(c.opcoes or {}), "diaria_em": agora.isoformat()}


def sincronizar_diaria(agora: datetime | None = None) -> dict:
    """{feitas, falharam, adiadas}."""
    funcoes = _sincronizadores()
    agora = agora or relogio.agora()
    with modo_sistema() as s:
        todas = s.execute(
            select(Conector.conta_id, Conector.provedor, Conta.situacao, Conector.sincronizado_em, Conector.opcoes)
            .join(Conta, Conta.id == Conector.conta_id)
            .where(Conector.provedor.in_(list(funcoes)), Conta.situacao != gratis.GRATIS)).all()
    linhas = sorted(((_ultima(sinc, opcoes), conta_id, provedor, situacao)
                     for conta_id, provedor, situacao, sinc, opcoes in todas
                     if (_ultima(sinc, opcoes) or datetime.min.replace(tzinfo=agora.tzinfo)) <= agora - INTERVALO),
                    key=lambda x: (x[0] is not None, x[0] or agora, x[1]))
    feitas = falharam = 0
    inicio = time.monotonic()
    for i, (_, conta_id, provedor, situacao) in enumerate(linhas):
        if i >= LOTE or time.monotonic() - inicio > TEMPO_MAX:
            return {"feitas": feitas, "falharam": falharam, "adiadas": len(linhas) - i}
        _marcar_tentativa(conta_id, provedor, agora)
        try:
            funcoes[provedor](_contexto(conta_id, situacao))
            feitas += 1
        except AppError as e:  # o erro do provedor já ficou no conector (a tela mostra)
            falharam += 1
            log.info("sincronização diária de %s na conta %s não deu: %s", provedor, conta_id, e)
        except Exception:  # noqa: BLE001 - uma conta com problema não para as outras
            falharam += 1
            log.exception("sincronização diária de %s na conta %s", provedor, conta_id)
    return {"feitas": feitas, "falharam": falharam, "adiadas": 0}
