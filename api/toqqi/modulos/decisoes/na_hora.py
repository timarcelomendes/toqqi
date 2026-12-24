"""O toque nasce na hora: a nota baixa (ou o toque que o cliente deu) vira decisão logo depois da resposta, sem esperar
a próxima rodada do robô. É a parte da tarefa `decisoes` que interessa a uma conta só: gerar, escrever a mensagem pela
IA, o aceite permanente e o e-mail "Para você decidir" (com os limites de sempre: no máximo um a cada 3 h, das 8h às
20h).

Quem grava a resposta usa `coletar_toques()` e agenda `gerar` depois do commit, como nos outros avisos. Um erro aqui não
estraga a resposta: a tarefa faz o mesmo na rodada seguinte.
"""
import logging
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.config import config
from toqqi.modelos import Resposta
from toqqi.modulos.respostas.eventos import GANCHOS_EDICAO

log = logging.getLogger("toqqi.decisoes")
_coletadas: ContextVar[set[int] | None] = ContextVar("contas_com_toque_na_hora", default=None)


@contextmanager
def coletar_toques() -> Iterator[set[int]]:
    """Junta as contas em que nasceu um plano de ação de nota baixa durante o bloco."""
    contas: set[int] = set()
    marca = _coletadas.set(contas)
    try:
        yield contas
    finally:
        _coletadas.reset(marca)


def marcar(conta_id: int) -> None:
    contas = _coletadas.get()
    if contas is not None:
        contas.add(conta_id)


def _ao_editar(s: Session, r: Resposta, antes: dict) -> None:
    """O toque que esperava acompanha a resposta: na mesma transação, com a mensagem refeita (e escrita de novo pela IA
    depois do commit)."""
    from toqqi.modulos.decisoes import geracao

    if (r.nota, r.comentario_cliente) != (antes["nota"], antes["comentario_cliente"]):
        geracao.reler_resposta(s, r)
        marcar(r.conta_id)


GANCHOS_EDICAO.append(_ao_editar)


def gerar(contas: Iterable[int]) -> None:
    """Depois do commit. Não levanta exceção."""
    from toqqi.modulos.decisoes import geracao, servico
    from toqqi.modulos.decisoes.regras import AVISO_ATE, AVISO_DAS
    from toqqi.modulos.envios.configuracao import provedor_ok

    if not config().TOQUE_NA_HORA:
        return
    for conta_id in contas:
        try:
            criadas = geracao.gerar_conta(conta_id)
            geracao.escrever_pendentes(conta_id=conta_id)
            if not criadas:  # só o recado mudou: a mensagem foi refeita, e não há o que avisar de novo
                continue
            servico.aceitar_permanentes(conta_id)
            agora = relogio.agora()
            if provedor_ok() and AVISO_DAS <= agora.astimezone(relogio.FUSO).hour < AVISO_ATE:
                servico.avisar_conta(conta_id, agora)
        except Exception:  # noqa: BLE001 - a tarefa tenta de novo
            log.exception("Decisões: o toque da conta %s não nasceu na hora; fica para a próxima rodada.", conta_id)
