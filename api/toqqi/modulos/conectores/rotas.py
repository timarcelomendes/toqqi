"""Etapa 5j: conectores (Integrações › CRM e ERP: RD Station CRM, Omie, Bling, Pipedrive e HubSpot). Configurar é do
administrador da conta; os avisos do RD, do Omie e do Pipedrive chegam sem login, pelo segredo no endereço."""
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from toqqi.core.deps import Contexto, requer_admin
from toqqi.modulos.conectores import crm, servico, servico_bling, servico_omie
from toqqi.modulos.envios.processamento import processar_lista

router = APIRouter(prefix="/integracoes/conectores", tags=["conectores"])
router_publico = APIRouter(prefix="/publico/conectores", tags=["conectores"])


class ConectarIn(BaseModel):
    token: Annotated[str, Field(min_length=10, max_length=200)]
    pesquisar_ao_ganhar: bool = True


class AlterarIn(BaseModel):
    pesquisar_ao_ganhar: bool


@router.get("")
def ver(ctx: Contexto = Depends(requer_admin)):
    return servico.ver(ctx) | {"omie": servico_omie.ver(ctx), "bling": servico_bling.ver(ctx),
                               "pipedrive": crm.ver(ctx, crm.PIPEDRIVE), "hubspot": crm.ver(ctx, crm.HUBSPOT)}


@router.put("/rdstation-crm")
def conectar(dados: ConectarIn, ctx: Contexto = Depends(requer_admin)):
    """Confere o token no RD, guarda cifrado e (com `pesquisar_ao_ganhar`) cadastra o aviso de negócio ganho."""
    return servico.conectar(ctx, dados.token, dados.pesquisar_ao_ganhar)


@router.patch("/rdstation-crm")
def alterar(dados: AlterarIn, ctx: Contexto = Depends(requer_admin)):
    return servico.alterar(ctx, dados.pesquisar_ao_ganhar)


@router.post("/rdstation-crm/sincronizar")
def sincronizar(ctx: Contexto = Depends(requer_admin)):
    """Traz empresas e contatos do RD (cria o que falta; não apaga nem sobrescreve)."""
    return servico.sincronizar(ctx)


@router.delete("/rdstation-crm", status_code=204)
def desconectar(ctx: Contexto = Depends(requer_admin)):
    servico.desconectar(ctx)


@router_publico.post("/rdstation-crm/{segredo}")
async def aviso(segredo: str, request: Request, tarefas: BackgroundTasks):
    """Aviso do RD (webhook `crm_deal_updated`): negócio ganho → pesquisa aos contatos. Sempre 200."""
    try:
        corpo = await request.json()
    except ValueError:
        corpo = {}
    envios = servico.receber_aviso(segredo, corpo)
    if envios:
        tarefas.add_task(processar_lista, envios)
    return {"ok": True}


# ---- Omie (ERP) ---------------------------------------------------------------------------------

class ConectarOmieIn(BaseModel):
    app_key: Annotated[str, Field(min_length=5, max_length=100)]
    app_secret: Annotated[str, Field(min_length=10, max_length=200)]
    pesquisar_ao_faturar: bool = True


# 19/12/2026: quantos dias depois da nota a pesquisa sai (0 = na hora; e-commerce: o cliente ainda não recebeu)
DiasAposNota = Literal[0, 1, 2, 3, 5, 7, 10, 15]


class AlterarOmieIn(BaseModel):
    pesquisar_ao_faturar: bool | None = None
    dias_apos_nota: DiasAposNota | None = None


@router.put("/omie")
def conectar_omie(dados: ConectarOmieIn, ctx: Contexto = Depends(requer_admin)):
    """Confere as chaves no Omie e guarda cifradas; devolve o endereço para cadastrar os avisos no Omie."""
    return servico_omie.conectar(ctx, dados.app_key, dados.app_secret, dados.pesquisar_ao_faturar)


@router.patch("/omie")
def alterar_omie(dados: AlterarOmieIn, ctx: Contexto = Depends(requer_admin)):
    return servico_omie.alterar(ctx, dados.pesquisar_ao_faturar, dados.dias_apos_nota)


@router.post("/omie/sincronizar")
def sincronizar_omie(ctx: Contexto = Depends(requer_admin)):
    """Traz os clientes do Omie (cria o que falta; não apaga nem sobrescreve)."""
    return servico_omie.sincronizar(ctx)


@router.delete("/omie", status_code=204)
def desconectar_omie(ctx: Contexto = Depends(requer_admin)):
    servico_omie.desconectar(ctx)


@router_publico.post("/omie/{segredo}")
async def aviso_omie(segredo: str, request: Request, tarefas: BackgroundTasks):
    """Aviso do Omie (pedido faturado ou nota autorizada) → pesquisa ao cliente. Sempre 200."""
    try:
        corpo = await request.json()
    except ValueError:
        corpo = {}
    envios = servico_omie.receber_aviso(segredo, corpo)
    if envios:
        tarefas.add_task(processar_lista, envios)
    return {"ok": True}


# ---- Bling (ERP, OAuth) ------------------------------------------------------------------------

class AlterarBlingIn(BaseModel):
    pesquisar_ao_faturar: bool | None = None
    dias_apos_nota: DiasAposNota | None = None


@router.post("/bling/autorizar")
def autorizar_bling(ctx: Contexto = Depends(requer_admin)):
    """O endereço da tela de autorização do Bling (o site leva o administrador até lá)."""
    return servico_bling.autorizar(ctx)


class InstalacaoBlingIn(BaseModel):
    instalacao: str = Field(min_length=20, max_length=100)


@router.post("/bling/instalacao")
def ligar_instalacao_bling(dados: InstalacaoBlingIn, tarefas: BackgroundTasks, ctx: Contexto = Depends(requer_admin)):
    """Liga à conta a instalação feita pela loja do Bling (o código vem em /conectar/bling?instalacao=) e começa a
    trazer os clientes em segundo plano."""
    return servico_bling.ligar_instalacao(ctx, dados.instalacao, tarefas.add_task)


@router.patch("/bling")
def alterar_bling(dados: AlterarBlingIn, ctx: Contexto = Depends(requer_admin)):
    return servico_bling.alterar(ctx, dados.pesquisar_ao_faturar, dados.dias_apos_nota)


@router.post("/bling/sincronizar", status_code=202)
def sincronizar_bling(tarefas: BackgroundTasks, ctx: Contexto = Depends(requer_admin)):
    """Começa a trazer os clientes do Bling em segundo plano (o site acompanha por GET /integracoes/conectores)."""
    estado = servico_bling.iniciar_sincronizacao(ctx)
    tarefas.add_task(servico_bling.sincronizar, ctx.conta_id, ctx.usuario_id)
    return estado


@router.delete("/bling", status_code=204)
def desconectar_bling(ctx: Contexto = Depends(requer_admin)):
    servico_bling.desconectar(ctx)


@router_publico.get("/bling/retorno")
def retorno_bling(tarefas: BackgroundTasks, code: str | None = None, state: str | None = None,
                  error: str | None = None, error_description: str | None = None):
    """Volta da autorização no Bling: troca o código pelos tokens, devolve o navegador ao site e, conectado, começa a
    trazer os clientes em segundo plano. Sem código, o motivo que o Bling mandar (`error`) vai para o log e para a
    tela."""
    return RedirectResponse(servico_bling.retorno(code, state, tarefas.add_task, erro=error,
                                                  erro_descricao=error_description), status_code=303)


@router_publico.post("/bling/aviso")
async def aviso_bling(request: Request, tarefas: BackgroundTasks):
    """Avisos do aplicativo do Toqqi no Bling (assinados). Sempre 200."""
    envios = servico_bling.receber_aviso(await request.body(), request.headers.get("X-Bling-Signature-256"))
    if envios:
        tarefas.add_task(processar_lista, envios)
    return {"ok": True}


# ---- Pipedrive e HubSpot (CRM, token do cliente) ------------------------------------------------

def _provedor(chave: str) -> crm.Provedor:
    return crm.PROVEDORES[chave]


@router.put("/{chave}", include_in_schema=True)
def conectar_crm(chave: Literal["pipedrive", "hubspot"], dados: ConectarIn, ctx: Contexto = Depends(requer_admin)):
    """Confere o token no CRM e guarda cifrado; com `pesquisar_ao_ganhar`, o Pipedrive ganha o aviso de negócio
    alterado e o HubSpot passa a ser consultado pela tarefa `conectores`."""
    return crm.conectar(ctx, _provedor(chave), dados.token, dados.pesquisar_ao_ganhar)


@router.patch("/{chave}")
def alterar_crm(chave: Literal["pipedrive", "hubspot"], dados: AlterarIn, ctx: Contexto = Depends(requer_admin)):
    return crm.alterar(ctx, _provedor(chave), dados.pesquisar_ao_ganhar)


@router.post("/{chave}/sincronizar")
def sincronizar_crm(chave: Literal["pipedrive", "hubspot"], ctx: Contexto = Depends(requer_admin)):
    """Traz empresas e contatos do CRM (cria o que falta; não apaga nem sobrescreve)."""
    return crm.sincronizar(ctx, _provedor(chave))


@router.delete("/{chave}", status_code=204)
def desconectar_crm(chave: Literal["pipedrive", "hubspot"], ctx: Contexto = Depends(requer_admin)):
    crm.desconectar(ctx, _provedor(chave))


@router_publico.post("/pipedrive/{segredo}")
async def aviso_pipedrive(segredo: str, request: Request, tarefas: BackgroundTasks):
    """Aviso do Pipedrive (negócio alterado, versão 2.0): a passagem para ganho manda a pesquisa. Sempre 200."""
    try:
        corpo = await request.json()
    except ValueError:
        corpo = {}
    envios = crm.receber_aviso_pipedrive(segredo, corpo)
    if envios:
        tarefas.add_task(processar_lista, envios)
    return {"ok": True}
