"""Regras das decisões do Toqqi sem banco (docs/api-decisoes.md): tipos, níveis, motivos de recusa, canais, prazos e
os limites duros que nenhum nível muda."""
import re
from datetime import timedelta

from toqqi.core.texto import telefone_canonico
from toqqi.modulos.respostas.temas import normalizar

# tipo → camada, rótulo e descrição (a tela de Configurações › Toqqi decide mostra nesta ordem)
TIPOS: dict[str, dict] = {
    "retorno_detrator": {
        "camada": "cliente",
        "rotulo": "Retorno ao cliente insatisfeito",
        "descricao": "Quando chega uma nota baixa (NPS de 0 a 6 ou CSAT 1 e 2), o Toqqi decide quem fala com o "
                     "cliente, por onde e com que mensagem.",
    },
    "retorno_concluido": {
        "camada": "cliente",
        "rotulo": "Contar ao cliente o que foi feito",
        "descricao": "Quando um plano de ação que nasceu de uma resposta é concluído, o Toqqi escreve o retorno "
                     "(\"você falou, nós fizemos\") e decide por onde mandar.",
    },
    "queda_compras": {
        "camada": "cliente",
        "rotulo": "Cliente que parou de comprar",
        "descricao": "Quando as notas fiscais do seu ERP mostram que um cliente parou, ou está comprando bem menos que "
                     "o normal dele, o Toqqi decide quem fala com ele, por onde e com que mensagem.",
    },
}
CAMADAS = {"cliente": "Cliente", "semana": "Semana", "gestao": "Gestão"}
# 0040: o toque que o gestor dá por conta própria (docs/api-ritmo.md §4). Fica fora de `TIPOS`: não é decisão do Toqqi,
# então não se configura, não expira e não entra no resultado nem no Boletim.
TOQUE = "toque"
# 0041: a notícia contada numa conversa (docs/api-conversas.md). Também não é decisão do Toqqi, e não conta como toque:
# não aparece na fila, não pinta a carinha de "tocado" e não ocupa os 14 dias entre uma mensagem e outra.
NOTICIA = "noticia"
PROPRIOS = (TOQUE, NOTICIA)
# 0041: o canal da resposta que o cliente deu pelo ímã (docs/api-imas.md): ele chamou, então quem responde não espera
# os 14 dias, e "mais ou menos" também pede um toque.
IMA = "ima"
ROTULOS_TIPO = {**{t: x["rotulo"] for t, x in TIPOS.items()}, TOQUE: "Toque por conta própria",
                NOTICIA: "Notícia contada"}

NIVEIS = ("desligado", "caso_a_caso", "permanente")
NIVEL_PADRAO = "caso_a_caso"
ROTULOS_NIVEL = {
    "desligado": "Desligado",
    "caso_a_caso": "Aceite caso a caso",
    "permanente": "Aceite permanente",
}

MOTIVOS = {
    "ja_resolvido": "Já foi resolvido",
    "eu_mesmo": "Eu mesmo vou cuidar",
    "nao_prioridade": "Não é prioridade agora",
    "texto": "A mensagem não está boa",
    "cliente_sensivel": "Cliente sensível, pede cuidado especial",
    "outro": "Outro motivo",
}

CANAIS = {"whatsapp": "WhatsApp do responsável", "email": "E-mail", "ligacao": "Ligação"}

# depois disso a decisão expira
VALIDADE = {"retorno_detrator": timedelta(days=2), "retorno_concluido": timedelta(days=5),
            "queda_compras": timedelta(days=5)}
MAX_QUEDAS_POR_DIA = 5  # as de maior valor primeiro: a primeira leitura não enche a fila
INTERVALO_QUEDA = timedelta(days=45)  # a mesma empresa não volta por queda nas compras antes disso
LER_COMPRAS_A_CADA = timedelta(hours=20)
JANELA_CANDIDATAS = timedelta(days=3)  # só ações criadas nos últimos 3 dias viram decisão (nada do histórico)
INTERVALO_CONTATO = timedelta(days=14)  # no máximo 1 mensagem do Toqqi por contato a cada 14 dias
JANELA_RESULTADO = timedelta(days=60)  # o resultado fecha em 60 dias (voltou a comprar ou não)
JANELA_NOTA_DEPOIS = timedelta(days=90)
MAX_FOLGA = 30  # segundos para desfazer um toque que sai "agora" (docs/api-ritmo.md §3)
DESFAZER_RECUSA = timedelta(minutes=10)
MIN_PARA_PERMANENTE = 20  # aceitas sem ajuste antes de o Toqqi oferecer o aceite permanente
MAX_REGRAS = 30
MAX_POR_DIA_PADRAO = 20
AVISO_A_CADA = timedelta(hours=3)  # o e-mail "Para você decidir" sai no máximo a cada 3 h, das 8h às 20h
AVISO_DAS, AVISO_ATE = 8, 20
MAX_TEXTO = 1500
MAX_TEXTO_WHATSAPP = 700
MAX_ASSUNTO = 150

# Texto que fala nisto sempre pede aceite caso a caso, mesmo com o aceite permanente (sem acento, minúsculas;
# prefixos: "devolu" pega devolução, devolver, devolvemos).
PALAVRAS_CASO_A_CASO = ("desconto", "abatimento", "reembolso", "reembols", "estorno", "estorn", "devolu", "devolv",
                        "troca", "trocar", "trocamos", "brinde", "bonifica", "credito", "prazo", "gratis", "gratuit",
                        "frete", "multa", "indeniza", "compensa")
_PALAVRAS = re.compile(r"\b(?:" + "|".join(PALAVRAS_CASO_A_CASO) + r")")
_CELULAR = re.compile(r"55[1-9][0-9]9[0-9]{8}")


def nivel(cfg, tipo: str) -> str:
    valor = (getattr(cfg, "niveis", None) or {}).get(tipo)
    return valor if valor in NIVEIS else NIVEL_PADRAO


def delegado(cfg, tipo: str) -> bool:
    return bool((getattr(cfg, "delegar", None) or {}).get(tipo))


def texto_pede_caso_a_caso(*textos: str | None) -> bool:
    """O texto promete algo que só o gestor pode aceitar (desconto, prazo, reembolso, troca…)."""
    return any(_PALAVRAS.search(normalizar(t)) for t in textos if t)


def celular(telefone: str | None) -> str | None:
    """O celular brasileiro em dígitos com 55 (o que o wa.me aceita), ou None (fixo, estrangeiro ou vazio)."""
    if not telefone:
        return None
    d = telefone_canonico(telefone)
    if len(d) in (10, 11):
        d = "55" + d
    return d if _CELULAR.fullmatch(d) else None


def primeiro_nome(nome: str | None) -> str:
    return (nome or "").strip().split(" ")[0] if nome else ""
