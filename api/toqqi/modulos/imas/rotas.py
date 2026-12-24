from fastapi import APIRouter, BackgroundTasks, Depends, Request

from toqqi.core.deps import Contexto, requer
from toqqi.core.rate_limit import LIMITE_PUBLICO_ABRIR, LIMITE_RESPONDER_LINK, limiter
from toqqi.modulos.acoes.automatica import coletar_alertas, enviar_alertas
from toqqi.modulos.acoes.passos import coletar_passos, sugerir_passos
from toqqi.modulos.decisoes.na_hora import coletar_toques
from toqqi.modulos.decisoes.na_hora import gerar as gerar_toques
from toqqi.modulos.ia.servico import analisar as analisar_com_ia
from toqqi.modulos.ia.servico import coletar_analises
from toqqi.modulos.imas import servico
from toqqi.modulos.imas.esquemas import ImasIn, ToqueIn
from toqqi.modulos.integracoes.webhooks import coletar_entregas, entregar_lista
from toqqi.modulos.publico.servico import ip_hash

router = APIRouter(prefix="/imas", tags=["imas"])
router_publico = APIRouter(prefix="/publico/toque", tags=["publico"])


@router.get("")
def listar(ctx: Contexto = Depends(requer("contatos.ver"))):
    """Os clientes e o ímã de cada um."""
    return servico.listar(ctx)


@router.post("")
def garantir(dados: ImasIn, ctx: Contexto = Depends(requer("contatos.ver", "decisoes.aceitar"))):
    """Cria o código de quem ainda não tem (todos, ou só os da lista)."""
    return servico.garantir(ctx, dados.empresas)


@router.post("/{empresa_id}/trocar")
def trocar(empresa_id: int, ctx: Contexto = Depends(requer("contatos.ver", "decisoes.aceitar"))):
    return servico.trocar(ctx, empresa_id)


@router_publico.get("/{codigo}")
@limiter.limit(LIMITE_PUBLICO_ABRIR)
def abrir(request: Request, codigo: str):
    return servico.abrir(codigo)


@router_publico.post("/{codigo}", status_code=201)
@limiter.limit(LIMITE_RESPONDER_LINK)
def tocar(request: Request, codigo: str, dados: ToqueIn, tarefas: BackgroundTasks):
    """O cliente encostou no ímã e escolheu uma carinha."""
    with (coletar_entregas() as entregas, coletar_alertas() as alertas, coletar_analises() as analises,
          coletar_passos() as passos, coletar_toques() as toques):
        resultado = servico.tocar(codigo, dados, ip_hash(request.client.host if request.client else None))
    tarefas.add_task(gerar_toques, toques)  # primeiro o toque: é o que não pode esperar
    tarefas.add_task(enviar_alertas, alertas)
    tarefas.add_task(entregar_lista, entregas)
    tarefas.add_task(analisar_com_ia, analises)
    tarefas.add_task(sugerir_passos, passos)
    return resultado
