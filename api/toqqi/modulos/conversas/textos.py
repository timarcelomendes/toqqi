"""As palavras da conversa difícil (docs/api-conversas.md §2): a frase da notícia, o que vai na mensagem, o que dizer ao
telefone e o assunto do e-mail. Sem banco. Os textos saem prontos e a pessoa muda o que quiser antes de contar.

O nome do cliente e quem fala não ficam no texto: `completo` põe a saudação ("Olá, Paula! Aqui é Carla, da Aurora.")
na hora de mandar, com o contato e o vendedor de cada um.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from toqqi.core.ia import cortar

MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro")
SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
DIAS_POR_EXTENSO = {1: "um dia", 2: "dois dias", 3: "três dias", 4: "quatro dias", 5: "cinco dias", 7: "uma semana",
                    14: "duas semanas"}
PORQUES = {
    "preco": {"fornecedor": "o custo dos fornecedores subiu", "frete": "o frete ficou mais caro",
              "custos": "os nossos custos subiram"},
    "atraso": {"transportadora": "a transportadora teve um problema", "estoque": "faltou produto no nosso estoque",
               "estrada": "houve um problema na estrada"},
}


@dataclass(frozen=True)
class Textos:
    frase: str
    texto: str
    roteiro: str
    assunto: str


def por_extenso(d: date) -> str:
    return f"{'1º' if d.day == 1 else d.day} de {MESES[d.month - 1]}"


def _dia(d: date, hoje: date) -> str:
    """"hoje", "amanhã", "quinta" (nos próximos seis dias) ou "10 de janeiro"."""
    n = (d - hoje).days
    return {0: "hoje", 1: "amanhã"}.get(n) or (SEMANA[d.weekday()] if 1 < n < 7 else por_extenso(d))


def percentual(v: Decimal) -> str:
    return f"{format(v.normalize(), 'f').replace('.', ',')}%"


def _porque(tipo: str, motivo: str | None) -> str:
    return f", porque {PORQUES[tipo][motivo]}" if motivo else ""


def preco(quanto: Decimal, a_partir: date, motivo: str | None, hoje: date) -> Textos:
    quando, pct = ("hoje" if a_partir <= hoje else por_extenso(a_partir)), percentual(quanto)
    corpo = f"A partir de {quando}, os nossos preços sobem {pct}{_porque('preco', motivo)}."
    ate = "" if a_partir <= hoje else " Os pedidos feitos até lá saem no preço de hoje."
    return Textos(f"O preço sobe {pct} a partir de {quando}.",
                  f"{corpo}{ate} Se quiser conversar sobre isso, é só responder.",
                  f"Quis falar com você antes de mandar uma mensagem. {corpo}{ate} Como isso fica para você?",
                  f"Os nossos preços a partir de {quando}")


def atraso(dia: date, dias: int, motivo: str | None, hoje: date) -> Textos:
    quando, quanto = _dia(dia, hoje), DIAS_POR_EXTENSO.get(dias, f"{dias} dias")
    corpo = f"A entrega prevista para {quando} vai atrasar {quanto}{_porque('atraso', motivo)}."
    return Textos(f"As entregas de {quando} atrasam {quanto}.",
                  f"{corpo} Desculpe o transtorno. Se isso complicar o seu lado, responda aqui para a gente resolver.",
                  f"Quis avisar por telefone. {corpo} Desculpe o transtorno. O que isso muda para você?",
                  "Sobre a sua entrega")


def vendedor(sai: str, entra: str, conta: str) -> Textos:
    return Textos(f"{entra} cuida dos clientes de {sai} a partir de hoje.",
                  f"A partir de hoje, quem cuida de você sou eu, no lugar de {sai}. O que você precisar, pode falar "
                  "comigo. Qual é o melhor horário para a gente conversar?",
                  f"A partir de hoje, quem cuida de você sou eu, no lugar de {sai}. Como vocês trabalhavam? O que não "
                  "pode mudar?",
                  cortar(f"Quem cuida de você na {conta}", 150))


def outra(texto: str, conta: str) -> Textos:
    uma_linha = " ".join(texto.split())
    primeira = uma_linha.split(". ")[0].rstrip(".")
    return Textos(cortar(primeira, 110) + ("" if len(primeira) > 110 else "."), texto, texto,
                  cortar(f"Um aviso da {conta}", 150))


def completo(texto: str, canal: str, nome: str, quem: str, conta: str) -> str:
    """O que o cliente lê (ou ouve): a saudação de cada um e a notícia."""
    eu = f"Aqui é {quem}, da {conta}." if quem else f"Aqui é da {conta}."
    if canal == "ligacao":
        return f"{nome}, tudo bem? {eu} {texto}"
    return f"Olá, {nome}! {eu}" + ("\n\n" if canal == "email" else " ") + texto
