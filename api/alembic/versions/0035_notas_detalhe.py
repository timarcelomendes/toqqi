"""Notas fiscais: o valor que falta, buscado no detalhe (20/12/2026, conferência da leitura das notas do Bling).

A referência oficial da API v3 do Bling mostra que a lista de notas (`GET /nfe` e `GET /nfce`) não traz `valorNota`:
o valor só vem no detalhe de cada nota. O histórico de 12 meses gravava as notas sem valor. Agora o Toqqi completa o
valor aos poucos (`servico_bling.completar_valores`, na tarefa `conectores`), lendo o detalhe de cada nota sem valor.
- `notas_fiscais.detalhe_lido_em`: quando o detalhe foi lido (com ou sem valor); só as notas sem valor e sem essa data
  entram na fila, então uma nota que o Bling não devolve não é pedida de novo a cada rodada.
- índice parcial da fila (as sem valor e ainda não lidas, das mais novas para as mais antigas).

Revision ID: 0035_notas_detalhe
Revises: 0034_whatsapp_chave_app
"""
from alembic import op

revision = "0035_notas_detalhe"
down_revision = "0034_whatsapp_chave_app"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE notas_fiscais ADD COLUMN detalhe_lido_em timestamptz")
    op.execute("CREATE INDEX notas_fiscais_sem_valor_idx ON notas_fiscais (conta_id, emitida_em DESC) "
               "WHERE valor IS NULL AND detalhe_lido_em IS NULL")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS notas_fiscais_sem_valor_idx")
    op.execute("ALTER TABLE notas_fiscais DROP COLUMN detalhe_lido_em")
