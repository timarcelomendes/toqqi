"""O Toqqi decide, o gestor dá o aceite (20/12/2026, claude/toqqi-agente.md; contrato em docs/api-decisoes.md).

- `decisoes`: uma linha por decisão do Toqqi. Camada (cliente, semana, gestão), tipo (por enquanto só o retorno ao
  detrator), o alvo (ação, resposta, empresa, contato, responsável), a decisão numa frase, o porquê, a foto dos dados
  que a explicam (`dados`), o valor em jogo, o canal e a mensagem (texto e assunto; `texto_original` = o que o Toqqi
  escreveu, para a auditoria mostrar o ajuste), o texto pela IA (`ia_*`, como os passos das ações), até quando vale,
  a situação (pendente → aceita → executada, ou recusada, expirada, falhou), quem decidiu e como (caso a caso ou
  aceite permanente), o motivo da recusa, a execução (`executar_em` quando o aceite chegou fora da janela de envios)
  e o resultado medido depois (`resultado`, `conferir_em`). Uma decisão de cada tipo por ação.
  Contato ou resposta apagados levam a decisão junto (CASCADE: ela guarda o comentário e o nome); ação, empresa e
  responsável apagados só soltam o vínculo.
- `decisoes_config` (uma por conta): pausado, nível por tipo, delegação ao responsável por tipo, quem deu o aceite
  permanente de cada tipo (`permanente_por`: {tipo: {id, nome, em}}), o valor mensal acima
  do qual a conta sempre pede aceite caso a caso, o máximo de decisões novas por dia e quando saiu o último e-mail
  "Para você decidir".
- `regras_casa`: o que o Toqqi aprendeu com os ajustes e as recusas, ou o que o gestor escreveu.
- `envios.decisao_id` e o tipo `decisao` (o e-mail ao cliente sai pela fila de envios); `emails_enviados.tipo` aceita
  `decisao` (o e-mail ao cliente e o aviso ao gestor e ao responsável).
- `usuarios.recebe_decisoes` (padrão ligado): a preferência em Minha conta › E-mails do Toqqi.
- Permissão nova `decisoes.aceitar`, semeada no perfil gestor das contas que já existem (o administrador tem todas).

Padrão das tabelas da conta: conta_id DEFAULT app_conta() com CASCADE, RLS com FORCE e a política de sempre,
permissões do papel da aplicação só se ele existir.

Revision ID: 0036_decisoes
Revises: 0035_notas_detalhe
"""
import os
import re

from alembic import op

revision = "0036_decisoes"
down_revision = "0035_notas_detalhe"
branch_labels = None
depends_on = None

NOVAS = ["decisoes", "decisoes_config", "regras_casa"]
CONTA = "conta_id bigint NOT NULL DEFAULT app_conta() REFERENCES contas(id) ON DELETE CASCADE"
EMAILS = ("convite", "lembrete", "agradecimento", "teste", "confirmacao", "senha", "boas_vindas", "alerta_risco",
          "resumo_semanal", "pico", "indicacao", "aviso", "cobranca", "retorno", "feedback", "relatorio_mensal")
ENVIOS = ("convite", "lembrete", "agradecimento", "retorno")


def _papel_app() -> str:
    papel = os.environ.get("APP_DB_ROLE", "toqqi_app")
    if not re.fullmatch(r"[a-z_][a-z0-9_]*", papel):
        raise ValueError("APP_DB_ROLE inválido")
    return papel


def _lista(itens) -> str:
    return ", ".join(f"'{i}'" for i in itens)


def _emails(lista) -> None:
    op.execute("ALTER TABLE emails_enviados DROP CONSTRAINT emails_enviados_tipo_check")
    op.execute("ALTER TABLE emails_enviados ADD CONSTRAINT emails_enviados_tipo_check "
               f"CHECK (tipo IN ({_lista(lista)}))")


def _envios(lista) -> None:
    op.execute("ALTER TABLE envios DROP CONSTRAINT envios_tipo_check")
    op.execute(f"ALTER TABLE envios ADD CONSTRAINT envios_tipo_check CHECK (tipo IN ({_lista(lista)}))")


def upgrade() -> None:
    op.execute(f"""
        CREATE TABLE decisoes (
            id bigserial PRIMARY KEY,
            {CONTA},
            camada text NOT NULL CHECK (camada IN ('cliente', 'semana', 'gestao')),
            tipo text NOT NULL CHECK (tipo IN ('retorno_detrator')),
            acao_id bigint,
            resposta_id bigint,
            empresa_id bigint,
            contato_id bigint,
            responsavel_id bigint,
            titulo text NOT NULL CHECK (length(titulo) BETWEEN 1 AND 200),
            porque text NOT NULL CHECK (length(porque) BETWEEN 1 AND 1000),
            dados jsonb NOT NULL DEFAULT '{{}}'::jsonb CHECK (jsonb_typeof(dados) = 'object'),
            valor_em_jogo numeric(14,2) CHECK (valor_em_jogo >= 0),
            canal text NOT NULL CHECK (canal IN ('whatsapp', 'email', 'ligacao')),
            texto text CHECK (length(texto) <= 1500),
            assunto text CHECK (length(assunto) <= 150),
            texto_original text CHECK (length(texto_original) <= 1500),
            texto_origem text NOT NULL DEFAULT 'modelo' CHECK (texto_origem IN ('modelo', 'ia')),
            ia_situacao text CHECK (ia_situacao IN ('pendente', 'pronta', 'falhou', 'limite')),
            ia_tentativas smallint NOT NULL DEFAULT 0 CHECK (ia_tentativas >= 0),
            ia_reservada_em timestamptz,
            alternativa text CHECK (length(alternativa) <= 300),
            expira_em timestamptz NOT NULL,
            situacao text NOT NULL DEFAULT 'pendente'
                CHECK (situacao IN ('pendente', 'aceita', 'recusada', 'expirada', 'executada', 'falhou')),
            ajustada boolean NOT NULL DEFAULT false,
            aceite text CHECK (aceite IN ('caso_a_caso', 'permanente')),
            decidida_por bigint,
            decidida_por_nome text CHECK (length(decidida_por_nome) <= 200),
            decidida_em timestamptz,
            motivo_recusa text CHECK (motivo_recusa IN ('ja_resolvido', 'eu_mesmo', 'nao_prioridade', 'texto',
                                                        'cliente_sensivel', 'outro')),
            motivo_detalhe text CHECK (length(motivo_detalhe) <= 300),
            executar_em timestamptz,
            executada_em timestamptz,
            erro text CHECK (length(erro) <= 500),
            conferir_em timestamptz,
            resultado jsonb CHECK (resultado IS NULL OR jsonb_typeof(resultado) = 'object'),
            avisada_em timestamptz,
            criada_em timestamptz NOT NULL DEFAULT now(),
            atualizada_em timestamptz NOT NULL DEFAULT now(),
            UNIQUE (id, conta_id),
            CONSTRAINT decisoes_recusa_com_motivo CHECK ((situacao = 'recusada') = (motivo_recusa IS NOT NULL)),
            FOREIGN KEY (acao_id, conta_id) REFERENCES acoes(id, conta_id) ON DELETE SET NULL (acao_id),
            FOREIGN KEY (resposta_id, conta_id) REFERENCES respostas(id, conta_id) ON DELETE CASCADE,
            FOREIGN KEY (empresa_id, conta_id) REFERENCES empresas(id, conta_id) ON DELETE SET NULL (empresa_id),
            FOREIGN KEY (contato_id, conta_id) REFERENCES contatos(id, conta_id) ON DELETE CASCADE,
            FOREIGN KEY (responsavel_id, conta_id) REFERENCES responsaveis(id, conta_id)
                ON DELETE SET NULL (responsavel_id)
        )
    """)
    # uma decisão de cada tipo por ação (a tarefa pode rodar duas vezes ao mesmo tempo)
    op.execute("CREATE UNIQUE INDEX decisoes_tipo_acao_key ON decisoes (conta_id, tipo, acao_id) "
               "WHERE acao_id IS NOT NULL")
    op.execute("CREATE INDEX decisoes_situacao_idx ON decisoes (conta_id, situacao, criada_em DESC)")
    op.execute("CREATE INDEX decisoes_contato_idx ON decisoes (conta_id, contato_id, executada_em) "
               "WHERE contato_id IS NOT NULL")
    op.execute("CREATE INDEX decisoes_ia_pendente_idx ON decisoes (criada_em) WHERE ia_situacao = 'pendente'")
    op.execute("CREATE INDEX decisoes_pendentes_idx ON decisoes (expira_em) WHERE situacao = 'pendente'")
    op.execute("CREATE INDEX decisoes_executar_idx ON decisoes (executar_em) WHERE situacao = 'aceita'")
    op.execute("CREATE INDEX decisoes_conferir_idx ON decisoes (conferir_em) "
               "WHERE situacao = 'executada' AND resultado IS NULL")
    op.execute("CREATE INDEX decisoes_resposta_idx ON decisoes (resposta_id) WHERE resposta_id IS NOT NULL")
    op.execute("CREATE INDEX decisoes_acao_idx ON decisoes (acao_id) WHERE acao_id IS NOT NULL")
    op.execute("CREATE INDEX decisoes_empresa_idx ON decisoes (empresa_id) WHERE empresa_id IS NOT NULL")
    op.execute("CREATE INDEX decisoes_responsavel_idx ON decisoes (responsavel_id) WHERE responsavel_id IS NOT NULL")

    op.execute("""
        CREATE TABLE decisoes_config (
            conta_id bigint PRIMARY KEY DEFAULT app_conta() REFERENCES contas(id) ON DELETE CASCADE,
            pausado boolean NOT NULL DEFAULT false,
            niveis jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(niveis) = 'object'),
            delegar jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(delegar) = 'object'),
            permanente_por jsonb NOT NULL DEFAULT '{}'::jsonb CHECK (jsonb_typeof(permanente_por) = 'object'),
            valor_caso_a_caso numeric(14,2) CHECK (valor_caso_a_caso >= 0),
            max_por_dia smallint NOT NULL DEFAULT 20 CHECK (max_por_dia BETWEEN 1 AND 200),
            avisado_em timestamptz,
            atualizado_em timestamptz NOT NULL DEFAULT now()
        )
    """)

    op.execute(f"""
        CREATE TABLE regras_casa (
            id bigserial PRIMARY KEY,
            {CONTA},
            texto text NOT NULL CHECK (length(texto) BETWEEN 3 AND 300),
            origem text NOT NULL CHECK (origem IN ('recusa', 'ajuste', 'gestor')),
            tipo text CHECK (tipo IN ('retorno_detrator')),
            decisao_id bigint,
            criada_por bigint,
            criada_em timestamptz NOT NULL DEFAULT now(),
            FOREIGN KEY (decisao_id, conta_id) REFERENCES decisoes(id, conta_id) ON DELETE SET NULL (decisao_id)
        )
    """)
    op.execute("CREATE INDEX regras_casa_conta_idx ON regras_casa (conta_id, criada_em)")
    op.execute("CREATE INDEX regras_casa_decisao_idx ON regras_casa (decisao_id) WHERE decisao_id IS NOT NULL")

    for t in NOVAS:
        op.execute(f"ALTER TABLE {t} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE {t} FORCE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY isolamento_conta ON {t}
                USING (conta_id = app_conta() OR app_sistema())
                WITH CHECK (conta_id = app_conta() OR app_sistema())
        """)

    op.execute("ALTER TABLE envios ADD COLUMN decisao_id bigint")
    op.execute("ALTER TABLE envios ADD CONSTRAINT envios_decisao_fk FOREIGN KEY (decisao_id, conta_id) "
               "REFERENCES decisoes (id, conta_id) ON DELETE SET NULL (decisao_id)")
    op.execute("CREATE INDEX envios_decisao_idx ON envios (decisao_id) WHERE decisao_id IS NOT NULL")
    _envios(ENVIOS + ("decisao",))
    _emails(EMAILS + ("decisao",))
    op.execute("ALTER TABLE usuarios ADD COLUMN recebe_decisoes boolean NOT NULL DEFAULT true")

    # a permissão nova no perfil gestor das contas que já existem (RLS forçado em perfil_permissoes: modo sistema)
    op.execute("SELECT set_config('app.sistema', 'on', true)")
    op.execute("""
        INSERT INTO perfil_permissoes (conta_id, perfil, permissao)
        SELECT c.id, 'gestor', 'decisoes.aceitar' FROM contas c
        ON CONFLICT DO NOTHING
    """)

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
    op.execute("DELETE FROM perfil_permissoes WHERE permissao = 'decisoes.aceitar'")
    op.execute("ALTER TABLE usuarios DROP COLUMN recebe_decisoes")
    op.execute("DELETE FROM emails_enviados WHERE tipo = 'decisao'")
    _emails(EMAILS)
    op.execute("DELETE FROM envios WHERE tipo = 'decisao'")
    _envios(ENVIOS)
    op.execute("ALTER TABLE envios DROP COLUMN decisao_id")
    for t in reversed(NOVAS):
        op.execute(f"DROP TABLE IF EXISTS {t} CASCADE")
