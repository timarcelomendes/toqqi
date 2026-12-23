from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request

from toqqi.core.deps import Contexto, requer
from toqqi.core.filtros import DataFiltro
from toqqi.core.paginacao import Pagina, pagina
from toqqi.core.rate_limit import LIMITE_PUBLICO_ABRIR, limiter
from toqqi.modulos.decisoes import ciclo as ciclo_
from toqqi.modulos.decisoes import execucao, link, servico
from toqqi.modulos.decisoes.esquemas import AceitarIn, ConfigDecisoesIn, RecusarIn, RegraIn

router = APIRouter(prefix="/decisoes", tags=["decisoes"])
router_publico = APIRouter(prefix="/publico/decisoes", tags=["publico"])
LOGADO = requer()
GESTOR = requer("decisoes.aceitar")


def agendar_saida(tarefas: BackgroundTasks, ctx: Contexto, dados: AceitarIn, resultado: dict,
                  saida: execucao.Execucao) -> None:
    """O que sai depois da resposta: na hora ou, com `folga`, passados os segundos de desfazer."""
    tarefas.add_task(execucao.despachar, saida)
    if resultado["situacao"] == "aceita" and dados.folga and dados.quando == "agora":
        tarefas.add_task(execucao.executar_depois, ctx.conta_id, resultado["id"], dados.folga, ctx.email)


@router.get("")
def listar(aba: Annotated[Literal["pendentes", "tomadas"], Query()] = "pendentes", pg: Pagina = Depends(pagina),
           ctx: Contexto = Depends(LOGADO)):
    """Para decidir (pendentes, de maior valor em jogo primeiro) ou as tomadas (aceitas, recusadas, expiradas), com o
    resumo das pendentes. Só as decisões que a pessoa vê (docs/api-decisoes.md §2)."""
    return servico.listar(ctx, aba, pg)


@router.get("/resumo")
def resumo(quantas: Annotated[int, Query(ge=1, le=servico.MAX_PROXIMAS_PEDIDAS)] = servico.MAX_PROXIMAS,
           ctx: Contexto = Depends(LOGADO)):
    """O cartão do Início e o número do menu: pendentes, valor em jogo e as de maior valor (3, ou `quantas`)."""
    return servico.resumo(ctx, quantas)


@router.get("/configuracao")
def ver_config(ctx: Contexto = Depends(GESTOR)):
    return servico.ver_config(ctx)


@router.put("/configuracao")
def salvar_config(dados: ConfigDecisoesIn, ctx: Contexto = Depends(GESTOR)):
    return servico.salvar_config(ctx, dados)


@router.post("/regras", status_code=201)
def criar_regra(dados: RegraIn, ctx: Contexto = Depends(GESTOR)):
    return servico.criar_regra(ctx, dados)


@router.delete("/regras/{regra_id}")
def remover_regra(regra_id: int, ctx: Contexto = Depends(GESTOR)):
    return servico.remover_regra(ctx, regra_id)


@router.get("/boletim")
def boletim(de: DataFiltro = None, ate: DataFiltro = None, ctx: Contexto = Depends(GESTOR)):
    """Boletim do decisor: por tipo, quantas foram aceitas, ajustadas, recusadas e expiradas, e o resultado em reais
    (padrão: os últimos 90 dias)."""
    return servico.boletim(ctx, de, ate)


@router.get("/ciclo")
def ciclo(ctx: Contexto = Depends(LOGADO)):
    """Ouvir, entender, agir e resultado, cada um com o seu número (só o que a pessoa pode ver)."""
    return ciclo_.ciclo(ctx)


@router.get("/resultado")
def resultado(ctx: Contexto = Depends(GESTOR)):
    """A tela Resultado: quanto voltou por mês, quem voltou e a comparação com e sem conversa."""
    return ciclo_.resultado(ctx)


@router.get("/achados")
def achados(ctx: Contexto = Depends(GESTOR)):
    """O dinheiro em jogo que as notas fiscais já mostram, antes de qualquer resposta."""
    return servico.achados(ctx)


@router.get("/{decisao_id}")
def obter(decisao_id: int, ctx: Contexto = Depends(LOGADO)):
    return servico.obter(ctx, decisao_id)


@router.post("/{decisao_id}/aceitar")
def aceitar(decisao_id: int, tarefas: BackgroundTasks, dados: AceitarIn | None = None,
            ctx: Contexto = Depends(LOGADO)):
    """Aceita como o Toqqi decidiu (corpo vazio) ou com os ajustes; a mensagem sai depois da resposta (com `folga`, uns
    segundos depois, para dar tempo de desfazer)."""
    dados = dados or AceitarIn()
    resultado, saida = servico.aceitar(ctx, decisao_id, dados)
    agendar_saida(tarefas, ctx, dados, resultado, saida)
    return resultado


@router.post("/{decisao_id}/desfazer")
def desfazer(decisao_id: int, ctx: Contexto = Depends(LOGADO)):
    """Volta atrás numa decisão aceita que ainda não saiu, ou recusada há menos de 10 minutos."""
    return servico.desfazer(ctx, decisao_id)


@router.post("/{decisao_id}/recusar")
def recusar(decisao_id: int, dados: RecusarIn, ctx: Contexto = Depends(LOGADO)):
    return servico.recusar(ctx, decisao_id, dados)


# ---- aceitar pelo e-mail, sem entrar (0037) ----------------------------------------------------------------------

@router_publico.get("/{token}")
@limiter.limit(LIMITE_PUBLICO_ABRIR)
def abrir_pelo_link(request: Request, token: str):
    """A decisão do link do e-mail "Para você decidir" (só mostra; aceitar é o POST)."""
    return link.abrir(token)


@router_publico.post("/{token}/aceitar")
@limiter.limit(LIMITE_PUBLICO_ABRIR)
def aceitar_pelo_link(request: Request, token: str, tarefas: BackgroundTasks):
    """Aceita como o Toqqi decidiu, em nome da pessoa do link; a mensagem sai depois da resposta."""
    resultado, saida = link.aceitar(token)
    tarefas.add_task(execucao.despachar, saida)
    return resultado
