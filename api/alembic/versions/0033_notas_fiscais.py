"""Notas fiscais dos ERPs (pedido do Marcelo em 19/12/2026, "concordo com as propostas" de claude/toqqi-oportunidades.md).

- `notas_fiscais` (padrão das tabelas da conta: conta_id DEFAULT app_conta() com CASCADE, RLS com FORCE e a política de
  sempre): uma linha por nota recebida do ERP (aviso ou histórico), com o cliente no ERP (`cliente_externo`, ex.:
  `bling:123`), a empresa do Toqqi quando já se sabe (SET NULL se ela for apagada), o valor e a data de emissão. Serve
  para duas coisas:
  - o valor mensal automático da empresa (`empresas.valor_mensal_auto`), calculado pelas notas dos últimos 12 meses;
  - a pesquisa adiada: com "enviar N dias depois da nota", a pesquisa fica em `pesquisa` (lista de pedidos de
    pesquisa, já com o contato resolvido) até `pesquisar_em`; a tarefa `conectores` envia e marca `pesquisada_em`.
  Única por (conta, provedor, chave): o mesmo aviso repetido não conta duas vezes.
- `empresas.valor_mensal_auto`: o valor mensal veio das notas. Gatilho `empresas_valor_manual` (BEFORE UPDATE OF
  valor_mensal): mudança de valor que não vem das notas (`app.empresa_origem` diferente de `notas`) desliga o
  automático, para o Toqqi nunca sobrescrever o que alguém digitou.
- `empresa_historico.origem` aceita `notas` (a linha do tempo da empresa mostra "pelas notas fiscais").

Revision ID: 0033_notas_fiscais
Revises: 0032_bling_instalacoes
"""
import os
import re

from alembic import op

revision = "0033_notas_fiscais"
down_revision = "0032_bling_instalacoes"
branch_labels = None
depends_on = None

CONTA = "conta_id bigint NOT NULL DEFAULT app_conta() REFERENCES contas(id) ON DELETE CASCADE"
ORIGENS = "'tela','importacao','api','migracao','sistema'"


def _papel_app() -> str:
    papel = os.environ.get("APP_DB_ROLE", "toqqi_app")
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", papel):
        raise ValueError("APP_DB_ROLE inválido")
    return papel


def _origens(lista: str) -> None:
    op.execute("ALTER TABLE empresa_historico DROP CONSTRAINT empresa_historico_origem_check")
    op.execute(f"ALTER TABLE empresa_historico ADD CONSTRAINT empresa_historico_origem_check CHECK (origem IN ({lista}))")


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE notas_fiscais (
            id bigserial PRIMARY KEY,
            {CONTA},
            provedor text NOT NULL CHECK (provedor IN ('bling', 'omie')),
            chave text NOT NULL CHECK (length(chave) BETWEEN 1 AND 120),
            numero text CHECK (length(numero) <= 60),
            cliente_externo text NOT NULL CHECK (length(cliente_externo) BETWEEN 1 AND 120),
            empresa_id bigint,
            valor numeric(14,2) CHECK (valor >= 0),
            emitida_em timestamptz NOT NULL,
            pesquisa jsonb CHECK (pesquisa IS NULL OR jsonb_typeof(pesquisa) = 'array'),
            pesquisar_em timestamptz,
            pesquisada_em timestamptz,
            criada_em timestamptz NOT NULL DEFAULT now(),
            UNIQUE (conta_id, provedor, chave),
            CONSTRAINT notas_fiscais_pesquisa_com_data CHECK ((pesquisa IS NULL) = (pesquisar_em IS NULL)),
            FOREIGN KEY (empresa_id, conta_id) REFERENCES empresas(id, conta_id) ON DELETE SET NULL (empresa_id)
        )
    """)
    op.execute("CREATE INDEX notas_fiscais_empresa_idx ON notas_fiscais (conta_id, empresa_id, emitida_em)")
    op.execute("CREATE INDEX notas_fiscais_cliente_idx ON notas_fiscais (conta_id, cliente_externo) "
               "WHERE empresa_id IS NULL")
    op.execute("CREATE INDEX notas_fiscais_pesquisar_idx ON notas_fiscais (pesquisar_em) "
               "WHERE pesquisar_em IS NOT NULL AND pesquisada_em IS NULL")
    op.execute("ALTER TABLE notas_fiscais ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE notas_fiscais FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY isolamento_conta ON notas_fiscais
            USING (conta_id = app_conta() OR app_sistema())
            WITH CHECK (conta_id = app_conta() OR app_sistema())
    """)
    papel = _papel_app()
    op.execute(f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{papel}') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON notas_fiscais TO {papel};
                GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {papel};
            ELSE
                RAISE WARNING 'Papel % não existe: permissões não concedidas', '{papel}';
            END IF;
        END $$
    """)

    op.execute("ALTER TABLE empresas ADD COLUMN valor_mensal_auto boolean NOT NULL DEFAULT false")
    op.execute("""
        CREATE FUNCTION empresas_valor_manual() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.valor_mensal IS DISTINCT FROM OLD.valor_mensal
               AND coalesce(current_setting('app.empresa_origem', true), '') <> 'notas' THEN
                NEW.valor_mensal_auto := false;
            END IF;
            RETURN NEW;
        END $$
    """)
    op.execute("""
        CREATE TRIGGER empresas_valor_manual BEFORE UPDATE OF valor_mensal ON empresas
            FOR EACH ROW EXECUTE FUNCTION empresas_valor_manual()
    """)
    _origens(ORIGENS + ",'notas'")


def downgrade() -> None:
    op.execute("SELECT set_config('app.sistema', 'on', true)")
    op.execute("UPDATE empresa_historico SET origem = 'sistema' WHERE origem = 'notas'")
    _origens(ORIGENS)
    op.execute("DROP TRIGGER IF EXISTS empresas_valor_manual ON empresas")
    op.execute("DROP FUNCTION IF EXISTS empresas_valor_manual()")
    op.execute("ALTER TABLE empresas DROP COLUMN valor_mensal_auto")
    op.execute("DROP TABLE IF EXISTS notas_fiscais CASCADE")
