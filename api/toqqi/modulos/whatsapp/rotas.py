import json
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import PlainTextResponse

from toqqi.core.deps import Contexto, requer, requer_admin
from toqqi.core.errors import AppError
from toqqi.core.rate_limit import LIMITE_REGISTRO_WHATSAPP, limite_por_usuario, limiter
from toqqi.modulos.integracoes.webhooks import coletar_entregas
from toqqi.modulos.whatsapp import servico, webhook
from toqqi.modulos.whatsapp.esquemas import AlterarIn, ConectarIn, RegistrarIn, TesteIn

router = APIRouter(prefix="/integracoes/whatsapp", tags=["integracoes"])
router_publico = APIRouter(prefix="/publico/whatsapp", tags=["publico"])


@router.get("")
def ver(ctx: Contexto = Depends(requer("envios.ver"))):
    return servico.ver(ctx)


@router.put("")
def conectar(dados: ConectarIn, ctx: Contexto = Depends(requer_admin)):
    return servico.conectar(ctx, dados)


@router.patch("")
def alterar(dados: AlterarIn, ctx: Contexto = Depends(requer_admin)):
    return servico.alterar(ctx, dados)


@router.delete("", status_code=204)
def desconectar(ctx: Contexto = Depends(requer_admin)):
    servico.desconectar(ctx)
    return Response(status_code=204)


@router.post("/teste")
def teste(dados: TesteIn, ctx: Contexto = Depends(requer_admin)):
    return servico.testar(ctx, dados.telefone)


@router.get("/numero")
def numero(ctx: Contexto = Depends(requer_admin)):
    """Situação do número na Meta (lida na hora): {situacao, status, codigo_confirmado}."""
    return servico.numero(ctx)


@router.post("/registrar")
@limiter.limit(LIMITE_REGISTRO_WHATSAPP, key_func=limite_por_usuario)
def registrar(request: Request, dados: RegistrarIn, ctx: Contexto = Depends(requer_admin)):
    """Registra o número na Cloud API com o token salvo e o PIN de 6 dígitos (não guardado)."""
    return servico.registrar_numero(ctx, dados.pin)


# ---- webhook da Meta ----------------------------------------------------------

@router_publico.get("/webhook", response_class=PlainTextResponse)
def verificar(modo: Annotated[str | None, Query(alias="hub.mode")] = None,
              token: Annotated[str | None, Query(alias="hub.verify_token")] = None,
              challenge: Annotated[str | None, Query(alias="hub.challenge", max_length=200)] = None):
    return webhook.desafio(modo, token, challenge)


@router_publico.post("/webhook")
async def receber(request: Request, tarefas: BackgroundTasks):
    corpo = await request.body()
    if len(corpo) > webhook.MAX_CORPO:
        raise AppError(413, "aviso_grande_demais", "Aviso da Meta grande demais.")
    try:
        dados = json.loads(corpo)
    except ValueError:
        dados = None
    # a chave da plataforma ou a do app de cada conta (0034); os números do aviso só servem para achar as chaves
    permitidos = await run_in_threadpool(webhook.autorizar, corpo, request.headers.get("x-hub-signature-256"), dados)
    if not isinstance(dados, dict):
        raise AppError(422, "dados_invalidos", "Aviso da Meta em formato inválido.")
    with coletar_entregas() as entregas:
        depois = await run_in_threadpool(webhook.receber, dados, permitidos)
    tarefas.add_task(webhook.concluir, depois, entregas)
    return {"ok": True}
