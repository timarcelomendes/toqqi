"""Senhas (argon2id), tokens de acesso (JWT HS256) e tokens de uso único."""
import hashlib
import secrets
import uuid
from datetime import datetime

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from toqqi.core.config import config

SENHA_MIN = 8
SENHA_MAX = 70

_hasher = PasswordHasher()  # argon2id com os parâmetros recomendados pela biblioteca
# Hash de uma senha aleatória: usado para gastar o mesmo tempo quando o e-mail não existe.
_HASH_FICTICIO = _hasher.hash(secrets.token_urlsafe(16))


# 20/12/2026: sem exigir maiúscula, número e símbolo (atrito no cadastro, e a mistura não protege tanto quanto o
# tamanho; é o que recomenda o NIST SP 800-63B). No lugar, a senha não pode ser uma das muito usadas, nem um caractere
# repetido, nem uma sequência simples. A mesma lista está em web/src/utils/senha.ts.
SENHAS_COMUNS = frozenset({
    "12345678", "123456789", "1234567890", "87654321", "11111111", "00000000", "12341234", "11223344",
    "password", "password1", "password123", "passw0rd", "qwerty123", "qwertyui", "qwerty12", "asdfghjk", "zxcvbnm1",
    "iloveyou", "abc12345", "abcd1234", "1q2w3e4r", "1q2w3e4r5t", "q1w2e3r4", "aa123456", "a1b2c3d4", "admin123",
    "administrador", "senha123", "senha1234", "senha12345", "minhasenha", "mudar123", "trocar123", "teste123",
    "toqqi123", "brasil123", "flamengo", "corinthians", "palmeiras", "123mudar", "senhasenha", "welcome1",
})
_SEQUENCIAS = ("0123456789", "abcdefghijklmnopqrstuvwxyz", "qwertyuiop", "asdfghjkl")


SENHA_COMUM = "comum"
MSG_SENHA_COMUM = (
    "Essa é uma das senhas mais usadas e fácil de adivinhar. Tente uma frase curta, como “girassol na janela”."
)


def senha_comum(senha: str) -> bool:
    s = senha.strip().lower()
    if s in SENHAS_COMUNS or len(set(s)) <= 2:
        return True
    return any(s in seq or s in seq[::-1] for seq in _SEQUENCIAS)


def problemas_senha(senha: str) -> list[str]:
    """Lista, em português, o que falta na senha. Vazia = senha aceita."""
    faltas = []
    if len(senha) < SENHA_MIN:
        faltas.append(f"pelo menos {SENHA_MIN} caracteres")
    if len(senha) > SENHA_MAX:
        faltas.append(f"no máximo {SENHA_MAX} caracteres")
    if not faltas and senha_comum(senha):
        faltas.append(SENHA_COMUM)
    return faltas


def mensagem_senha_fraca(faltas: list[str]) -> str:
    if faltas == [SENHA_COMUM]:
        return MSG_SENHA_COMUM
    if len(faltas) == 1:
        lista = faltas[0]
    else:
        lista = ", ".join(faltas[:-1]) + " e " + faltas[-1]
    return f"A senha precisa ter {lista}."


def gerar_hash(senha: str) -> str:
    return _hasher.hash(senha)


def conferir_senha(hash_: str | None, senha: str) -> bool:
    if not hash_:
        gastar_tempo(senha)
        return False
    try:
        return _hasher.verify(hash_, senha)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def gastar_tempo(senha: str) -> None:
    """Executa uma verificação argon2 descartável (iguala o tempo de resposta)."""
    try:
        _hasher.verify(_HASH_FICTICIO, senha)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        pass


def precisa_rehash(hash_: str) -> bool:
    try:
        return _hasher.check_needs_rehash(hash_)
    except InvalidHashError:
        return True


# ---- tokens de acesso -------------------------------------------------------

def criar_token_acesso(usuario_id: int, conta_id: int, sessao_id: uuid.UUID, expira_em: datetime) -> str:
    payload = {
        "sub": str(usuario_id),
        "cid": conta_id,
        "sid": str(sessao_id),
        "exp": int(expira_em.timestamp()),
    }
    return jwt.encode(payload, config().JWT_SECRET, algorithm="HS256")


def ler_token_acesso(token: str) -> dict | None:
    """Devolve {usuario_id, conta_id, sessao_id} ou None se inválido/expirado."""
    try:
        p = jwt.decode(token, config().JWT_SECRET, algorithms=["HS256"], options={"require": ["exp", "sub"]})
        return {"usuario_id": int(p["sub"]), "conta_id": int(p["cid"]), "sessao_id": uuid.UUID(p["sid"])}
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        return None


# ---- tokens de uso único (links de e-mail) ----------------------------------

def novo_token_uso_unico() -> tuple[str, str]:
    """Devolve (token para o link, hash sha256 para guardar no banco)."""
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


# ---- descrição amigável do aparelho -----------------------------------------

def descrever_aparelho(agente: str | None) -> str:
    ua = (agente or "").lower()
    if not ua:
        return "Aparelho desconhecido"
    if "edg/" in ua:
        nav = "Edge"
    elif "opr/" in ua or "opera" in ua:
        nav = "Opera"
    elif "firefox/" in ua:
        nav = "Firefox"
    elif "chrome/" in ua or "crios/" in ua:
        nav = "Chrome"
    elif "safari/" in ua:
        nav = "Safari"
    else:
        nav = "Navegador"
    if "iphone" in ua:
        so = "iPhone"
    elif "ipad" in ua:
        so = "iPad"
    elif "android" in ua:
        so = "Android"
    elif "windows" in ua:
        so = "Windows"
    elif "mac os" in ua or "macintosh" in ua:
        so = "Mac"
    elif "linux" in ua:
        so = "Linux"
    else:
        so = None
    return f"{nav} no {so}" if so else nav
