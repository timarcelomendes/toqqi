from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query

from toqqi.core.deps import Contexto, requer
from toqqi.modulos.decisoes.rotas import agendar_saida
from toqqi.modulos.ritmo import pontes, servico
from toqqi.modulos.ritmo.esquemas import ToqueIn

router = APIRouter(prefix="/ritmo", tags=["ritmo"])
VE = requer("contatos.ver")


@router.get("")
def linhas(ctx: Contexto = Depends(VE)):
    """A linha de cada cliente nos últimos 120 dias: compras, respostas, toques e a próxima compra esperada."""
    return servico.linhas(ctx)


@router.get("/clientes")
def clientes(busca: Annotated[str, Query(max_length=100)] = "", pagina: Annotated[int, Query(ge=1, le=1000)] = 1,
             ctx: Contexto = Depends(VE)):
    """Todos os clientes e como cada um está; com `busca`, os achados pelo nome deles ou de um contato."""
    return servico.clientes(ctx, busca, pagina)


@router.get("/vozes")
def vozes(humor: Literal["feliz", "neutro", "triste"] | None = None,
          tema: Annotated[str | None, Query(max_length=40)] = None,
          pagina: Annotated[int, Query(ge=1, le=1000)] = 1, ctx: Contexto = Depends(requer("respostas.ver"))):
    """O que eles disseram nos últimos seis meses."""
    return servico.vozes(ctx, humor, tema, pagina)


@router.get("/pesquisa")
def pesquisa(ctx: Contexto = Depends(requer("envios.ver"))):
    """A pergunta que os clientes recebem, a regra dos envios e o que sai no próximo dia."""
    return servico.pesquisa(ctx)


@router.get("/pontes")
def se_alguem_sair(ctx: Contexto = Depends(requer("contatos.ver", "decisoes.aceitar"))):
    """Quanto das compras só conhece uma pessoa da equipe, e quais clientes."""
    return pontes.ver(ctx)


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
