# O que as telas simples leem, e o toque por conta própria (0040)

A API do visual novo (docs/cara-a-cara.md), em todas as contas desde 23/12/2026.

Permissão: `contatos.ver`, menos onde está dito. Dar o toque pede também `decisoes.aceitar`.

## 1. A linha de cada cliente: `GET /ritmo`

`{hoje, dias: 120, motivo, notas_ate, total, situacoes: {situação: quantos}, tristes: {total, nome}, clientes: […], pesquisa,
conversa}`

Cada cliente: `{id, nome, segmento, responsavel, situacao, passo, por_compra, proxima, por_mes, compras: [[dias atrás, valor]],
respostas: [[dias atrás, nota, tipo]], toques: [dias atrás], marcado}`. Tudo em **dias atrás**, da mais recente para a mais
antiga: a tela não faz conta de data.

- **`passo`**: a mediana dos dias entre as compras. **`por_compra`**: a mediana do valor, fora os últimos 30 dias.
  **`proxima`**: em quantos dias deve comprar de novo. **`marcado`**: em quantos dias sai um toque já aceito.
- **`situacao`**, pela mesma régua das decisões de compras (`decisoes/compras.py`):
  - `no_ritmo`, `parou`, `caiu`;
  - `voltou`: compra de novo depois de um toque, há menos de 45 dias. Ainda não somou o de sempre, e não é `caiu`;
  - `novo`: não dá para saber o costume. `sumiu`: parou há mais de 120 dias. `sem_compras`;
  - `indefinido`: as notas da conta estão paradas. Ninguém é acusado de ter parado.
- **Quem vem** (até 40): quem pede um toque hoje; depois até 15 que saíram do ritmo; depois quem mais compra. Em cada parte,
  do maior valor por mês para o menor. `total` e `situacoes` contam todos os ativos, não só os 40. Numa conta sem notas fiscais, quem
  ainda não disse nada completa a lista.
- **`pesquisa`**: `{estado, mandada, respondida}`, para a tela dizer o que falta: o estado do envio automático (`ligado`, `manual`,
  `parado`, `desligado`, como em docs/api-envios-panorama.md), se alguma pesquisa já saiu e se alguém já respondeu. `null` para quem não tem
  `envios.ver`.
- **`tristes`**: quem não pede um toque hoje, mas deu nota baixa (NPS até 6, satisfação até 2) há menos de 45 dias; `nome` é o que
  mais compra.
- **`conversa`**: `{id, tipo, faltam, nome}` da notícia que ainda falta contar a alguém (docs/api-conversas.md), ou null. Só para quem tem
  `decisoes.aceitar`; `nome` só quando falta um.
- `motivo`: null, `sem_notas` (sem ERP ligado: a linha é feita de respostas) ou o que impede a leitura das compras.

### Todos eles: `GET /ritmo/clientes?busca=&pagina=`

`{hoje, total, mais, clientes: […]}`, 60 por página: primeiro quem pede um toque (do maior valor em jogo ao menor), depois quem
mais compra. Cada um: `{id, nome, situacao, passo, proxima, por_mes, marcado, nota: [dias atrás, nota, tipo], pede: {tipo, sinal, dias}, atual, contato}`.

- `pede` só vem para quem pode ver a decisão.
- A busca acha pelo nome do cliente ou de um contato (`contato` diz qual), com ou sem acento, e traz no fim quem não é mais
  cliente (`atual: false`).

## 2. Um cliente: `GET /ritmo/clientes/{id}`

Seis meses (`dias: 180`): `cliente` (a mesma forma da §1), `empresa`, `historia`, `decisao` (a que espera o aceite), `marcado` (a
que já tem hora), `prontos`, `pesquisa_em` (a próxima pesquisa), `contatos` e `equipe`.

- **`historia`**: `resposta`, `toque` (com a `resolucao` do plano e se `voltou`), `noticia`, `resolvido`, `perdida` e `reativada`, até 40.
  A `resposta` traz o `canal` (`ima`: ele chamou pelo ímã, docs/api-imas.md) e a `noticia`, a `frase` e a `conversa` de onde veio.
- **`prontos`**: um toque por contato que pode ser procurado, na forma de uma decisão com `id: null`. Só vem quando nada espera
  nem está marcado, o cliente está ativo e quem pede aceita decisões. `recente: true`: o contato recebeu uma mensagem há menos
  de 14 dias, então só por telefone.

## 3. Os segundos para desfazer

`POST /decisoes/{id}/aceitar` (e o toque da §4) aceita `folga`, de 0 a 30 segundos. Com ela, o que sairia agora fica `aceita` com
`executar_em` = agora + folga; `POST /decisoes/{id}/desfazer` volta atrás até lá.

- O que impede o envio (saiu da lista, mensagem há menos de 14 dias, sem celular) aparece **na resposta**, como `falhou`, e não
  depois da folga.
- Passados os segundos, o próprio processo executa (`execucao.executar_depois`). Se ele cair no meio, a tarefa `decisoes`
  executa na rodada seguinte.
- Durante a folga, `link_whatsapp` já vem: quem fala é quem deu o toque, e a conversa abre na hora.
- `desfazer` também reabre uma recusa de menos de 10 minutos.
- Sem `folga`, nada muda: as telas de sempre não a mandam.

## 4. O toque por conta própria: `POST /ritmo/clientes/{id}/toque`

Em qualquer cliente ativo, sem esperar decisão do Toqqi: `{contato_id, …}` com os mesmos ajustes de aceitar (texto, canal,
responsavel_id, quando, folga). Cria a decisão já aceita e devolve 201 com ela.

- Cliente **fora do ritmo**: vira `queda_compras`, com valor em jogo, e o resultado é medido como nas outras.
- Cliente **no ritmo**: tipo `toque`. Não é decisão do Toqqi: não se configura, não se mede e não entra no Boletim, no
  Resultado nem na prestação de contas. Também não gasta o máximo de decisões por dia. Desfeito, some (`situacao: "desfeita"`).
- Mesmos limites: uma mensagem a cada 14 dias por contato, e quem saiu da lista só por telefone.
- 409 `ja_espera` (há um toque esperando ou marcado), 409 `inativo`, 422 `sem_canal`.
- Auditoria: `toque_pedido`, e depois `decisao_aceita`.

## 5. O que eles disseram: `GET /ritmo/vozes?humor=&tema=&pagina=`

Permissão: `respostas.ver`. Os últimos seis meses: `{hoje, dias: 180, total, humores: {feliz, neutro, triste}, nps, temas, mais, vozes}`.

- `humor`: `feliz` (promotor, satisfeito), `neutro` ou `triste` (detrator, insatisfeito). `nps` é null sem respostas de NPS.
- `temas`: os três assuntos mais citados por quem está triste (`chave`, `rotulo`, `vezes`).
- `vozes`: 12 por página, só quem escreveu, da mais nova à mais antiga. As contagens e os temas não mudam com o filtro. Cada uma traz o
  `canal`: a tela diz "pelo ímã" quando foi o cliente quem chamou.

## 6. A pesquisa: `GET /ritmo/pesquisa`

Permissão: `envios.ver`. A pergunta principal do formulário dos envios, com o nome da empresa no lugar (`pergunta.tipo_nota` null: a
primeira pergunta não é uma nota), o `estado` do envio automático (docs/api-envios-panorama.md), o que `falta` para sair, a `regra`
(`intervalo_dias`, `canal`, `lembretes`), o que `sai` no próximo dia (`em`: daqui a quantos dias) e a taxa de resposta dos últimos 90
dias, a mesma do painel. `pode_mudar`: quem altera as configurações; a mudança vai para `PUT /envios/configuracao`, um campo por
vez.

## 7. O que mudou em `/decisoes`

`GET /decisoes/resumo?quantas=` (padrão 3, até 20) e o campo `celular` (só enquanto espera e se o WhatsApp serve): o número da
conversa, para abrir o WhatsApp no próprio clique. Depois da resposta da API, o navegador bloqueia a janela.

## 8. Se alguém sair: `GET /ritmo/pontes` (0041)

Permissão: `contatos.ver` e `decisoes.aceitar`. Quanto das compras de cada mês só conhece uma pessoa da equipe, antes de ela sair.

`{hoje, conta, equipe: [{id, nome, tem_email}], pessoas: […], sem_ninguem: {clientes, por_mes}, tem_compras}`. Cada pessoa: `{id, nome,
total: {clientes, por_mes}, so: {clientes, por_mes}, clientes: […], com_ponte: […]}`, até 40 clientes em cada lista, os que mais
compram primeiro.

- **A ponte** de um cliente é quem cuida dele. Se outra pessoa da equipe também deu um toque nele no último ano, ele tem duas (`ponte`) e
  sai da conta. Uma notícia não vale como ponte.
- Cada cliente traz o `contato`, os `canais` que servem (só telefone, se ele recebeu mensagem há menos de 14 dias) e se `espera` um toque.
- **Apresentar outra pessoa** é um toque por conta própria (§4) com `responsavel_id` de quem se apresenta.
- É uma leitura da carteira, nunca uma nota para a pessoa: não há comparação entre elas.
- A pessoa já saiu? A tela (`/se-alguem-sair`) leva a `/contar?tipo=vendedor&sai={id}` (docs/api-conversas.md).
