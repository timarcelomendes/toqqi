"""Decisões: o tipo `retorno_concluido` (contar ao cliente o que foi feito, quando o plano de ação é concluído).

Só os CHECK de `decisoes.tipo` e `regras_casa.tipo` mudam. O aceite pelo e-mail (link assinado) e a seção das decisões
no resumo semanal e no relatório mensal não pedem tabela nova.

Revision ID: 0037_decisoes_retorno
Revises: 0036_decisoes
"""
from alembic import op

revision = "0037_decisoes_retorno"
down_revision = "0036_decisoes"
branch_labels = None
depends_on = None

NOVOS = "('retorno_detrator', 'retorno_concluido')"
VELHOS = "('retorno_detrator')"


def _trocar(tipos: str) -> None:
    op.execute("ALTER TABLE decisoes DROP CONSTRAINT decisoes_tipo_check")
    op.execute(f"ALTER TABLE decisoes ADD CONSTRAINT decisoes_tipo_check CHECK (tipo IN {tipos})")
    op.execute("ALTER TABLE regras_casa DROP CONSTRAINT regras_casa_tipo_check")
    op.execute(f"ALTER TABLE regras_casa ADD CONSTRAINT regras_casa_tipo_check CHECK (tipo IN {tipos})")


def upgrade() -> None:
    _trocar(NOVOS)


def downgrade() -> None:
    op.execute("DELETE FROM regras_casa WHERE tipo = 'retorno_concluido'")
    op.execute("DELETE FROM decisoes WHERE tipo = 'retorno_concluido'")
    _trocar(VELHOS)
