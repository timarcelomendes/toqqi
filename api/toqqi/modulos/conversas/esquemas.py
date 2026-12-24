from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=1200)]


class NoticiaIn(BaseModel):
    """A notícia: o tipo e os números dela. Cada tipo usa os seus campos (`servico._textos` confere)."""
    tipo: Literal["preco", "atraso", "vendedor", "outra"]
    percentual: Annotated[Decimal, Field(gt=0, le=100, max_digits=5, decimal_places=2)] | None = None  # preco
    a_partir: date | None = None  # preco
    motivo: Literal["fornecedor", "frete", "custos", "transportadora", "estoque", "estrada"] | None = None
    dia: date | None = None  # atraso: a entrega que atrasa
    dias: Annotated[int, Field(ge=1, le=60)] | None = None  # atraso: quanto
    sai_id: int | None = None  # vendedor
    entra_id: int | None = None  # vendedor
    escrito: Texto | None = None  # outra
    para: Literal["todos", "semana"] = "todos"  # semana: só quem comprou nos últimos sete dias
    por_onde: Literal["email", "whatsapp"] = "email"  # como avisar quem pode ser avisado


class ConversaIn(NoticiaIn):
    """Começar a conversa: a notícia, os textos como ficaram na tela e quem mudou de grupo."""
    texto: Texto | None = None
    roteiro: Texto | None = None
    assunto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=150)] | None = None
    grupos: dict[int, Literal["avisar", "ligar", "esperar"]] = {}


class ClienteDaConversaIn(BaseModel):
    """O que a pessoa fez com um cliente: contou (por onde e com que palavras), tirou da conversa ou trouxe de volta."""
    acao: Literal["contei", "fora", "voltar"]
    canal: Literal["whatsapp", "email", "ligacao"] | None = None
    texto: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1500)] | None = None
