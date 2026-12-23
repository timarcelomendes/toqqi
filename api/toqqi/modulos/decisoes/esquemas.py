from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field
from pydantic_core import PydanticCustomError

from toqqi.core.validacao import TextoAte
from toqqi.modulos.decisoes.regras import MAX_FOLGA

Canal = Literal["whatsapp", "email", "ligacao"]
Motivo = Literal["ja_resolvido", "eu_mesmo", "nao_prioridade", "texto", "cliente_sensivel", "outro"]
Tipo = Literal["retorno_detrator", "retorno_concluido", "queda_compras"]
Quando = Literal["agora", "amanha", "segunda"]
NivelIn = Literal["desligado", "caso_a_caso", "permanente"]


def _texto_regra(v):
    if v is None:
        return None
    if not isinstance(v, str):
        return v
    v = " ".join(v.split())
    if not v:
        return None
    if len(v) < 3:
        raise PydanticCustomError("toqqi_regra", "Escreva a regra com pelo menos 3 letras.")
    if len(v) > 300:
        raise PydanticCustomError("toqqi_regra", "Use no máximo 300 caracteres.")
    return v


def _texto_obrigatorio(v):
    v = _texto_regra(v)
    if v is None:
        raise PydanticCustomError("toqqi_regra", "Escreva a regra.")
    return v


Regra = Annotated[str | None, BeforeValidator(_texto_regra)]


class AceitarIn(BaseModel):
    """Aceitar como o Toqqi decidiu (corpo vazio) ou ajustar antes: a mensagem, o assunto do e-mail, o canal, quem fala
    e quando. `regra`: guardar o que mudou como regra da casa."""
    texto: Annotated[str, Field(max_length=1500)] | None = None
    assunto: TextoAte(150) = None
    canal: Canal | None = None
    responsavel_id: int | None = None  # quem fala com o cliente (só quem aceita todas as decisões troca)
    quando: Quando = "agora"
    folga: Annotated[int, Field(ge=0, le=MAX_FOLGA)] = 0  # segundos para desfazer o que sai agora
    regra: Regra = None


class RecusarIn(BaseModel):
    motivo: Motivo
    detalhe: TextoAte(300) = None
    regra: Regra = None


class TipoConfigIn(BaseModel):
    nivel: NivelIn | None = None
    delegar: bool | None = None


class ConfigDecisoesIn(BaseModel):
    pausado: bool | None = None
    valor_caso_a_caso: Annotated[Decimal, Field(ge=0, le=Decimal("9999999999.99"), decimal_places=2)] | None = None
    max_por_dia: Annotated[int, Field(ge=1, le=200)] | None = None
    tipos: dict[Tipo, TipoConfigIn] | None = None


class RegraIn(BaseModel):
    texto: Annotated[str, BeforeValidator(_texto_obrigatorio)]
    tipo: Tipo | None = None
