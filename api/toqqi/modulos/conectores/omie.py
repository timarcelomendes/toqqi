"""Cliente da API do Omie (POST JSON em https://app.omie.com.br/api/v1/<grupo>/<recurso>/ com `call`, `app_key`,
`app_secret` e `param`). Só o que o conector usa: conferir as chaves, listar os clientes (páginas de 100), consultar
um cliente e listar as NF-e emitidas (ListarNF, 21/12/2026: o valor mensal automático pelas notas, como no Bling).
Os avisos (webhooks) do Omie são cadastrados pelo próprio cliente no portal do desenvolvedor do Omie, com o
endereço que o Toqqi mostra; a leitura do aviso é tolerante ao nome do campo do cliente."""
import re
import time
from datetime import date, datetime, time as hora
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import httpx

BASE = "https://app.omie.com.br/api/v1"
TEMPO = httpx.Timeout(30.0, connect=10.0)
POR_PAGINA = 100
# Limite de consumo do Omie (240 pedidos por minuto por método, 4 ao mesmo tempo; consulta repetida bloqueada por 60 s):
# quando ele recusa por consumo, o Toqqi espera e tenta de novo até 2 vezes (até 10 s cada); depois, erro.
ESPERAS_CONSUMO = (3.0, 8.0)
_CONSUMO = re.compile(r"consumo|redundante|bloquead|aguarde|too many|limite de requisi", re.I)


class ErroOmie(Exception):
    """Falha ao falar com o Omie (mensagem pronta para a tela)."""


def _uma_chamada(caminho: str, corpo: dict) -> tuple[httpx.Response, dict]:
    try:
        r = httpx.post(f"{BASE}{caminho}", json=corpo, timeout=TEMPO)
    except httpx.TimeoutException:
        raise ErroOmie("O Omie demorou para responder. Tente de novo em instantes.")
    except httpx.HTTPError:
        raise ErroOmie("Não conseguimos falar com o Omie. Tente de novo em instantes.")
    try:
        dados = r.json() if r.content else {}
    except ValueError:
        if r.status_code in (425, 429):
            return r, {}
        raise ErroOmie("O Omie respondeu num formato inesperado.")
    return r, dados if isinstance(dados, dict) else {}


def _por_consumo(r: httpx.Response, falha: str) -> bool:
    return r.status_code in (425, 429) or bool(falha and _CONSUMO.search(falha))


def _chamar(caminho: str, call: str, chaves: dict, param: dict) -> dict:
    corpo = {"call": call, "app_key": chaves["app_key"], "app_secret": chaves["app_secret"], "param": [param]}
    for tentativa in range(len(ESPERAS_CONSUMO) + 1):
        r, dados = _uma_chamada(caminho, corpo)
        falha = str(dados.get("faultstring") or "")
        if not _por_consumo(r, falha):
            break
        if tentativa == len(ESPERAS_CONSUMO):
            raise ErroOmie("O Omie pediu uma pausa (limite de consumo da API). Tente de novo em 1 minuto.")
        segundos = re.search(r"(\d+)\s*segundo", falha)
        time.sleep(min(float(segundos.group(1)) if segundos else ESPERAS_CONSUMO[tentativa], 10.0))
    falha = dados.get("faultstring")
    if r.status_code >= 400 or falha:
        texto = str(falha or "")
        if re.search(r"app_key|app_secret|chave|acesso", texto, re.I):
            raise ErroOmie("O Omie recusou as chaves. Confira o App Key e o App Secret do aplicativo.")
        if "Não existem registros" in texto:
            return {}
        raise ErroOmie(f"O Omie respondeu com erro: {texto[:150] or r.status_code}")
    return dados


def conferir(chaves: dict) -> None:
    _chamar("/geral/clientes/", "ListarClientes", chaves,
            {"pagina": 1, "registros_por_pagina": 1, "apenas_importado_api": "N"})


def clientes(chaves: dict, maximo: int):
    pagina, total = 1, 0
    while total < maximo:
        dados = _chamar("/geral/clientes/", "ListarClientes", chaves,
                        {"pagina": pagina, "registros_por_pagina": POR_PAGINA, "apenas_importado_api": "N"})
        itens = dados.get("clientes_cadastro") or []
        for item in itens:
            yield item
            total += 1
            if total >= maximo:
                return
        if not itens or pagina >= int(dados.get("total_de_paginas") or 1):
            return
        pagina += 1


def cliente(chaves: dict, codigo: str) -> dict:
    return _chamar("/geral/clientes/", "ConsultarCliente", chaves, {"codigo_cliente_omie": int(codigo)})


# ---- leitura dos campos ---------------------------------------------------------------------

def primeiro_email(texto) -> str | None:
    for parte in re.split(r"[;,\s]+", str(texto or "")):
        if "@" in parte:
            return parte.strip().lower()
    return None


def telefone(c: dict) -> str | None:
    numero = re.sub(r"\D", "", f"{c.get('telefone1_ddd') or ''}{c.get('telefone1_numero') or ''}")
    return numero or None


def documento(c: dict) -> str | None:
    d = re.sub(r"[^0-9A-Za-z]", "", str(c.get("cnpj_cpf") or "")).upper()
    return d if len(d) in (11, 14) else None


def nome_empresa(c: dict) -> str | None:
    return (str(c.get("nome_fantasia") or "").strip() or str(c.get("razao_social") or "").strip() or None)


def ativo(c: dict) -> bool:
    return str(c.get("inativo") or "N").upper() != "S"


CAMPOS_CLIENTE = ("idCliente", "codigo_cliente_omie", "codigo_cliente", "nCodCli", "codCliente")


def cliente_do_aviso(evento: dict) -> str | None:
    """O código do cliente no aviso, procurando os nomes que o Omie usa (também dentro de `cabecalho`)."""
    for lugar in (evento, evento.get("cabecalho") or {}, evento.get("pedido") or {}):
        if isinstance(lugar, dict):
            for campo in CAMPOS_CLIENTE:
                if lugar.get(campo):
                    return str(lugar[campo])
    return None


TOPICOS_PESQUISA = ("VendaProduto.Faturada", "NFe.NotaAutorizada", "OrdemServico.Faturada", "NFSe.NotaAutorizada")


# ---- notas fiscais (NF-e de saída; ListarNF em produtos/nfconsultar) ---------------------------------------------

FUSO = ZoneInfo("America/Sao_Paulo")


def pagina_notas(chaves: dict, de: date, ate: date, pagina: int) -> tuple[list[dict], int]:
    """Uma página das NF-e emitidas entre `de` e `ate` (datas de emissão, inclusive): (itens, total de páginas)."""
    dados = _chamar("/produtos/nfconsultar/", "ListarNF", chaves,
                    {"pagina": pagina, "registros_por_pagina": POR_PAGINA, "apenas_importado_api": "N",
                     "dEmiInicial": de.strftime("%d/%m/%Y"), "dEmiFinal": ate.strftime("%d/%m/%Y"), "tpNF": "1"})
    itens = dados.get("nfCadastro") or []
    return [i for i in itens if isinstance(i, dict)], int(dados.get("total_de_paginas") or 1)


def _data(texto) -> datetime | None:
    try:
        d = datetime.strptime(str(texto or "").strip(), "%d/%m/%Y").date()
    except ValueError:
        return None
    return datetime.combine(d, hora(12), tzinfo=FUSO)


def _valor(v) -> Decimal | None:
    if v in (None, ""):
        return None
    try:
        return Decimal(str(v).replace(",", ".")).quantize(Decimal("0.01"))
    except InvalidOperation:
        return None


def nota_da_lista(item: dict) -> dict | None:
    """A nota da listagem, pronta para gravar: {chave, cliente, valor, emitida_em, numero, cancelada}. None para o que
    não conta como venda: entrada, homologação (teste), devolução ou sem cliente/identificação."""
    ide = item.get("ide") or {}
    compl = item.get("compl") or {}
    dest = item.get("nfDestInt") or {}
    tot = (item.get("total") or {}).get("ICMSTot") or {}
    entrada, teste, devolucao = (str(ide.get("tpNF") or "1") != "1", str(ide.get("tpAmb") or "1") == "2",
                                 str(ide.get("finNFe") or "1") == "4")
    if entrada or teste or devolucao:
        return None
    cliente = str(dest.get("nCodCli") or "").strip()
    nid = str(compl.get("nIdNF") or "").strip()
    numero = str(ide.get("nNF") or "").strip()
    if nid:
        chave = f"nfe:{nid}"
    elif numero:
        chave = f"nfe:{ide.get('mod') or '55'}-{ide.get('serie') or '1'}-{numero}"
    else:
        return None
    if not cliente or cliente == "0":
        return None
    return {"chave": chave, "cliente": cliente, "valor": _valor(tot.get("vNF")), "emitida_em": _data(ide.get("dEmi")),
            "numero": numero or None, "cancelada": bool(str(ide.get("dCan") or "").strip())}
