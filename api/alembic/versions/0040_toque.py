"""Decisões: o tipo `toque`, o que o gestor dá por conta própria, em qualquer cliente (docs/api-ritmo.md §4).

Revision ID: 0040_toque
Revises: 0039_demonstracao
"""
from alembic import op

revision = "0040_toque"
down_revision = "0039_demonstracao"
branch_labels = None
depends_on = None

DO_TOQQI = "'retorno_detrator', 'retorno_concluido', 'queda_compras'"


def _trocar(tipos: str) -> None:
    op.execute("ALTER TABLE decisoes DROP CONSTRAINT decisoes_tipo_check")
    op.execute(f"ALTER TABLE decisoes ADD CONSTRAINT decisoes_tipo_check CHECK (tipo IN ({tipos}))")


def upgrade() -> None:
    _trocar(f"{DO_TOQQI}, 'toque'")


def downgrade() -> None:
    op.execute("DELETE FROM decisoes WHERE tipo = 'toque'")
    _trocar(DO_TOQQI)
