from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Curto = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]


class ImasIn(BaseModel):
    """Os clientes que vão ter um ímã; sem a lista, todos."""
    empresas: Annotated[list[int], Field(max_length=5000)] | None = None


class ToqueIn(BaseModel):
    cara: Literal["feliz", "neutro", "triste"]
    texto: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    nome: Curto | None = None
