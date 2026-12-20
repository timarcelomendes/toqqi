"""Aceitar pelo e-mail, sem entrar (0037; docs/api-decisoes.md §9).

Cada decisão do e-mail "Para você decidir" leva um link só daquela pessoa: /decidir/{token}. O token leva a conta, a
decisão e o usuário, assinados com HMAC(JWT_SECRET); não expira sozinho, mas só serve enquanto a decisão está
pendente e dentro do prazo, e a pessoa continua ativa e podendo aceitar (`decisoes.aceitar`, ou a delegação ao
responsável), conferido de novo a cada uso. Abrir o link (GET) só mostra a decisão: aceitar pede o botão (POST), para
o leitor de links do provedor de e-mail não aceitar nada sozinho. Aceita como o Toqqi decidiu; ajustar e recusar
ficam na tela, com login.
"""
import base64
import binascii
import hashlib
import hmac
import uuid

from sqlalchemy import select

from toqqi.core.config import config
from toqqi.core.db import em_conta
from toqqi.core.deps import Contexto
from toqqi.core.errors import AppError
from toqqi.core.permissoes import TODAS, ordenar
from toqqi.modelos import Conta, PerfilPermissao, Usuario
from toqqi.modulos.assinatura.regras import liberada
from toqqi.modulos.decisoes import execucao, servico
from toqqi.modulos.decisoes.esquemas import AceitarIn

_MAX_TOKEN = 200
MSG_LINK = "Este link não vale mais. Entre no Toqqi para ver as decisões."


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _assinatura(dados: str) -> str:
    mac = hmac.new(config().JWT_SECRET.encode(), f"decisao-aceite|{dados}".encode(), hashlib.sha256).digest()
    return _b64(mac[:18])


def token(conta_id: int, decisao_id: int, usuario_id: int) -> str:
    dados = _b64(f"{int(conta_id)}:{int(decisao_id)}:{int(usuario_id)}".encode())
    return f"{dados}.{_assinatura(dados)}"


def ler(token_: str) -> tuple[int, int, int] | None:
    if not token_ or len(token_) > _MAX_TOKEN or token_.count(".") != 1:
        return None
    dados, assinatura = token_.split(".")
    if not hmac.compare_digest(assinatura, _assinatura(dados)):
        return None
    try:
        texto = base64.urlsafe_b64decode(dados + "=" * (-len(dados) % 4)).decode()
        conta, decisao, usuario = (int(x) for x in texto.split(":"))
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    return conta, decisao, usuario


def url(conta_id: int, decisao_id: int, usuario_id: int) -> str:
    return f"{config().FRONTEND_URL.rstrip('/')}/decidir/{token(conta_id, decisao_id, usuario_id)}"


def _invalido() -> AppError:
    return AppError(404, "link_invalido", MSG_LINK)


def _contexto(token_: str) -> tuple[Contexto, int, str]:
    """(o contexto da pessoa do link, a decisão, o nome da conta). Link inválido, pessoa inativa ou conta parada → 404
    (sem dizer qual)."""
    lido = ler(token_)
    if lido is None:
        raise _invalido()
    conta_id, decisao_id, usuario_id = lido
    with em_conta(conta_id) as s:
        u = s.get(Usuario, usuario_id)
        conta = s.get(Conta, conta_id)
        if u is None or conta is None or u.conta_id != conta_id or u.situacao != "ativo" or not liberada(conta):
            raise _invalido()
        perms = list(s.scalars(select(PerfilPermissao.permissao).where(
            PerfilPermissao.conta_id == conta_id, PerfilPermissao.perfil == u.perfil)))
        permissoes = list(TODAS) if u.perfil == "admin" else ordenar(perms)
        ctx = Contexto(usuario_id=u.id, conta_id=conta_id, sessao_id=uuid.UUID(int=0), email=u.email,
                       perfil=u.perfil, superadmin=False, permissoes=permissoes, usuario={"nome": u.nome})
        return ctx, decisao_id, conta.nome


def _resposta(ctx: Contexto, decisao: dict, conta_nome: str) -> dict:
    return {"conta": conta_nome, "usuario": (ctx.usuario.get("nome") or "").split(" ")[0], "decisao": decisao}


def abrir(token_: str) -> dict:
    ctx, decisao_id, conta_nome = _contexto(token_)
    try:
        decisao = servico.obter(ctx, decisao_id)
    except AppError as e:
        if e.status == 404:
            raise _invalido() from e
        raise
    return _resposta(ctx, decisao, conta_nome)


def aceitar(token_: str) -> tuple[dict, execucao.Execucao]:
    ctx, decisao_id, conta_nome = _contexto(token_)
    try:
        decisao, saida = servico.aceitar(ctx, decisao_id, AceitarIn(), origem="email")
    except AppError as e:
        if e.status == 404:
            raise _invalido() from e
        raise
    return _resposta(ctx, decisao, conta_nome), saida
