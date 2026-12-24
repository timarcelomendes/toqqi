"""O cliente também dá um toque (docs/api-imas.md): cada cliente tem um ímã com um código só dele (/t/{codigo}). Ele
encosta o celular, escolhe uma carinha, escreve se quiser, e o recado chega a quem cuida dele.

- O código é criado quando alguém pede o ímã (`garantir`) e trocado quando o ímã some (`trocar`): o antigo para de
  valer.
- O toque é uma resposta como as outras (canal `ima`, satisfação: feliz 5, mais ou menos 3, triste 1), num formulário do
  sistema (`formularios.do_toque`), que não aparece na lista de formulários nem conta no limite do plano. Triste ou mais
  ou menos vira plano de ação e toque na hora, sem os 14 dias entre uma mensagem e outra: foi o cliente quem chamou.
- Um assunto por vez: de novo nas 24 horas seguintes, antes de alguém responder, o recado novo entra no mesmo toque.
- A página não mostra nada além do nome da empresa, do cliente e do primeiro nome de quem cuida dele.
"""
import re
import secrets
from collections.abc import Iterable
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from toqqi.core import acessos, relogio
from toqqi.core.auditoria import registrar
from toqqi.core.db import em_conta, modo_sistema, travar
from toqqi.core.deps import Contexto
from toqqi.core.errors import AppError, nao_encontrado
from toqqi.core.planos import url_mencao
from toqqi.core.texto import sem_acento
from toqqi.modelos import Conta, Contato, Decisao, Empresa, Formulario, Responsavel, Resposta
from toqqi.modulos.decisoes import geracao
from toqqi.modulos.decisoes.regras import NOTICIA, primeiro_nome
from toqqi.modulos.envios import configuracao as config_envios
from toqqi.modulos.formularios.modelos import TEMA_PADRAO
from toqqi.modulos.formularios.semear import codigo_publico_livre
from toqqi.modulos.formularios.validacao import normalizar_perguntas
from toqqi.modulos.imagens.servico import logo_para_cliente
from toqqi.modulos.respostas.registro import SEPARADOR_COMENTARIOS, editar_resposta, gravar_resposta, variaveis

ALFABETO = "abcdefghjkmnpqrstuvwxyz23456789"
_RE_CODIGO = re.compile(r"[a-z0-9]{12}")
CANAL = "ima"
CARINHA, RECADO, NOME = "p_carinha", "p_recado", "p_nome"
NOTAS = {"feliz": 5, "neutro": 3, "triste": 1}
JUNTA = timedelta(hours=24)  # nesse tempo, o recado novo entra no toque que ninguém respondeu ainda
MAX_POR_DIA = 8
MAX_RECADO = 2000
MSG_INVALIDO = "Este ímã não vale mais. Peça um novo a quem atende você."
MSG_MUITOS = "Já recebemos os seus recados de hoje. Se for urgente, ligue para a gente."


def invalido() -> AppError:
    return AppError(404, "link_invalido", MSG_INVALIDO)


# ---- os ímãs --------------------------------------------------------------------------------------------------------

def _atuais() -> list:
    return [Empresa.ativa.is_(True), Empresa.perdida_em.is_(None)]


def _com_contato():
    return select(Contato.id).where(Contato.empresa_id == Empresa.id, Contato.ativo.is_(True)).exists()


def listar(ctx: Contexto) -> dict:
    """Os clientes que podem ter um ímã (com alguém para receber a resposta), em ordem de nome, e o último toque de cada
    um."""
    with em_conta(ctx.conta_id) as s:
        toques = (select(Resposta.empresa_id, func.count().label("n"), func.max(Resposta.data_resposta).label("ultimo"))
                  .where(Resposta.canal == CANAL, Resposta.arquivada.is_(False)).group_by(Resposta.empresa_id)
                  .subquery())
        linhas = s.execute(select(Empresa.id, Empresa.nome, Empresa.codigo_toque, Responsavel.nome, toques.c.n,
                                  toques.c.ultimo)
                           .outerjoin(Responsavel, Responsavel.id == Empresa.responsavel_id)
                           .outerjoin(toques, toques.c.empresa_id == Empresa.id).where(*_atuais(), _com_contato())
                           .order_by(func.lower(Empresa.nome), Empresa.id)).all()
        return {"conta": s.get(Conta, ctx.conta_id).nome,
                "logo_url": logo_para_cliente(s, ctx.conta_id, None),
                "sem_contato": s.scalar(select(func.count()).select_from(Empresa).where(*_atuais(), ~_com_contato())),
                "clientes": [{"id": i, "nome": nome, "codigo": codigo, "quem": primeiro_nome(quem) or None,
                              "toques": n or 0, "ultimo": ultimo} for i, nome, codigo, quem, n, ultimo in linhas]}


def _novo_codigo() -> str:
    return "".join(secrets.choice(ALFABETO) for _ in range(12))


def formulario_do_toque(s: Session, conta_id: int) -> Formulario:
    """O formulário em que os toques são gravados (um por conta, criado no primeiro ímã)."""
    achar = select(Formulario).where(Formulario.do_toque.is_(True))
    f = s.scalar(achar)
    if f is None:
        travar(s, f"ima:{conta_id}")
        f = s.scalar(achar)
    if f is None:
        f = Formulario(
            nome="Toque do cliente", descricao="Os toques que os clientes dão pelo ímã.", publico=False, do_toque=True,
            codigo_publico=codigo_publico_livre(s), permite_editar=False, tema=dict(TEMA_PADRAO),
            perguntas=normalizar_perguntas([
                {"id": CARINHA, "tipo": "csat", "titulo": "Como estão as coisas com a {empresa}?", "obrigatoria": True,
                 "rotulo_min": "Algo deu errado", "rotulo_max": "Tudo certo"},
                {"id": RECADO, "tipo": "comentario", "titulo": "O recado", "obrigatoria": False},
                {"id": NOME, "tipo": "texto_curto", "titulo": "Quem mandou", "obrigatoria": False}]))
        s.add(f)
        s.flush()
    return f


def garantir(ctx: Contexto, ids: Iterable[int] | None) -> dict:
    """Um código para cada cliente pedido (todos, sem `ids`) que ainda não tem."""
    with em_conta(ctx.conta_id) as s:
        formulario_do_toque(s, ctx.conta_id)
        consulta = select(Empresa).where(*_atuais(), _com_contato(), Empresa.codigo_toque.is_(None))
        if ids is not None:
            consulta = consulta.where(Empresa.id.in_(list(ids)))
        for e in s.scalars(consulta.order_by(Empresa.id).with_for_update()):
            e.codigo_toque = _novo_codigo()
    return listar(ctx)


def trocar(ctx: Contexto, empresa_id: int) -> dict:
    """O ímã sumiu: código novo, e o antigo para de valer."""
    with em_conta(ctx.conta_id) as s:
        e = s.get(Empresa, empresa_id, with_for_update=True)
        if e is None:
            raise nao_encontrado("Cliente não encontrado.")
        formulario_do_toque(s, ctx.conta_id)
        e.codigo_toque = _novo_codigo()
        registrar(s, "ima_trocado", "info", {"empresa": e.id}, usuario_id=ctx.usuario_id)
        return {"codigo": e.codigo_toque}


# ---- a página do ímã (sem login) ------------------------------------------------------------------------------------

def _achar(codigo: str) -> tuple[int, int]:
    codigo = (codigo or "").strip().lower()
    if not _RE_CODIGO.fullmatch(codigo):
        raise invalido()
    with modo_sistema() as s:  # só descobre a conta pelo código
        achado = s.execute(select(Empresa.conta_id, Empresa.id).where(Empresa.codigo_toque == codigo)).one_or_none()
    if achado is None:
        raise invalido()
    return achado[0], achado[1]


def _cliente(s: Session, empresa_id: int) -> Empresa:
    e = s.get(Empresa, empresa_id)
    if e is None or not e.ativa or e.perdida_em is not None:
        raise invalido()
    return e


def _quem(s: Session, e: Empresa) -> str | None:
    nome = s.scalar(select(Responsavel.nome).where(Responsavel.id == e.responsavel_id)) if e.responsavel_id else None
    return primeiro_nome(nome) or None


def _esperando(s: Session, empresa_id: int, agora) -> Resposta | None:
    """O último toque deste cliente, das últimas 24 horas, se ninguém respondeu a ele ainda."""
    r = s.scalar(select(Resposta).where(
        Resposta.empresa_id == empresa_id, Resposta.canal == CANAL, Resposta.arquivada.is_(False),
        Resposta.criada_em >= agora - JUNTA).order_by(Resposta.criada_em.desc(), Resposta.id.desc()).limit(1))
    if r is None or s.scalar(select(select(Decisao.id).where(
            Decisao.empresa_id == empresa_id, Decisao.tipo != NOTICIA, Decisao.situacao.in_(("aceita", "executada")),
            Decisao.decidida_em >= r.criada_em).exists())):
        return None
    return r


def abrir(codigo: str) -> dict:
    conta_id, empresa_id = _achar(codigo)
    with em_conta(conta_id, leitura=True) as s:
        e = _cliente(s, empresa_id)
        r = _esperando(s, e.id, relogio.agora())
        menciona = config_envios.mencao(s, config_envios.obter(s, criar=False))["aparece"]
        return {"conta": s.get(Conta, conta_id).nome, "logo_url": logo_para_cliente(s, conta_id, None),
                "cliente": e.nome, "quem": _quem(s, e),
                # um recado que ainda espera resposta: a página diz que ele chegou
                "recebido_em": r.criada_em if r is not None and r.nota != NOTAS["feliz"] else None,
                "mencao_toqqi": {"texto": "Feito com Toqqi", "url": url_mencao("pagina")} if menciona else None}


def _contato(s: Session, empresa_id: int, nome: str | None, agora) -> Contato | None:
    """Com quem falar depois: quem escreveu o nome, se é um contato do cliente; senão, quem costuma responder."""
    contatos, _ = geracao.quem_ouve(s, empresa_id, agora)
    if nome:
        procura = sem_acento(primeiro_nome(nome)).lower()
        for c in contatos:
            if sem_acento(primeiro_nome(c.nome)).lower() == procura:
                return c
    com_canal = (c for c in contatos if geracao.canal_do_contato(s, c)[0] is not None)
    return next(com_canal, contatos[0] if contatos else None)


def _juntar(antes: str | None, agora: str | None) -> str | None:
    """O recado de antes e o de agora, sem repetir."""
    if not agora or (antes and agora in antes):
        return antes
    return (f"{antes}{SEPARADOR_COMENTARIOS}{agora}" if antes else agora)[:MAX_RECADO * 2]


def tocar(codigo: str, dados, ip_hash: str | None) -> dict:
    """O toque do cliente. Devolve {quem, junto}: quem vai ver e se entrou no recado que já esperava."""
    conta_id, empresa_id = _achar(codigo)
    agora = relogio.agora()
    with em_conta(conta_id) as s:
        travar(s, f"toque:{empresa_id}")  # dois cliques ao mesmo tempo dão um toque só
        e = _cliente(s, empresa_id)
        f = formulario_do_toque(s, conta_id)
        nota = NOTAS[dados.cara]
        v = variaveis(s.get(Conta, conta_id).nome)
        r = _esperando(s, e.id, agora)
        feliz = NOTAS["feliz"]
        junto = r is not None and (r.nota == feliz) == (nota == feliz)
        if junto:
            novas = {CARINHA: min(r.nota, nota), RECADO: _juntar(r.respostas.get(RECADO), dados.texto),
                     NOME: dados.nome or r.respostas.get(NOME)}
            novas = {k: x for k, x in novas.items() if x}
            if novas != r.respostas:
                editar_resposta(s, f, r, novas, v)
        else:
            hoje = s.scalar(select(func.count()).select_from(Resposta).where(
                Resposta.empresa_id == e.id, Resposta.canal == CANAL, Resposta.criada_em >= agora - timedelta(days=1)))
            if hoje >= MAX_POR_DIA:
                raise AppError(429, "muitos_toques", MSG_MUITOS)
            brutas = {CARINHA: nota, **({RECADO: dados.texto} if dados.texto else {}),
                      **({NOME: dados.nome} if dados.nome else {})}
            r = gravar_resposta(s, f, brutas, CANAL, v, contato=_contato(s, e.id, dados.nome, agora), empresa_id=e.id,
                                ip_hash=ip_hash)
            r.criada_em = agora  # o relógio da aplicação, como nas decisões: é por ele que o recado se completa
        acessos.registrar(s, "resposta", conta_id=conta_id, item_id=r.id)
        return {"quem": _quem(s, e), "junto": junto}
