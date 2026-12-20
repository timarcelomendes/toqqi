"""WhatsApp: a chave secreta do app da Meta de cada conta (pedido do Marcelo em 20/12/2026, "Resolver" os consertos de
claude/toqqi-agente.md).

Quem conecta o próprio app da Meta (o caminho do guia) recebe os avisos do webhook assinados com a chave secreta desse
app, não com a da plataforma (`WHATSAPP_APP_SECRET`); até aqui todo aviso dessas contas voltava 401 (nem o SAIR
chegava).
- `whatsapp_contas.app_secret_cifrado`: a chave secreta do app (cifrada como o token, `core.segredos`); null = a conta
  usa o app da plataforma (ou ainda não informou).
- `whatsapp_contas.ultimo_aviso_em`: quando chegou o último aviso aceito para o número (a tela mostra se a ligação
  com a Meta está funcionando).

Revision ID: 0034_whatsapp_chave_app
Revises: 0033_notas_fiscais
"""
from alembic import op

revision = "0034_whatsapp_chave_app"
down_revision = "0033_notas_fiscais"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE whatsapp_contas ADD COLUMN app_secret_cifrado text")
    op.execute("ALTER TABLE whatsapp_contas ADD COLUMN ultimo_aviso_em timestamptz")


def downgrade() -> None:
    op.execute("ALTER TABLE whatsapp_contas DROP COLUMN ultimo_aviso_em")
    op.execute("ALTER TABLE whatsapp_contas DROP COLUMN app_secret_cifrado")
