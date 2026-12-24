"""O robô mora na API: a cada `ROBO_MINUTOS` (10 em produção, no render.yaml; 0 = desligado), as tarefas de
`toqqi.tarefas` rodam aqui dentro, numa thread, sem depender de ninguém de fora.

Por quê: a rotina do GitHub pedia uma rodada a cada 30 minutos e, de 10/11 a 22/12/2026, aconteceram 2,9 por dia; em
quatro dias úteis de dezembro, nenhuma no horário de envio. Ela continua de reserva (`POST /interno/tarefas`): acorda a
API se ela parar.

- **Uma rodada por vez:** a trava é do banco (`pg_try_advisory_lock`), numa conexão só dela, e vale também para a rota
  e para outra instância. Quem chega com a rodada em curso não espera: `{"ocupado": true}`. Se o processo morrer, a
  conexão cai e a trava se solta.
- **Cada tarefa decide se é hora de agir** (como sempre foi): rodar mais vezes não manda nada em dobro.
- `GET /saude` mostra a última rodada deste processo (`robo`), para o monitor externo ver se ele parou.
"""
import asyncio
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from toqqi import tarefas
from toqqi.core import relogio
from toqqi.core.config import config
from toqqi.core.db import engine

log = logging.getLogger("toqqi.robo")
TRAVA = "robo_das_tarefas"
PRIMEIRA = 45  # segundos depois de subir: a API abre antes, e o processo antigo (na troca de versão) já terminou
OCUPADO = {"ocupado": True}
_ultima: datetime | None = None


@contextmanager
def _vez() -> Iterator[bool]:
    """True para quem pegou a trava. A conexão fica presa até o fim da rodada, sem transação aberta."""
    with engine().connect().execution_options(isolation_level="AUTOCOMMIT") as c:
        chave = {"k": TRAVA}
        if not c.scalar(text("select pg_try_advisory_lock(hashtextextended(:k, 0))"), chave):
            yield False
            return
        try:
            yield True
        finally:
            c.execute(text("select pg_advisory_unlock(hashtextextended(:k, 0))"), chave)


def rodada() -> dict:
    """Uma rodada de todas as tarefas, ou `OCUPADO` se já há uma em curso."""
    global _ultima
    with _vez() as minha:
        if not minha:
            return dict(OCUPADO)
        resultado = tarefas.executar("tudo")
    _ultima = relogio.agora()
    return resultado


async def morar() -> None:
    """O laço, enquanto a API viver. Um erro não para o robô: a próxima rodada tenta de novo."""
    await asyncio.sleep(PRIMEIRA)
    while True:
        try:
            await run_in_threadpool(rodada)
        except Exception:  # noqa: BLE001 - o banco fora do ar, por exemplo
            log.exception("A rodada do robô não terminou; tento de novo em %s min.", config().ROBO_MINUTOS)
        await asyncio.sleep(config().ROBO_MINUTOS * 60)


def situacao() -> dict | None:
    """Para o GET /saude: de quantos em quantos minutos ele passa e quando passou por último (null: ainda não)."""
    if not config().ROBO_MINUTOS:
        return None
    return {"minutos": config().ROBO_MINUTOS, "ultima": _ultima.isoformat() if _ultima else None}
