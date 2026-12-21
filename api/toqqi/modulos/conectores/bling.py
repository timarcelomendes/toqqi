"""Cliente da API v3 do Bling (OAuth 2 do aplicativo do Toqqi). O cliente autoriza o Toqqi no Bling; o Toqqi guarda o
access token (curto) e o refresh token (até 30 dias, renovado a cada uso) e chama a API com `Authorization: Bearer`.
Os avisos (webhooks) são do aplicativo: chegam todos ao mesmo endereço, com o `companyId` da empresa no Bling e a
assinatura `X-Bling-Signature-256` (HMAC-SHA256 do corpo com o client secret do aplicativo)."""
import base64
import hashlib
import hmac
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

import httpx

from toqqi.core.config import config
from toqqi.core.relogio import FUSO

log = logging.getLogger("toqqi.conectores.bling")

TEMPO = httpx.Timeout(20.0, connect=10.0)
POR_PAGINA = 100
PAUSA = 0.35  # o Bling aceita 3 pedidos por segundo
ESPERAS_LIMITE = (1.0, 2.0, 4.0)  # quando o Bling pede pausa (429): esperas antes de tentar de novo; depois, erro


class ErroBling(Exception):
    """Falha ao falar com o Bling (mensagem pronta para a tela). `motivo`: "chaves" quando o Bling não reconhece o
    aplicativo do Toqqi (client id/secret do ambiente); "codigo" quando recusou o código da autorização."""

    def __init__(self, mensagem: str, motivo: str | None = None):
        super().__init__(mensagem)
        self.motivo = motivo


def disponivel() -> bool:
    cfg = config()
    return bool(cfg.BLING_CLIENT_ID and cfg.BLING_CLIENT_SECRET)


def url_autorizar(state: str) -> str:
    cfg = config()
    return str(httpx.URL(cfg.BLING_AUTORIZAR_URL, params={"response_type": "code", "client_id": cfg.BLING_CLIENT_ID,
                                                           "state": state}))


def _basic() -> str:
    cfg = config()
    return "Basic " + base64.b64encode(f"{cfg.BLING_CLIENT_ID}:{cfg.BLING_CLIENT_SECRET}".encode()).decode()


def _tokens(corpo: dict) -> dict:
    try:
        r = httpx.post(f"{config().BLING_API_URL}/oauth/token", data=corpo, timeout=TEMPO,
                       headers={"Authorization": _basic(), "Accept": "1.0"})
    except httpx.HTTPError:
        raise ErroBling("Não conseguimos falar com o Bling. Tente de novo em instantes.")
    if r.status_code >= 400:
        # 21/12/2026: o motivo do Bling vai para o log (sem tokens nem chaves), para separar chave do app errada de
        # código ou refresh token recusado.
        try:
            corpo_erro = r.json()
        except ValueError:
            corpo_erro = {}
        erro = corpo_erro.get("error") if isinstance(corpo_erro, dict) else None
        if isinstance(erro, dict):  # a API v3 às vezes manda {"error": {"type", "message", "description"}}
            tipo, detalhe = str(erro.get("type") or ""), str(erro.get("description") or erro.get("message") or "")
        else:
            tipo, detalhe = str(erro or ""), str((corpo_erro or {}).get("error_description") or "")
        log.warning("Bling recusou o token (%s, %s): %s %s", corpo.get("grant_type"), r.status_code, tipo,
                    detalhe[:200])
        if tipo == "invalid_client" or r.status_code == 401 and corpo.get("grant_type") == "authorization_code":
            raise ErroBling("O Bling não reconheceu o aplicativo do Toqqi.", motivo="chaves")
        raise ErroBling("O Bling recusou a autorização. Conecte de novo.",
                        motivo="codigo" if corpo.get("grant_type") == "authorization_code" else None)
    d = r.json()
    expira = datetime.now(timezone.utc) + timedelta(seconds=int(d.get("expires_in") or 3600) - 60)
    return {"access": d["access_token"], "refresh": d.get("refresh_token"), "expira": expira.isoformat()}


def trocar_codigo(codigo: str) -> dict:
    return _tokens({"grant_type": "authorization_code", "code": codigo})


def renovar(refresh: str) -> dict:
    return _tokens({"grant_type": "refresh_token", "refresh_token": refresh})


def vencido(tokens: dict) -> bool:
    try:
        return datetime.fromisoformat(tokens["expira"]) <= datetime.now(timezone.utc)
    except (KeyError, ValueError, TypeError):
        return True


def _espera(r: httpx.Response, padrao: float) -> float:
    try:
        return min(max(float(r.headers.get("Retry-After") or padrao), 0.0), 10.0)
    except ValueError:
        return padrao


def pedir(tokens: dict, caminho: str, params: dict | None = None) -> dict:
    """GET na API v3 com o access token (quem chama renova antes, se `vencido`). Quando o Bling pede pausa (429),
    espera e tenta de novo até 3 vezes (o Retry-After, se vier, até 10 s); depois, erro."""
    for tentativa in range(len(ESPERAS_LIMITE) + 1):
        try:
            r = httpx.get(f"{config().BLING_API_URL}{caminho}", params=params, timeout=TEMPO,
                          headers={"Authorization": f"Bearer {tokens['access']}"})
        except httpx.HTTPError:
            raise ErroBling("Não conseguimos falar com o Bling. Tente de novo em instantes.")
        if r.status_code != 429:
            break
        if tentativa == len(ESPERAS_LIMITE):
            raise ErroBling("O Bling pediu uma pausa (limite de pedidos). Tente de novo em alguns minutos.")
        time.sleep(_espera(r, ESPERAS_LIMITE[tentativa]))
    if r.status_code == 401:
        raise ErroBling("O Bling recusou o acesso. Conecte de novo.")
    if r.status_code == 404:
        return {}
    if r.status_code >= 400:
        raise ErroBling(f"O Bling respondeu com erro ({r.status_code}).")
    return r.json() if r.content else {}


def empresa(tokens: dict) -> str | None:
    d = pedir(tokens, "/empresas/me/dados-basicos").get("data") or {}
    return str(d.get("id")) if d.get("id") else None


def contatos(tokens: dict, maximo: int):
    pagina, total = 1, 0
    while total < maximo:
        itens = pedir(tokens, "/contatos", {"pagina": pagina, "limite": POR_PAGINA}).get("data") or []
        for item in itens:
            yield item
            total += 1
            if total >= maximo:
                return
        if len(itens) < POR_PAGINA:
            return
        pagina += 1
        time.sleep(PAUSA)


def contato(tokens: dict, contato_id: str) -> dict:
    time.sleep(PAUSA)
    return pedir(tokens, f"/contatos/{contato_id}").get("data") or {}


def assinatura_valida(corpo: bytes, assinatura: str | None) -> bool:
    if not assinatura or not config().BLING_CLIENT_SECRET:
        return False
    esperado = "sha256=" + hmac.new(config().BLING_CLIENT_SECRET.encode(), corpo, hashlib.sha256).hexdigest()
    return hmac.compare_digest(esperado, assinatura.strip())


# ---- leitura dos campos ---------------------------------------------------------------------

def ativo(c: dict) -> bool:
    return str(c.get("situacao") or "A").upper() == "A"


def documento(c: dict) -> str | None:
    d = re.sub(r"[^0-9A-Za-z]", "", str(c.get("numeroDocumento") or "")).upper()
    return d if len(d) in (11, 14) else None


def email(c: dict) -> str | None:
    for campo in ("email", "emailNotaFiscal"):
        v = str(c.get(campo) or "").strip().lower()
        if "@" in v:
            return v.split(";")[0].split(",")[0].strip()
    return None


def telefone(c: dict) -> str | None:
    for campo in ("celular", "telefone"):
        v = re.sub(r"\D", "", str(c.get(campo) or ""))
        if len(v) >= 10:
            return v
    return None


def contato_do_aviso(dados: dict) -> str | None:
    c = dados.get("contato") if isinstance(dados.get("contato"), dict) else {}
    v = c.get("id") or dados.get("idContato")
    return str(v) if v else None


EVENTOS_PESQUISA = ("invoice.created", "consumer_invoice.created")
RECURSO_DO_EVENTO = {"invoice.created": "/nfe", "consumer_invoice.created": "/nfce"}


# ---- notas fiscais (valor mensal automático; conectores/notas.py) ------------------------------------------------
# Campos lidos de forma tolerante (como no RD): a API v3 traz `valorNota` e `dataEmissao` ("AAAA-MM-DD HH:MM:SS") no
# detalhe e na lista. Situação da NF-e/NFC-e no Bling: 5 autorizada, 6 emitida (DANFE), 7 registrada; 2 cancelada,
# 4 rejeitada, 9 denegada etc. O histórico só conta as três primeiras.

SITUACOES_VALIDAS = {5, 6, 7}


def valor_nota(d: dict) -> Decimal | None:
    for campo in ("valorNota", "valorTotal", "total", "valor"):
        v = d.get(campo)
        if v in (None, ""):
            continue
        try:
            n = Decimal(str(v).replace(",", ".")) if not isinstance(v, (int, float)) else Decimal(str(v))
        except InvalidOperation:
            continue
        if n.is_finite() and n >= 0:
            return n.quantize(Decimal("0.01"))
    return None


def data_nota(d: dict) -> datetime | None:
    for campo in ("dataEmissao", "dataOperacao", "data"):
        v = str(d.get(campo) or "").strip()
        if not v or v.startswith("0000"):
            continue
        try:
            dt = datetime.fromisoformat(v.replace(" ", "T"))
        except ValueError:
            continue
        return dt if dt.tzinfo else dt.replace(tzinfo=FUSO)
    return None


def situacao_valida(d: dict) -> bool:
    try:
        return int(d.get("situacao")) in SITUACOES_VALIDAS
    except (TypeError, ValueError):
        return False


def nota(tokens: dict, recurso: str, nota_id: str) -> dict:
    time.sleep(PAUSA)
    return pedir(tokens, f"{recurso}/{nota_id}").get("data") or {}


def notas(tokens: dict, recurso: str, de: date, ate: date, maximo: int):
    """As notas de saída emitidas entre `de` e `ate` (lista paginada; NF-e só de saída)."""
    pagina, total = 1, 0
    params = {"dataEmissaoInicial": f"{de.isoformat()} 00:00:00", "dataEmissaoFinal": f"{ate.isoformat()} 23:59:59",
              "limite": POR_PAGINA}
    if recurso == "/nfe":
        params["tipo"] = 1
    while total < maximo:
        itens = pedir(tokens, recurso, {**params, "pagina": pagina}).get("data") or []
        for item in itens:
            yield item
            total += 1
            if total >= maximo:
                return
        if len(itens) < POR_PAGINA:
            return
        pagina += 1
        time.sleep(PAUSA)


# ---- teste de homologação (para publicar o aplicativo na loja do Bling) ----------------------------------------------

HOMOLOGACAO = "/homologacao/produtos"
CABECALHO_HOMOLOGACAO = "x-bling-homologacao"


def homologacao(tokens: dict, renovar_tokens) -> dict:
    """Roda a sequência que o Bling exige para homologar o aplicativo (developer.bling.com.br/homologacao): GET, POST
    (com o que o GET devolveu), PUT (nome "Copo"), PATCH da situação ("I") e DELETE em /homologacao/produtos, cada
    pedido com o hash `x-bling-homologacao` da resposta anterior, um logo depois do outro (o Bling exige tudo em até 10 s
    e no máximo 2 s entre os pedidos). Numa das etapas o Bling invalida o access token de propósito: com 401, renova
    pelo refresh token (`renovar_tokens(tokens) -> tokens novos`, que também salva) e repete a etapa uma vez.
    Devolve {ok, passos: [{passo, metodo, status, ms, intervalo_ms, renovou}], erro, total_ms}."""
    base = config().BLING_API_URL
    passos: list[dict] = []
    estado = {"hash": None, "tokens": tokens, "fim_anterior": None}
    inicio = time.monotonic()

    def chamar(passo: str, metodo: str, caminho: str, corpo: dict | None = None) -> dict:
        renovou = False
        while True:
            cab = {"Authorization": f"Bearer {estado['tokens']['access']}", "Accept": "application/json"}
            if estado["hash"]:
                cab[CABECALHO_HOMOLOGACAO] = estado["hash"]
            antes = time.monotonic()
            intervalo = None if estado["fim_anterior"] is None else round((antes - estado["fim_anterior"]) * 1000)
            try:
                r = httpx.request(metodo, f"{base}{caminho}", json=corpo, headers=cab, timeout=TEMPO)
            except httpx.HTTPError:
                raise ErroBling(f"{passo}: não conseguimos falar com o Bling.")
            estado["fim_anterior"] = time.monotonic()
            if r.status_code == 401 and not renovou:
                estado["tokens"] = renovar_tokens(estado["tokens"])  # o Bling invalidou o token de propósito
                renovou = True
                continue
            passos.append({"passo": passo, "metodo": metodo, "status": r.status_code,
                           "ms": round((estado["fim_anterior"] - antes) * 1000), "intervalo_ms": intervalo,
                           "renovou": renovou})
            novo = r.headers.get(CABECALHO_HOMOLOGACAO)
            if novo:
                estado["hash"] = novo
            if r.status_code >= 400:
                raise ErroBling(f"{passo}: o Bling respondeu {r.status_code}. {_mensagem(r)}".strip())
            return r.json() if r.content else {}

    try:
        produto = chamar("1. Buscar o produto", "GET", HOMOLOGACAO).get("data") or {}
        if not isinstance(produto, dict) or not produto:
            raise ErroBling("1. Buscar o produto: o Bling não devolveu o produto de teste.")
        criado = chamar("2. Criar o produto", "POST", HOMOLOGACAO, produto).get("data") or {}
        pid = criado.get("id") if isinstance(criado, dict) else None
        if not pid:
            raise ErroBling("2. Criar o produto: o Bling não devolveu o id do produto criado.")
        chamar("3. Alterar o nome para Copo", "PUT", f"{HOMOLOGACAO}/{pid}", {**produto, "nome": "Copo"})
        chamar("4. Mudar a situação", "PATCH", f"{HOMOLOGACAO}/{pid}/situacoes", {"situacao": "I"})
        chamar("5. Apagar o produto", "DELETE", f"{HOMOLOGACAO}/{pid}")
        erro = None
    except ErroBling as e:
        erro = str(e)
    total = round((time.monotonic() - inicio) * 1000)
    return {"ok": erro is None, "passos": passos, "erro": erro, "total_ms": total}


def _mensagem(r: httpx.Response) -> str:
    try:
        d = r.json()
    except ValueError:
        return ""
    e = (d or {}).get("error") if isinstance(d, dict) else None
    if isinstance(e, dict):
        return str(e.get("description") or e.get("message") or "")[:200]
    return ""
