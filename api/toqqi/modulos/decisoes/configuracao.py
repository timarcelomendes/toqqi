"""A configuração das decisões de uma conta (`decisoes_config`, uma linha por conta, criada na primeira leitura)."""
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from toqqi.modelos import DecisoesConfig
from toqqi.modulos.decisoes.regras import MAX_POR_DIA_PADRAO


def padrao() -> DecisoesConfig:
    return DecisoesConfig(pausado=False, niveis={}, delegar={}, permanente_por={}, valor_caso_a_caso=None,
                          max_por_dia=MAX_POR_DIA_PADRAO, avisado_em=None, compras_em=None)


def obter(s: Session, criar: bool = True, travar: bool = False) -> DecisoesConfig:
    """A da conta da transação. Sem registro: cria com os padrões (ou, com criar=False, um objeto não gravado)."""
    consulta = select(DecisoesConfig)
    if travar:
        consulta = consulta.with_for_update()
    cfg = s.scalar(consulta)
    if cfg is not None or not criar:
        return cfg if cfg is not None else padrao()
    s.execute(insert(DecisoesConfig).values(pausado=False)
              .on_conflict_do_nothing(index_elements=[DecisoesConfig.conta_id]))
    return s.scalar(consulta)
