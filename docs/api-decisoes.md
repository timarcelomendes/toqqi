# Decisões do Toqqi: ele decide, o gestor dá o aceite (0036)

Pedido do Marcelo em 20/12/2026: "Quero que ele seja o decisor da empresa, claro, com o aceite do gestor." O plano está
em `claude/toqqi-agente.md` (projeto). Esta é a primeira entrega: a base das decisões e o primeiro tipo, o retorno ao
cliente insatisfeito.

## 1. O que é uma decisão

Uma linha em `decisoes`: a decisão numa frase (`titulo`), o porquê (`porque`, com a foto dos dados em `dados`), o valor
em jogo (`valor_em_jogo`, o valor mensal da empresa), o canal e a mensagem (`canal`, `texto`, `assunto`), a alternativa
que o Toqqi pesou, até quando vale (`expira_em`) e, depois, quem decidiu, como e o resultado.

- Camadas: `cliente` (todo dia), `semana`, `gestao` (as duas últimas ficam para as próximas entregas).
- Tipos: `retorno_detrator`; desde a 0037, `retorno_concluido` (§10); desde a 0038, `queda_compras`. `toque` (0040) e `noticia` (0041) usam a mesma
  tabela, mas não são decisões do Toqqi (`regras.PROPRIOS`).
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

**O retorno ao insatisfeito não espera a tarefa** (24/12/2026): a nota baixa vira decisão logo depois do commit da resposta
(`na_hora.py`: gerar, escrever pela IA, aceite permanente e o e-mail, só da conta dela). `TOQUE_NA_HORA=false` volta ao de antes. O que
falhar ali, a tarefa faz na rodada seguinte, em até 10 minutos (o robô, README).

Depois da `ia`: {expiradas, criadas, textos: {prontas, falharam, limite}, permanentes, agendadas, resultados, emails}.
Cada passo roda no seu try/except (o que falha vai para Plataforma › Erros como `decisoes.<passo>`).

## 10. Contar ao cliente o que foi feito (`retorno_concluido`, 0037)

O "você falou, nós fizemos" escrito pelo Toqqi. A tarefa olha os planos de ação concluídos nos últimos 3 dias que
nasceram de uma resposta, com contato, com resolução e sem o retorno enviado (`acoes.retorno_em` vazio); cada um ganha
uma decisão (uma por plano).

- Canal: e-mail pela plataforma (contato com e-mail e provedor configurado); senão WhatsApp pronto do responsável
  (celular). Sem os dois, ou com o contato fora da lista, não há decisão. Não há ligação neste tipo.
- Mensagem: o modelo parte do comentário do cliente e da resolução do plano; com a IA da conta, ela reescreve a partir
  de `o_que_foi_feito` (a resolução, até 600 caracteres), sem nomes, com as mesmas marcas e regras da §4.
- O intervalo de 14 dias entre mensagens do Toqqi (§5) não conta as mensagens do mesmo plano (o primeiro contato com o
  detrator).
- Ao executar, o plano fica com `retorno_texto` e `retorno_em` (como o "Avisar o cliente" da tela do plano): no
  e-mail, quando o envio entra na fila (volta atrás se o envio falhar); no WhatsApp, na hora. Se o plano já tem o
  retorno, a execução falha com "O cliente já foi avisado sobre este plano de ação."
- Quem avisa o cliente pela tela do plano (`POST /acoes/{id}/retorno`) encerra a decisão pendente desse plano
  (`recusada`, motivo `eu_mesmo`, "Avisado pela tela do plano.").
- Vale por 5 dias. O resultado é medido como na §6; no Boletim, o valor recuperado conta uma vez por empresa.

## 11. Aceitar pelo e-mail, sem entrar (0037)

O e-mail "Para você decidir" mostra uma decisão, a de maior valor ("Mais N no Toqqi" leva às outras), com um link só daquela pessoa: `{FRONTEND_URL}/decidir/{token}`. O token
leva conta, decisão e usuário, assinados com HMAC(JWT_SECRET) ("decisao-aceite|…"); não expira sozinho, mas a cada uso
o Toqqi confere de novo: a pessoa ativa, a conta liberada, a permissão (`decisoes.aceitar` ou a delegação) e a decisão
pendente e no prazo.

- `GET /publico/decisoes/{token}` → {conta, usuario (primeiro nome), decisao (o mesmo item da §8)}. Só mostra.
- `POST /publico/decisoes/{token}/aceitar` → o mesmo, depois de aceitar como o Toqqi decidiu (corpo vazio). A
  auditoria grava `origem: "email"`. Ajustar e recusar ficam na tela, com login.
- Link inválido, pessoa inativa, sem permissão ou conta parada: 404 `link_invalido` ("Este link não vale mais…"), sem
  dizer qual. Decisão já decidida ou expirada: os 409 da §5.
- Limite por IP: o das páginas públicas (30/minuto). Abrir o link não aceita nada: o leitor de links do provedor de
  e-mail não decide por ninguém.

## 12. Prestação de contas no resumo semanal e no relatório mensal (0037)

Seção "O que o Toqqi decidiu e o que deu" (`servico.prestacao` e `frases_prestacao`, o mesmo texto nos dois):

- as decisões criadas no período: quantas, aceitas (com ajustes, pelo aceite permanente), recusadas, expiradas e
  esperando;
- o resultado das executadas nos 90 dias até o fim do período: quantas fecharam, quantos clientes voltaram a comprar
  e o valor mensal recuperado (uma vez por empresa), quantos deram nota melhor depois e quantas ainda estão em medição;
- as últimas 5 decididas (aceitas, executadas ou que falharam) no período: cliente, canal, data e resultado. No
  e-mail, cada uma leva à decisão no Toqqi; no PDF, uma tabela.

A seção só aparece quando há o que contar.

## 10. Decisões pelas compras (0038)

`queda_compras` ("Cliente que parou de comprar"), sem plano de ação nem resposta: uma vez por dia (`decisoes_config.compras_em`)
a tarefa lê as notas fiscais do ERP (`modulos/decisoes/compras.py`).

- Compara os últimos 30 dias com a média mensal dos 180 anteriores. Precisa de compras em 3 meses ou mais desse período.
- **parou:** 30 dias ou mais sem nota e o dobro do intervalo de costume (até 120 dias). Em jogo: o normal por mês.
- **caiu:** menos de 60% do normal, para quem compra pelo menos a cada 20 dias. Em jogo: o que falta para o normal.
- **Não conclui nada** com as notas da conta paradas há mais de 7 dias (integração caída) ou quando mais da metade dos
  clientes (com 6 ou mais) aparece em queda ao mesmo tempo.
- Até 5 por dia, as de maior valor primeiro. A mesma empresa não volta em 45 dias. Vale 5 dias. Mensagem pronta, sem IA.
- Resultado: quem **parou** voltou na primeira nota; quem **caiu**, só com 30 dias seguidos somando 80% do normal.

Campos novos nas decisões: `manchete`, `grafico` (só pendentes: `meses`, `normal`, `normal_ate_hoje`, `ate`, `ultima_em`),
`mensagens` (`{canal: {original, assunto, curta?, formal?}}`) e `pode_desfazer`. O resumo traz `responsaveis`.

`POST /decisoes/{id}/aceitar` aceita também `responsavel_id` (só quem aceita todas as decisões) e `quando`
(`agora` | `amanha` | `segunda`, às 9h: fica `aceita` com `executar_em`). `POST /decisoes/{id}/desfazer` volta para
pendente enquanto não saiu; depois, 409 `ja_saiu`.

## 11. O ciclo e o resultado

- `GET /decisoes/ciclo` (logado): `ouvir` (taxa de resposta), `entender` (os motivos das reclamações), `nps` (6 meses),
  todos dos últimos 90 dias e com `painel.ver`; `agir` (pendentes, valor); `resultado` (com `decisoes.aceitar`).
- `GET /decisoes/resultado` (`decisoes.aceitar`): valor por mês dos clientes que compraram de novo depois da conversa nos
  últimos 12 meses (uma vez por empresa), mês a mês, quem voltou, e com × sem conversa na mesma régua (decisões de mais
  de 60 dias; só com 5 ou mais de cada lado). `plano_mensal` só com `assinatura.gerenciar`.
- `GET /decisoes/achados` (`decisoes.aceitar`): o dinheiro em jogo que as notas já mostram, antes de qualquer resposta.

## 12. O toque com volta e o toque por conta própria (0040)

Em docs/api-ritmo.md: `folga` ao aceitar (segundos para desfazer o que sai agora), desfazer uma recusa de menos de 10 minutos,
`GET /decisoes/resumo?quantas=`, o campo `celular` e o tipo `toque`, que o gestor dá por conta própria e não conta como decisão do
Toqqi (Boletim, Resultado, prestação de contas).

## 13. O recado do ímã e a notícia (0041)

- O cliente que chama pelo ímã (docs/api-imas.md) vira `retorno_detrator` com `dados.ima` e `dados.quem`: também com a carinha do meio,
  fora do máximo por dia e sem os 14 dias entre uma mensagem e outra.
- `noticia` é a mensagem de uma conversa (docs/api-conversas.md), com `conversa_id`. Não aparece em `/decisoes`, no Boletim nem no Resultado, não
  vale como toque e não para com a pausa.
