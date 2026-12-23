# O visual novo: Toqqi no ritmo

Pedido do Marcelo em 22/12/2026: "repense o design completo, da área logada, para algo moderno e nunca visto". Aprovado no mesmo
dia. Os desenhos estão em `claude/toqqi-ritmo-design.md` (projeto). A API é a de docs/api-ritmo.md.

## 1. Quem vê

`sessao.novoVisual` (hoje: a conta de demonstração). `LayoutLogado.vue` escolhe a moldura: `RitmoLayout` ou a de sempre
(`AppLayout`). Para ligar para mais gente, muda só essa linha. Quem não tem o visual novo não baixa nem vê nada dele, e
`/procurar` leva para Contatos.

## 2. A lei

**À esquerda, no escuro, o que já aconteceu. À direita, no claro, o que vai acontecer. A costura entre os dois é hoje.** No
celular, em cima e embaixo. Tudo obedece: o título é cortado pela costura, o menu fica do lado do que mostra, o recado do que
acabou de acontecer aparece onde ele vai ficar.

- **Bolinha**: uma compra. A área é o valor.
- **Anel laranja**: a compra que faltou ou veio menor. **Anel escuro**, à direita: a próxima compra esperada.
- **Boca**: o que o cliente disse. A curva é a nota.
- **Laranja** é só do toque, ou de onde cabe um. Nada mais na tela é laranja.
- Uma ação por vez: o botão é a próxima bolinha da linha do cliente.

Cores e movimentos ficam em `ritmo.css`, sob a classe `ritmo` do `<html>`. As telas ainda não redesenhadas abrem dentro da moldura
nova com as mesmas cores, porque usam as variáveis `--t-*`.

## 3. As telas

| Tela | Computador | Celular (menos de 900 px) |
| --- | --- | --- |
| Hoje (`/inicio`) | `Palco` | `HojeCelular`: um por vez; arrastar para o lado é "Agora não" |
| A linha do cliente (`/contatos/empresas/:id`) | `Palco`, a mesma linha que cresce | `ClienteCelular`: seis meses em pé, abre no hoje |
| Procurar (`/procurar`, ou a tecla `/`) | `ProcurarView` | a mesma |

Entre 900 e 1200 px, a tela inteira encolhe em vez de quebrar.

- `tempo.ts`: onde cada dia fica na tela, as faltas, as próximas e o tamanho da bolinha.
- `frases.ts`: tudo o que a tela diz. `historia.ts`: os acontecimentos do cliente em palavras.
- `usarRitmo.ts`: a fila do dia, os já vistos, dar, adiar, recusar e desfazer. Um estado só para Hoje e para o cliente.
- `AcaoToque.vue`: o botão, a frase com as palavras que se trocam (`Palavra.vue`) e a mensagem.
- `lugares.ts`: os lugares do menu e as telas de cada um.

## 4. Regras do toque

- **O que a tela mostra é o que sai.** Trocar uma palavra da frase muda a mensagem na hora.
- São 20 segundos para desfazer (`FOLGA_S`).
- **Agora não** guarda até amanhã, neste navegador; a decisão continua valendo. **Não precisa** recusa e pergunta por quê.
- Quem dá é quem fala, ou a pessoa não tem e-mail para ser avisada: a conversa abre no WhatsApp no próprio clique.
- Pelo teclado, depois de um toque o foco vai para o próximo; no fim, para o recado.
- Reler a fila não apaga o que a pessoa escreveu.

## 5. O que falta

O que voltou, O que dizem, O que vem, A pesquisa e O combinado ainda são as telas de antes, dentro da moldura.
