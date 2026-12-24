from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from toqqi.core import erros
from toqqi.core.errors import AppError, conta_do_pedido
from toqqi.core.rate_limit import (
    LIMITE_DENUNCIA,
    LIMITE_DESCADASTRO,
    LIMITE_ERROS_SITE,
    LIMITE_IMAGEM,
    LIMITE_PEDIR_LINK,
    LIMITE_PUBLICO_ABRIR,
    LIMITE_RESPONDER_CONVITE,
    LIMITE_RESPONDER_LINK,
    limiter,
)
from toqqi.modulos.acoes.automatica import coletar_alertas, enviar_alertas
from toqqi.modulos.acoes.passos import coletar_passos, sugerir_passos
from toqqi.modulos.crescimento.esquemas import IndicacaoPublicaIn
from toqqi.modulos.crescimento.indicacoes import coletar_avisos, enviar_avisos
from toqqi.modulos.decisoes.na_hora import coletar_toques
from toqqi.modulos.decisoes.na_hora import gerar as gerar_toques
from toqqi.modulos.envios import descadastro
from toqqi.modulos.envios.agradecimento import coletar_envios
from toqqi.modulos.envios.esquemas import DescadastroPublicoIn, PedirLinkIn
from toqqi.modulos.envios.processamento import processar_lista
from toqqi.modulos.ia.servico import analisar as analisar_com_ia
from toqqi.modulos.ia.servico import coletar_analises
from toqqi.modulos.imagens import servico as imagens
from toqqi.modulos.integracoes.webhooks import coletar_entregas, entregar_lista
from toqqi.modulos.plataforma import avisos_equipe
from toqqi.modulos.publico import servico
from toqqi.modulos.publico.esquemas import DenunciaIn, EditarLinkIn, ErroSiteIn, ResponderIn, ResponderLinkIn

router = APIRouter(prefix="/publico", tags=["publico"])


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/convites/{token}")
@limiter.limit(LIMITE_PUBLICO_ABRIR)
def abrir_convite(request: Request, token: str):
    return servico.abrir_convite(token)


@router.post("/convites/{token}/responder", status_code=201)
@limiter.limit(LIMITE_RESPONDER_CONVITE)
def responder_convite(request: Request, token: str, dados: ResponderIn, tarefas: BackgroundTasks):
    with (coletar_envios() as envios, coletar_entregas() as entregas, coletar_alertas() as alertas,
          coletar_analises() as analises, coletar_passos() as passos, coletar_toques() as toques):
        resultado = servico.responder_convite(token, dados.respostas, _ip(request))
    tarefas.add_task(processar_lista, envios)  # agradecimento, depois do commit
    tarefas.add_task(entregar_lista, entregas)  # webhooks de saída (resposta.criada)
    tarefas.add_task(enviar_alertas, alertas)  # "Alerta de risco" ao responsável (ação alta)
    tarefas.add_task(analisar_com_ia, analises)  # análise do comentário pela IA
    tarefas.add_task(sugerir_passos, passos)  # passos da ação automática sugeridos pela IA
    tarefas.add_task(gerar_toques, toques)  # a nota baixa vira toque na hora
    return resultado


@router.post("/convites/{token}/depoimento")
@limiter.limit(LIMITE_RESPONDER_CONVITE)
def autorizar_depoimento(request: Request, token: str):
    """Melhoria 5: "Pode publicar" — o promotor autoriza o comentário como depoimento (a equipe aprova depois)."""
    return servico.autorizar_depoimento(token)


@router.post("/convites/{token}/indicacoes", status_code=201)
@limiter.limit(LIMITE_RESPONDER_CONVITE)
def indicar(request: Request, token: str, dados: IndicacaoPublicaIn, tarefas: BackgroundTasks):
    """Indicação do promotor na tela final da pesquisa (etapa 5c). Nada do que a pessoa escreveu vai para o log."""
    with coletar_entregas() as entregas, coletar_avisos() as avisos:
        resultado = servico.indicar(token, dados)
    tarefas.add_task(entregar_lista, entregas)  # webhooks de saída (indicacao.criada), depois do commit
    tarefas.add_task(enviar_avisos, avisos)  # "Nova indicação" ao responsável (ou aos administradores)
    return resultado


@router.get("/formularios/{codigo}")
@limiter.limit(LIMITE_PUBLICO_ABRIR)
def abrir_formulario(request: Request, codigo: str,
                     referencia: Annotated[str | None, Query(max_length=120)] = None):
    return servico.abrir_formulario(codigo, referencia)


@router.post("/formularios/{codigo}/responder", status_code=201)
@limiter.limit(LIMITE_RESPONDER_LINK)
def responder_formulario(request: Request, codigo: str, dados: ResponderLinkIn, tarefas: BackgroundTasks):
    with (coletar_envios() as envios, coletar_entregas() as entregas, coletar_alertas() as alertas,
          coletar_analises() as analises, coletar_passos() as passos, coletar_toques() as toques):
        resultado = servico.responder_formulario(codigo, dados, _ip(request))
    tarefas.add_task(processar_lista, envios)
    tarefas.add_task(entregar_lista, entregas)
    tarefas.add_task(enviar_alertas, alertas)
    tarefas.add_task(analisar_com_ia, analises)
    tarefas.add_task(sugerir_passos, passos)
    tarefas.add_task(gerar_toques, toques)
    return resultado


@router.post("/formularios/{codigo}/editar")
@limiter.limit(LIMITE_RESPONDER_LINK)
def editar_formulario(request: Request, codigo: str, dados: EditarLinkIn, tarefas: BackgroundTasks):
    """Link público: o cliente muda a resposta que acabou de enviar (docs/api-editar-resposta.md), com a chave."""
    with (coletar_entregas() as entregas, coletar_alertas() as alertas, coletar_analises() as analises,
          coletar_passos() as passos, coletar_toques() as toques):
        resultado = servico.editar_formulario(codigo, dados, _ip(request))
    tarefas.add_task(entregar_lista, entregas)  # resposta.atualizada
    tarefas.add_task(enviar_alertas, alertas)  # a nota nova pediu um plano de ação alto
    tarefas.add_task(analisar_com_ia, analises)
    tarefas.add_task(sugerir_passos, passos)
    tarefas.add_task(gerar_toques, toques)
    return resultado


# ---- Plano Grátis: "Denunciar esta pesquisa" ---------------------------------

MSG_DENUNCIA = "Recebemos a sua denúncia. A equipe Toqqi vai conferir esta pesquisa."


def _denunciar(token: str | None, codigo: str | None, dados: DenunciaIn, request: Request,
               tarefas: BackgroundTasks) -> dict:
    aviso = servico.denunciar(token, codigo, dados.motivo, dados.detalhe, _ip(request))
    if aviso is not None:
        tarefas.add_task(avisos_equipe.denuncia, **aviso)  # e-mail à equipe, depois da resposta
    return {"mensagem": MSG_DENUNCIA}


@router.post("/convites/{token}/denuncia", status_code=201)
@limiter.limit(LIMITE_DENUNCIA)
def denunciar_convite(request: Request, token: str, dados: DenunciaIn, tarefas: BackgroundTasks):
    return _denunciar(token, None, dados, request, tarefas)


@router.post("/formularios/{codigo}/denuncia", status_code=201)
@limiter.limit(LIMITE_DENUNCIA)
def denunciar_formulario(request: Request, codigo: str, dados: DenunciaIn, tarefas: BackgroundTasks):
    return _denunciar(None, codigo, dados, request, tarefas)


# ---- descadastro (link do rodapé e List-Unsubscribe) -------------------------

@router.post("/descadastro/pedir-link")
@limiter.limit(LIMITE_PEDIR_LINK)
def pedir_link_descadastro(request: Request, dados: PedirLinkIn, tarefas: BackgroundTasks):
    """Página /sair sem token: manda ao e-mail um link por empresa que já lhe mandou pesquisas (ou de cuja lista ele
    saiu). Sempre a mesma resposta, ache ou não o e-mail; a busca e o envio ficam para depois da resposta (o tempo
    também não revela nada). Antes da rota com {token}."""
    if descadastro.contar_pedido(dados.email):
        tarefas.add_task(descadastro.enviar_link, dados.email)
    return {"mensagem": descadastro.MSG_LINK}


@router.get("/descadastro/{token}")
@limiter.limit(LIMITE_DESCADASTRO)
def abrir_descadastro(request: Request, token: str):
    return descadastro.abrir(token)


@router.post("/descadastro/{token}")
@limiter.limit(LIMITE_DESCADASTRO)
async def descadastrar(request: Request, token: str, tarefas: BackgroundTasks):
    """JSON {motivo?} ou {voltar: true} (página /sair); formulário `List-Unsubscribe=One-Click` (um clique,
    enviado pelo próprio programa de e-mail, RFC 8058)."""
    tipo = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if tipo in ("application/x-www-form-urlencoded", "multipart/form-data"):
        formulario = await request.form()
        if formulario.get("List-Unsubscribe") != "One-Click":
            raise AppError(422, "dados_invalidos", "Pedido de descadastro inválido.")
        motivo, origem, voltar = None, "um_clique", False
    else:
        corpo = await request.body()
        try:
            dados = DescadastroPublicoIn.model_validate_json(corpo) if corpo.strip() else DescadastroPublicoIn()
        except ValidationError as e:
            raise RequestValidationError(e.errors())
        motivo, origem, voltar = dados.motivo, "link", dados.voltar
    if voltar:
        return await run_in_threadpool(descadastro.voltar, token)
    with coletar_entregas() as entregas:
        resultado = await run_in_threadpool(descadastro.descadastrar, token, motivo, origem)
    tarefas.add_task(entregar_lista, entregas)  # webhooks de saída (contato.descadastrado)
    return resultado


# ---- erros do site (etapa 5h) ------------------------------------------------

@router.post("/erros", status_code=204)
@limiter.limit(LIMITE_ERROS_SITE)
def erro_do_site(request: Request, dados: ErroSiteIn):
    """Erro do site (`web/src/utils/erros.ts`), sem login: vai para `erros` com a origem `site`, limpo (`core.erros`).
    Com um token de acesso válido no pedido (o app manda o da sessão), guarda a conta; nada do pedido em si (corpo
    além dos campos, query, cabeçalhos, IP). 10 por minuto por IP; corpo até 4 KB. Sempre 204 (o registro pode ficar
    de fora pelo limite por minuto ou por uma falha do banco, que só vão ao log)."""
    erros.registrar("site", dados.tipo, dados.mensagem, dados.local, dados.pilha, dados.versao or None,
                    conta_id=conta_do_pedido(request))
    return Response(status_code=204)


# ---- imagens (logo da conta e dos formulários) --------------------------------

@router.get("/imagens/{chave}")
@limiter.limit(LIMITE_IMAGEM)
def imagem(request: Request, chave: str):
    """A imagem, sem login. O conteúdo de uma chave nunca muda (trocar o logo gera chave nova): cache longo."""
    achada = imagens.abrir_publica(chave, request.headers.get("if-none-match"))
    if achada is None:
        raise AppError(404, "nao_encontrado", "Imagem não encontrada.")
    tipo, sha256, dados = achada
    cabecalhos = {"Cache-Control": imagens.CACHE, "ETag": f'"{sha256}"', "X-Content-Type-Options": "nosniff"}
    if dados is None:
        return Response(status_code=304, headers=cabecalhos)
    return Response(dados, media_type=tipo, headers=cabecalhos)
