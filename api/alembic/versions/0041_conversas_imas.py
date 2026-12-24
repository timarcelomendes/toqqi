"""A conversa difícil, o toque que o cliente dá e o tipo de decisão `noticia` (24/12/2026; docs/api-conversas.md e
docs/api-imas.md).

- `conversas`: uma notícia que a empresa precisa contar aos clientes (o preço sobe, a entrega atrasa, quem atende
  mudou, outra), com a frase dela, os números (`dados`) e os textos que vão. `conversas_clientes`: cada cliente da
  conversa, em um de três grupos (pode ser avisado, melhor ligar, ainda não), com o motivo, por onde falar e, depois de
  contado, a decisão `noticia` que guarda a mensagem. Cliente apagado sai da conversa junto.
- `decisoes.tipo` aceita `noticia` e `decisoes.conversa_id` diz de qual conversa ela é.
- `empresas.codigo_toque`: o código do ímã de cada cliente (/t/{codigo}), criado quando alguém pede.
- `respostas.canal` aceita `ima` e `formularios.do_toque` marca o formulário em que esses toques são gravados (um por
  conta).

Revision ID: 0041_conversas_imas
Revises: 0040_toque
"""
import os
import re

from alembic import op

revision = "0041_conversas_imas"
down_revision = "0040_toque"
branch_labels = None
depends_on = None

NOVAS = ["conversas", "conversas_clientes"]
CONTA = "conta_id bigint NOT NULL DEFAULT app_conta() REFERENCES contas(id) ON DELETE CASCADE"
TIPOS = "'retorno_detrator', 'retorno_concluido', 'queda_compras', 'toque'"
CANAIS = "'email','whatsapp','link','qr','widget','api','importacao','manual','telefone','reuniao'"


def _papel_app() -> str:
    papel = os.environ.get("APP_DB_ROLE", "toqqi_app")
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", papel):
        raise ValueError("APP_DB_ROLE inválido")
    return papel


def _checar(tabela: str, coluna: str, valores: str) -> None:
    op.execute(f"ALTER TABLE {tabela} DROP CONSTRAINT {tabela}_{coluna}_check")
    op.execute(f"ALTER TABLE {tabela} ADD CONSTRAINT {tabela}_{coluna}_check CHECK ({coluna} IN ({valores}))")


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE conversas (
            id bigserial PRIMARY KEY,
            {CONTA},
            tipo text NOT NULL CHECK (tipo IN ('preco', 'atraso', 'vendedor', 'outra')),
            frase text NOT NULL CHECK (length(frase) BETWEEN 1 AND 300),
            dados jsonb NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(dados) = 'object'),
            texto text NOT NULL CHECK (length(texto) BETWEEN 1 AND 1200),
            roteiro text NOT NULL CHECK (length(roteiro) BETWEEN 1 AND 1200),
            assunto text NOT NULL CHECK (length(assunto) BETWEEN 1 AND 150),
            criada_por bigint,
            criada_por_nome text CHECK (length(criada_por_nome) <= 200),
            criada_em timestamptz NOT NULL DEFAULT now(),
            encerrada_em timestamptz,
            UNIQUE (id, conta_id)
        )
    """)
    op.execute("CREATE INDEX conversas_conta_idx ON conversas (conta_id, criada_em DESC)")
    op.execute(f"""
        CREATE TABLE conversas_clientes (
            id bigserial PRIMARY KEY,
            {CONTA},
            conversa_id bigint NOT NULL,
            empresa_id bigint NOT NULL,
            contato_id bigint,
            responsavel_id bigint,
            decisao_id bigint,
            grupo text NOT NULL CHECK (grupo IN ('avisar', 'ligar', 'esperar')),
            motivo text CHECK (motivo IN ('reclamou', 'parou', 'caiu', 'falta_contar', 'aberto', 'pesa', 'pedido')),
            canal text CHECK (canal IN ('whatsapp', 'email', 'ligacao')),
            valor_mes numeric(14,2),
            fora boolean NOT NULL DEFAULT false,
            UNIQUE (conta_id, conversa_id, empresa_id),
            FOREIGN KEY (conversa_id, conta_id) REFERENCES conversas(id, conta_id) ON DELETE CASCADE,
            FOREIGN KEY (empresa_id, conta_id) REFERENCES empresas(id, conta_id) ON DELETE CASCADE,
            FOREIGN KEY (contato_id, conta_id) REFERENCES contatos(id, conta_id) ON DELETE SET NULL (contato_id),
            FOREIGN KEY (responsavel_id, conta_id) REFERENCES responsaveis(id, conta_id)
                ON DELETE SET NULL (responsavel_id),
            FOREIGN KEY (decisao_id, conta_id) REFERENCES decisoes(id, conta_id) ON DELETE SET NULL (decisao_id)
        )
    """)
    for coluna in ("empresa_id", "contato_id", "responsavel_id", "decisao_id"):  # as exclusões procuram por aqui
        op.execute(f"CREATE INDEX conversas_clientes_{coluna[:-3]}_idx ON conversas_clientes ({coluna})")
    for t in NOVAS:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY isolamento_conta ON {t}
                USING (conta_id = app_conta() OR app_sistema())
                WITH CHECK (conta_id = app_conta() OR app_sistema())
        """)

    _checar("decisoes", "tipo", f"{TIPOS}, 'noticia'")
    op.execute("ALTER TABLE decisoes ADD COLUMN conversa_id bigint")
    op.execute("ALTER TABLE decisoes ADD CONSTRAINT decisoes_conversa_fk FOREIGN KEY (conversa_id, conta_id) "
               "REFERENCES conversas (id, conta_id) ON DELETE SET NULL (conversa_id)")
    op.execute("CREATE INDEX decisoes_conversa_idx ON decisoes (conversa_id) WHERE conversa_id IS NOT NULL")

    op.execute("ALTER TABLE empresas ADD COLUMN codigo_toque text CHECK (codigo_toque ~ '^[a-z0-9]{12}$')")
    op.execute("CREATE UNIQUE INDEX empresas_codigo_toque_key ON empresas (codigo_toque) "
               "WHERE codigo_toque IS NOT NULL")
    _checar("respostas", "canal", f"{CANAIS},'ima'")
    op.execute("ALTER TABLE formularios ADD COLUMN do_toque boolean NOT NULL DEFAULT false")
    op.execute("CREATE UNIQUE INDEX formularios_do_toque_key ON formularios (conta_id) WHERE do_toque")

    papel = _papel_app()
    op.execute(f"""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{papel}') THEN
                GRANT SELECT, INSERT, UPDATE, DELETE ON {", ".join(NOVAS)} TO {papel};
                GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {papel};
            ELSE
                RAISE WARNING 'Papel % não existe: permissões não concedidas', '{papel}';
            END IF;
        END $$
    """)


def downgrade() -> None:
    op.execute("SELECT set_config('app.sistema', 'on', true)")
    op.execute("DELETE FROM respostas WHERE canal = 'ima'")
    op.execute("DELETE FROM formularios WHERE do_toque")
    op.execute("ALTER TABLE formularios DROP COLUMN do_toque")
    _checar("respostas", "canal", CANAIS)
    op.execute("ALTER TABLE empresas DROP COLUMN codigo_toque")
    op.execute("DELETE FROM decisoes WHERE tipo = 'noticia'")
    op.execute("ALTER TABLE decisoes DROP COLUMN conversa_id")
    _checar("decisoes", "tipo", TIPOS)
    for t in reversed(NOVAS):
        op.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
