"""Mensagens no Microsoft Teams pelo webhook de um canal (pedido do Marcelo em 20/12/2026: o endereço era guardado
no responsável e testado, mas nenhum alerta ia para lá).

Os conectores antigos do Office 365 (os "Incoming Webhooks" de webhook.office.com) foram aposentados pela Microsoft
em maio de 2026; o endereço agora vem do app Workflows do Teams (o modelo de fluxo que posta no canal quando chega
um pedido de webhook). Esse modelo espera um Adaptive Card no formato de mensagem:
`{"type": "message", "attachments": [{"contentType": "application/vnd.microsoft.card.adaptive", "content": {…}}]}`;
um corpo só com `{"text": …}` não aparece no canal.

O card é montado só com RichTextBlock/TextRun (texto puro: o comentário do cliente não vira link nem formatação) e um
botão Action.OpenUrl, na versão 1.2 do Adaptive Card (os fluxos do Teams não mostram versões mais novas em todos os
lugares). O envio passa por `core.rede.post_json_seguro` (só https público, IP conferido, sem redirecionamento).
"""
import httpx

from toqqi.core import rede

TIPO_CARD = "application/vnd.microsoft.card.adaptive"
VERSAO = "1.2"
MAX_TEXTO = 2000


class FalhaTeams(Exception):
    """O Teams não recebeu a mensagem. `endereco`: a culpa é do endereço salvo (True) ou do Teams/da rede (False)."""

    def __init__(self, mensagem: str, endereco: bool = False):
        super().__init__(mensagem)
        self.endereco = endereco


def _texto(texto: str, negrito: bool = False, tamanho: str | None = None) -> dict:
    corrido = texto if len(texto) <= MAX_TEXTO else texto[: MAX_TEXTO - 1] + "…"
    run = {"type": "TextRun", "text": corrido}
    if negrito:
        run["weight"] = "Bolder"
    if tamanho:
        run["size"] = tamanho
    return {"type": "RichTextBlock", "inlines": [run]}


def mensagem(titulo: str, paragrafos: list[str], botao: tuple[str, str] | None = None) -> dict:
    """O corpo do POST: um Adaptive Card com o título, os parágrafos (texto puro) e o botão (rótulo, endereço)."""
    card = {
        "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
        "type": "AdaptiveCard",
        "version": VERSAO,
        "body": [_texto(titulo, negrito=True, tamanho="Medium"), *(_texto(p) for p in paragrafos)],
    }
    if botao:
        card["actions"] = [{"type": "Action.OpenUrl", "title": botao[0], "url": botao[1]}]
    return {"type": "message", "attachments": [{"contentType": TIPO_CARD, "contentUrl": None, "content": card}]}


def enviar(url: str, corpo: dict) -> None:
    """Posta no webhook. Levanta FalhaTeams com a mensagem para a tela (o endereço nunca vai para o log)."""
    try:
        resp = rede.post_json_seguro(url, corpo)
    except rede.EnderecoProibido as e:
        raise FalhaTeams(str(e), endereco=True)
    except httpx.HTTPError:
        raise FalhaTeams("Não conseguimos falar com o Teams. Confira o endereço do webhook e tente de novo.")
    if not 200 <= resp.status_code < 300:
        raise FalhaTeams(f"O Teams recusou a mensagem (código {resp.status_code}). Confira o endereço do webhook.")
