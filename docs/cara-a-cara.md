# O visual novo: Toqqi cara a cara

Pedido do Marcelo em 23/12/2026, depois de ver o "no ritmo": "parece estranho, precisa ficar muito melhor, amigável e um design
perfeito e minimalista". Aprovado no mesmo dia. Os desenhos estão em `claude/toqqi-cara-a-cara-design.md` (projeto). A API é a de
docs/api-ritmo.md.

## 1. Quem vê

`sessao.novoVisual` (hoje: a conta de demonstração). `LayoutLogado.vue` escolhe a moldura: `CaraLayout` ou a de sempre
(`AppLayout`). Para ligar para mais gente, muda só essa linha. Quem não tem o visual novo não baixa nem vê nada dele, e os
endereços novos levam à tela de sempre que faz o mesmo.

## 2. A ideia

**Um cliente é uma carinha.** Um por vez, no meio, com o motivo, a mensagem pronta e um botão. Nada pede legenda.

- **Triste** reclamou. **Dormindo** parou de comprar. **Séria** está pedindo menos ou deu nota do meio. **Sorrindo** está bem.
- **Laranja** é só de quem precisa de um toque, do botão que dá o toque e de quem voltou depois de um. O resto é cinza.
- Ao dar um toque, uma bolinha voa do botão até a carinha, que sente e pisca. Aí vem o próximo.
- Uma coluna só, de 540 px, igual no computador e no celular. Tema claro e escuro.
- As palavras sublinhadas da frase se trocam ali mesmo ("Carla manda hoje, pelo WhatsApp").

## 3. As telas

| Lugar | Endereço | O que mostra |
| --- | --- | --- |
| Hoje | `/inicio` | Quem pede um toque, um por vez, e embaixo a turma toda. No fim, "Tudo em dia". |
| Um cliente | `/contatos/empresas/:id` | A mesma cena, os seis meses em barras, a conversa e com quem falar. |
| Clientes | `/clientes` | Uma carinha por cliente e a busca (tecla `/` de qualquer tela). |
| Respostas | `/disseram` | Felizes, mais ou menos e tristes, do que os tristes falam e as palavras de cada um. |
| Pesquisas | `/pesquisa` | A pergunta como o cliente a vê e a regra dos envios numa frase. |
| Resultado | `/voltaram` | Quanto voltou, quem voltou e a comparação com quem ficou sem toque. |

As páginas de sempre continuam nos endereços delas, com as cores novas, e aparecem embaixo de cada tela (`MaisDetalhes`): lista
completa, todas as respostas, painel, relatórios, formulários, envios, mês a mês. As Configurações ficam no menu da conta.

## 4. O código (`web/src/modulos/cara`)

- `cara.css`: as cores (classe `cara` no `<html>`; `dark` para o escuro) e o que é comum às telas novas (classes `c-…`). As
  telas de sempre pegam as cores pelas variáveis `--t-*`.
- `Cara.vue` e `humor.ts`: a carinha e de onde vem o humor. A nota vale por 45 dias, como em `tristes` na API.
- `Roda.vue`: as carinhas do dia em fila e a bolinha que voa. `Turma.vue` e `turma.ts`: a foto da turma, sem ninguém encostar.
- `Toque.vue`: a mensagem, a frase (`Palavra.vue`) e os botões. Não tem elemento em volta, para os botões ficarem presos embaixo
  enquanto a cena rola.
- `usarDia.ts`: a fila do dia, os já vistos, dar, adiar, recusar e desfazer. Um estado só para Hoje e para o cliente.
- `frases.ts` e `historia.ts`: tudo o que a tela diz. `lugares.ts`: o menu e as páginas de cada lugar.

## 5. Regras do toque

- **O que a tela mostra é o que sai.** Trocar uma palavra da frase muda a mensagem na hora.
- São 20 segundos para desfazer (`FOLGA_S`).
- **Agora não** guarda até amanhã, neste navegador; a decisão continua valendo. **Não precisa** recusa e pergunta por quê.
- Por e-mail, quem manda é o Toqqi, em nome de quem cuida. Pelo WhatsApp e por telefone, a pessoa recebe a mensagem pronta.
- Quem dá é quem fala, ou a pessoa não tem e-mail para ser avisada: a conversa abre no próprio clique (e a tela diz por quê).
- Pelo teclado, depois de um toque o foco vai para o próximo; no fim, para o recado.
- Reler a fila não apaga o que a pessoa escreveu.

## 6. O que falta

Configurações, indicações e o primeiro dia ainda são as telas de antes, dentro da moldura.
