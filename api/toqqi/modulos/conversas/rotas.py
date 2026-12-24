from fastapi import APIRouter, BackgroundTasks, Depends

from toqqi.core.deps import Contexto, requer
from toqqi.modulos.conversas import servico
from toqqi.modulos.conversas.esquemas import ClienteDaConversaIn, ConversaIn, NoticiaIn
from toqqi.modulos.decisoes.execucao import despachar

router = APIRouter(prefix="/conversas", tags=["conversas"])
CONTA_NOTICIAS = requer("contatos.ver", "decisoes.aceitar")


@router.get("")
def listar(ctx: Contexto = Depends(CONTA_NOTICIAS)):
    """As conversas mais novas, com quantos já sabem e quantos continuaram comprando."""
    return servico.listar(ctx)


@router.post("/ensaio")
def ensaiar(dados: NoticiaIn, ctx: Contexto = Depends(CONTA_NOTICIAS)):
    """Os textos e os três grupos, sem gravar nem mandar nada."""
    return servico.ensaiar(ctx, dados)


@router.post("", status_code=201)
def comecar(dados: ConversaIn, tarefas: BackgroundTasks, ctx: Contexto = Depends(CONTA_NOTICIAS)):
    resultado, saida = servico.comecar(ctx, dados)
    tarefas.add_task(despachar, saida)
    return resultado


@router.get("/{conversa_id}")
def ver(conversa_id: int, ctx: Contexto = Depends(CONTA_NOTICIAS)):
    return servico.ver(ctx, conversa_id)


@router.post("/{conversa_id}/clientes/{empresa_id}")
def cliente(conversa_id: int, empresa_id: int, dados: ClienteDaConversaIn, tarefas: BackgroundTasks,
            ctx: Contexto = Depends(CONTA_NOTICIAS)):
    """Contei a este cliente, deixo de fora ou trago de volta."""
    resultado, saida = servico.cliente(ctx, conversa_id, empresa_id, dados)
    tarefas.add_task(despachar, saida)
    return resultado


@router.post("/{conversa_id}/encerrar")
def encerrar(conversa_id: int, ctx: Contexto = Depends(CONTA_NOTICIAS)):
    return servico.encerrar(ctx, conversa_id)
