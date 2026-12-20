# Decisões do Toqqi: ele decide, o gestor dá o aceite (0036)

Pedido do Marcelo em 20/12/2026: "Quero que ele seja o decisor da empresa, claro, com o aceite do gestor." O plano está
em `claude/toqqi-agente.md` (projeto). Esta é a primeira entrega: a base das decisões e o primeiro tipo, o retorno ao
cliente insatisfeito.

## 1. O que é uma decisão

Uma linha em `decisoes`: a decisão numa frase (`titulo`), o porquê (`porque`, com a foto dos dados em `dados`), o valor
em jogo (`valor_em_jogo`, o valor mensal da empresa), o canal e a mensagem (`canal`, `texto`, `assunto`), a alternativa
que o Toqqi pesou, até quando vale (`expira_em`) e, depois, quem decidiu, como e o resultado.

- Camadas: `cliente` (todo dia), `semana`, `gestao` (as duas últimas ficam para as próximas entregas).
- Tipos: `retorno_detrator` (por enquanto o único).
- Situações: `pendente` → `aceita` (o e-mail ainda vai sair) → `executada`; ou `recusada`, `expirada`, `falhou` (com
  `erro`). Na lista, uma pendente que passou do prazo já aparece como `expirada` (a tarefa grava depois).
- `aceite`: `caso_a_caso` (alguém aceitou na tela) ou `permanente` (a tarefa aceitou pelo aceite permanente).

## 2. Quem vê e quem aceita

- Permissão nova `decisoes.aceitar` ("Aceitar as decisões do Toqqi"): o administrador tem; o gestor ganha por padrão
  (contas novas e, pela migração, as que já existiam); a consulta não.
- Com ela: todas as decisões da conta.
- Sem ela: só as dos tipos que o gestor delegou ao responsável (`delegar`), quando o e-mail do usuário é o e-mail do
  responsável da empresa e o perfil pode tratar planos de ação (`acoes.tratar`). Fora disso, a decisão nem aparece
  (404).

## 3. Retorno ao cliente insatisfeito (`retorno_detrator`)

A tarefa `decisoes` olha as ações automáticas de nota baixa (NPS detrator, CSAT insatisfeito) "a fazer", criadas nos
últimos 3 dias, com resposta e contato, sem decisão (uma por ação, garantida por índice único).

- Quem fala: o responsável da empresa.
- Canal: WhatsApp pronto no celular do responsável quando o contato tem celular; senão e-mail (com e-mail e provedor
  configurado); senão ligação. Quem saiu da lista de pesquisas não recebe mensagem: só ligação, e só com telefone.
  Sem canal, sem decisão.
- Porquê: "Nota 2 (NPS) em 21/12: "comentário". Tema: Prazo e entrega. É a segunda nota baixa da empresa em 90 dias. As
  compras caíram 40% nos últimos 90 dias." (as frases de compras vêm das notas fiscais do ERP).
- Vale 2 dias.
- Não gera: conta pausada ou não liberada, tipo desligado, empresa perdida ou inativa, contato inativo, contato com
  mensagem do Toqqi nos últimos 14 dias, e além do máximo de decisões novas por dia (padrão 20).

## 4. A mensagem

Primeiro um modelo pronto. Com a IA da conta (IA disponível, "Sugerir passos nas ações" ligado e conta liberada), o
Toqqi reescreve a mensagem a partir do comentário, como os passos das ações: reserva com marca, consumo do teto de
segurança do mês (não da cota do plano), chamada fora da transação, gravação só se a decisão continua pendente;
3 tentativas; sem saldo, fica o modelo (`escrevendo` some). Para a IA vão o canal, a resposta (tipo, nota, grupo,
comentário, opções marcadas e temas), as últimas 5 respostas da empresa, os sinais e as Regras da casa. Nunca nomes,
e-mail ou telefone: a IA escreve com `{nome}`, `{empresa}` e `{representante}`, que o Toqqi troca depois.

## 5. Aceitar, ajustar e recusar

- `POST /decisoes/{id}/aceitar` com corpo vazio aceita como veio. Ajustes: `texto` (até 1500), `assunto` (e-mail, até
  150), `canal` (um dos que servem para o contato; trocar de canal sem mandar texto usa o modelo do canal novo) e
  `regra` (guarda como Regra da casa, origem `ajuste`). Devolve a decisão; o que sai, sai depois da resposta.
- Execução:
  - E-mail: pela fila de envios (tipo `decisao`, com o visual e o descadastro dos e-mails da conta), só na janela de
    envios; fora dela, fica `aceita` com `executar_em` e a tarefa manda quando a janela abre. Enviado → `executada`.
  - WhatsApp: o responsável recebe por e-mail (e no Teams, se tiver) a mensagem pronta com o botão do wa.me; a decisão
    traz `link_whatsapp` para quem aceitou. Quem aceitou sendo o próprio responsável não recebe o e-mail.
  - Ligação: o responsável recebe o roteiro e o telefone.
  - A ação do detrator passa de "a fazer" para "em andamento".
  - Limites conferidos de novo: quem saiu da lista não recebe mensagem; no máximo 1 mensagem do Toqqi por contato a
    cada 14 dias; e-mail só com provedor configurado. Se não der, `falhou` com o motivo.
- `POST /decisoes/{id}/recusar` {`motivo`: ja_resolvido | eu_mesmo | nao_prioridade | texto | cliente_sensivel |
  outro, `detalhe` (até 300), `regra`}.
- Já decidida → 409 `ja_decidida`; passou do prazo → 409 `expirada`.
- Auditoria (grupo novo "Decisões do Toqqi"): `decisao_aceita`, `decisao_recusada`, `regra_casa_criada`,
  `regra_casa_removida`; `config_decisoes` fica em Configurações.

## 6. Resultado

A decisão executada fica 60 dias em observação: fecha quando a empresa volta a comprar (nota fiscal depois da execução)
ou quando os 60 dias acabam. `resultado` = {voltou, voltou_em, nota_depois (a primeira nota do contato ou da empresa
depois, até 90 dias), acao_concluida, perdida, sem_compras (a conta não tem notas de ERP)}. Recuperada = voltou e não
está perdida; o valor recuperado é o valor em jogo.

## 7. Configuração, Regras da casa e Boletim (`decisoes.aceitar`)

- `GET|PUT /decisoes/configuracao`: `pausado` (nada novo, nada sozinho, nada agendado; aceitar à mão continua),
  `valor_caso_a_caso` (contas acima pedem sempre o aceite caso a caso; null = sem limite), `max_por_dia` (1 a 200),
  `tipos: {tipo: {nivel: desligado | caso_a_caso | permanente, delegar}}`. A resposta traz, por tipo,
  `aceitas_sem_ajuste` e `sugerir_permanente` (20 ou mais no caso a caso), e `permanente_por` {id, nome, em} quando o
  aceite permanente está ligado.
- Aceite permanente: a tarefa aceita as pendentes do tipo com a mensagem pronta, exceto contas acima de
  `valor_caso_a_caso` e textos que falam em desconto, prazo, reembolso, troca, devolução, brinde, crédito, frete,
  grátis, multa, indenização ou compensação.
- `POST /decisoes/regras` {texto (3 a 300), tipo}, `DELETE /decisoes/regras/{id}`; no máximo 30 por conta. Vão para a IA
  (as 15 mais novas).
- `GET /decisoes/boletim?de&ate` (padrão: os últimos 90 dias): total, pendentes, aceitas (e pelo aceite permanente),
  ajustadas, recusadas e os motivos, expiradas, executadas, falharam, a mediana de horas até decidir e os resultados
  (fechados, em aberto, voltaram, recuperados, valor recuperado, sem compras), no geral e por tipo.

## 8. Listas e e-mail

- `GET /decisoes?aba=pendentes|tomadas` (paginado) com `resumo` {pendentes, valor_em_jogo, pausado, pode_configurar}.
  Pendentes: de maior valor em jogo primeiro. Cada item traz `canais` (os que servem para o contato), `escrevendo`,
  `pede_caso_a_caso` e `pode_aceitar`.
- `GET /decisoes/resumo`: o mesmo resumo e as 3 de maior valor (cartão do Início e número do menu).
- E-mail "Para você decidir" (tarefa): para quem tem `decisoes.aceitar` (e o administrador), ativo, e-mail confirmado e
  `recebe_decisoes` ligado (Minha conta), quando há decisões novas, no máximo a cada 3 horas, das 8h às 20h. Tipo
  `decisao` no registro de e-mails enviados.

## 9. Tarefa `decisoes`

Depois da `ia`: {expiradas, criadas, textos: {prontas, falharam, limite}, permanentes, agendadas, resultados, emails}.
Cada passo roda no seu try/except (o que falha vai para Plataforma › Erros como `decisoes.<passo>`).
