# As linhas dos clientes e o toque por conta própria (0040)

A API do visual novo (docs/ritmo-visual.md). Aprovado pelo Marcelo em 22/12/2026, primeiro só na conta de demonstração. As
rotas valem para todas as contas; o que muda é quem vê as telas.

Permissão: `contatos.ver`. Dar o toque pede também `decisoes.aceitar`.

## 1. A linha de cada cliente: `GET /ritmo`

`{hoje, dias: 120, motivo, notas_ate, total, situacoes: {situação: quantos}, clientes: […]}`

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
  do maior valor por mês para o menor. `total` e `situacoes` contam todos os ativos, não só os 40.
- `motivo`: null, `sem_notas` (sem ERP ligado: a linha é feita de respostas) ou o que impede a leitura das compras.

`GET /ritmo/procurar?busca=`: até 8 clientes, pelo nome deles ou de um contato (`contato` diz qual foi achado). Sem busca, os
maiores.

## 2. Um cliente: `GET /ritmo/clientes/{id}`

Seis meses (`dias: 180`): `cliente` (a mesma forma da §1), `empresa`, `historia`, `decisao` (a que espera o aceite), `marcado` (a
que já tem hora), `prontos`, `pesquisa_em` (a próxima pesquisa), `contatos` e `equipe`.

- **`historia`**: `resposta`, `toque` (com a `resolucao` do plano e se `voltou`), `resolvido`, `perdida` e `reativada`, até 40.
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

## 5. O que mudou em `/decisoes`

`GET /decisoes/resumo?quantas=` (padrão 3, até 20) e o campo `celular` (só enquanto espera e se o WhatsApp serve): o número da
conversa, para abrir o WhatsApp no próprio clique. Depois da resposta da API, o navegador bloqueia a janela.
