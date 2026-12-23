from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from toqqi.core.deps import Contexto, requer
from toqqi.modulos.decisoes.rotas import agendar_saida
from toqqi.modulos.ritmo import servico
from toqqi.modulos.ritmo.esquemas import ToqueIn

router = APIRouter(prefix="/ritmo", tags=["ritmo"])
VE = requer("contatos.ver")


@router.get("")
def linhas(ctx: Contexto = Depends(VE)):
    """A linha de cada cliente nos últimos 120 dias: compras, respostas, toques e a próxima compra esperada."""
    return servico.linhas(ctx)


@router.get("/procurar")
def procurar(busca: Annotated[str, Query(max_length=100)] = "", ctx: Contexto = Depends(VE)):
    return servico.procurar(ctx, busca)


@router.get("/clientes/{empresa_id}")
def cliente(empresa_id: int, ctx: Contexto = Depends(VE)):
    """Seis meses de um cliente: a linha, a história, o toque que espera (ou um pronto para dar) e os contatos."""
    return servico.cliente(ctx, empresa_id)


@router.post("/clientes/{empresa_id}/toque", status_code=201)
def dar_toque(empresa_id: int, dados: ToqueIn, tarefas: BackgroundTasks,
              ctx: Contexto = Depends(requer("contatos.ver", "decisoes.aceitar"))):
    """Um toque por conta própria, em qualquer cliente ativo."""
    resultado, saida = servico.dar_toque(ctx, empresa_id, dados)
    agendar_saida(tarefas, ctx, dados, resultado, saida)
    return resultado
