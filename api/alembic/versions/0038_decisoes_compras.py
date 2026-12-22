"""Decisões: o tipo `queda_compras` (o cliente que parou de comprar, ou que está comprando bem menos).

Os CHECK de `decisoes.tipo` e `regras_casa.tipo` ganham o tipo; `decisoes_config.compras_em` guarda quando o Toqqi olhou
as compras da conta pela última vez (uma vez por dia).

Revision ID: 0038_decisoes_compras
Revises: 0037_decisoes_retorno
"""
from alembic import op

revision = "0038_decisoes_compras"
down_revision = "0037_decisoes_retorno"
branch_labels = None
depends_on = None

NOVOS = "('retorno_detrator', 'retorno_concluido', 'queda_compras')"
VELHOS = "('retorno_detrator', 'retorno_concluido')"


def _trocar(tipos: str) -> None:
    for tabela in ("decisoes", "regras_casa"):
        op.execute(f"ALTER TABLE {tabela} DROP CONSTRAINT {tabela}_tipo_check")
        op.execute(f"ALTER TABLE {tabela} ADD CONSTRAINT {tabela}_tipo_check CHECK (tipo IN {tipos})")


def upgrade() -> None:
    _trocar(NOVOS)
    op.execute("ALTER TABLE decisoes_config ADD COLUMN compras_em timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE decisoes_config DROP COLUMN compras_em")
    op.execute("DELETE FROM regras_casa WHERE tipo = 'queda_compras'")
    op.execute("DELETE FROM decisoes WHERE tipo = 'queda_compras'")
    _trocar(VELHOS)
