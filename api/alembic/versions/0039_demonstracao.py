"""Conta de demonstração: `contas.demonstracao` marca a conta com a empresa inventada (uma só), que não manda nada para
fora e não entra nos números da Plataforma.

Revision ID: 0039_demonstracao
Revises: 0038_decisoes_compras
"""
from alembic import op

revision = "0039_demonstracao"
down_revision = "0038_decisoes_compras"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE contas ADD COLUMN demonstracao boolean NOT NULL DEFAULT false")
    op.execute("CREATE UNIQUE INDEX contas_uma_demonstracao ON contas (demonstracao) WHERE demonstracao")


def downgrade() -> None:
    op.execute("ALTER TABLE contas DROP COLUMN demonstracao")
