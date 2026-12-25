# O visual novo: Toqqi cara a cara

Pedido do Marcelo em 23/12/2026, depois de ver o "no ritmo": "parece estranho, precisa ficar muito melhor, amigável e um design
perfeito e minimalista". Aprovado no mesmo dia. Os desenhos estão em `claude/toqqi-cara-a-cara-design.md` (projeto). A API é a de
docs/api-ritmo.md.

## 1. Quem vê

**Todas as contas, desde 23/12/2026** (antes, só a de demonstração). `LayoutLogado.vue` escolhe a moldura por
`sessao.novoVisual`, que agora é sempre verdadeiro. A de sempre (`AppLayout` e o Início antigo) ficou no código só para poder
voltar: pondo `novoVisual` falso, tudo volta a ser como era. Quando não houver mais volta, ela sai.

Quem já usava o Toqqi lê uma vez, no lugar da saudação de Hoje, "Estou de cara nova. O que mudou?" (`usarCaraNova.ts`), com o
caminho para a Ajuda › Onde fica cada coisa.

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
| Começar | `/comecar` | O primeiro dia, em três perguntas, uma por vez (só administrador). |
| Contar uma notícia | `/contar` | Quem já pode ouvir, para quem ligar e quem ainda não pode (docs/api-conversas.md). |
| Fazer os ímãs | `/imas` | O ímã de cada cliente, para imprimir (docs/api-imas.md). |
| Se alguém sair | `/se-alguem-sair` | Quanto só conhece uma pessoa da equipe (docs/api-ritmo.md §8). |

Entrar, criar conta e senha (`layouts/AcessoLayout.vue`) têm a mesma cara, sem cartão. A carinha acompanha o que se escreve, fecha
os olhos na senha (humor `cobre`), espia com um olho se a senha está à mostra e fica triste quando algo não deu certo.

Nada rola nessas telas (25/12/2026): no computador, a carinha e o título ficam de um lado e o formulário do outro, e ela olha para o campo
em uso; no celular, ela sobe para a linha do logo. O título de cada tela vai para embaixo da carinha pelo `CabecalhoAcesso`
(`layouts/recepcao.ts`). Só criar conta, que tem mais campos, rola no celular.

## 3.1 O que o cliente e o gestor recebem (24/12/2026)

- **A pesquisa** (`src/pesquisa`, usada em `/r`, `/f`, embutida e na prévia do editor): sem cartão, tudo no meio, com a carinha
  (`Rosto.vue`) na cor da empresa. Ela fica neutra até a pessoa escolher a nota, para não puxar a resposta, e só então reage; no fim
  sorri, ou fica séria para quem deu nota baixa. O avanço sozinho espera 0,7 s para dar tempo de ver. Embutida num site, sem carinha.
  Os cinzas vêm de `cores.css`.
- **O e-mail da pesquisa** (`envios/mensagens.py`) e a prévia dele em Configurações: fundo branco, a pergunta grande, notas neutras; no
  CSAT, as carinhas. As imagens ficam em `web/public/email`.
- **Os e-mails do Toqqi** (`core/email.py`): a carinha do Toqqi no alto e um botão grande. "Para você decidir" leva um toque só, o de
  maior valor, e "Mais N no Toqqi".
- **O link do e-mail** (`/decidir/:token`): a mesma cena de Hoje, com "Dar um toque".

As três telas `/contar`, `/imas` e `/se-alguem-sair` são atalhos no alto de **Clientes** (`atalhos` em `lugares.ts`), só para quem tem `decisoes.aceitar`.

As páginas de sempre continuam nos endereços delas, com as cores novas, e aparecem embaixo de cada tela (`MaisDetalhes`): lista
completa, todas as respostas, painel, relatórios, formulários, envios, mês a mês. Na tela de um cliente, "Ficha completa"
(`/contatos/empresas/:id/ficha`) abre a de antes, com todo o cadastro. As Configurações ficam no menu da conta.

### O topo

- **Ver demo**: só a equipe Toqqi (superadmin). Abre a demonstração na mesma aba; lá dentro, o mesmo botão vira **Sair da demo** e
  devolve a aba ao login de antes. "Recomeçar a demo" fica no menu da conta. Detalhes em docs/api-demonstracao.md.
- **Teste: N dias** (ou Grátis): leva aos planos quem cuida da assinatura.
- **Um ponto nas iniciais**: chegou um pedido de acesso, a resposta a um feedback ou, para a equipe Toqqi, um feedback de cliente.
  O que chegou é o primeiro item do menu da conta.

### Hoje, quando não há toque para dar (`oQueFalta.ts`)

| Situação | O que diz | O botão |
| --- | --- | --- |
| Nenhum cliente | Ainda não conheço os seus clientes. | Começar (ou Trazer uma planilha) e "Ver com dados de exemplo" |
| Decisões em pausa | Os toques estão em pausa. | Voltar a receber |
| Sem notas fiscais nem pesquisa mandada | Falta perguntar aos seus clientes. | Ligar a pesquisa, Mandar a pesquisa ou Ver o que falta |
| Sem notas fiscais, à espera da primeira resposta | A pesquisa está no ar. / Já perguntei. Agora é com eles. | |
| Quem só acompanha (sem `decisoes.aceitar`) | Bom dia, Ana. Nada espera por você hoje. | |
| O resto | Tudo em dia | |

Embaixo da turma, em voz baixa, o que não está andando: a última nota é antiga, quase todos comprando menos ao mesmo tempo, a
pesquisa desligada ou parada. A frase só diz que os outros "estão bem" quando as compras contam isso.

## 4. O código (`web/src/modulos/cara`)

- `cara.css`: as cores (classe `cara` no `<html>`; `dark` para o escuro) e o que é comum às telas novas (classes `c-…`). As
  telas de sempre pegam as cores pelas variáveis `--t-*`.
- `Cara.vue` e `humor.ts`: a carinha e de onde vem o humor. A nota vale por 45 dias, como em `tristes` na API.
- `Roda.vue`: as carinhas do dia em fila e a bolinha que voa. `Turma.vue` e `turma.ts`: a foto da turma, sem ninguém encostar.
- `Toque.vue`: a mensagem, a frase (`Palavra.vue`) e os botões. Não tem elemento em volta, para os botões ficarem presos embaixo
  enquanto a cena rola.
- `usarDia.ts`: a fila do dia, os já vistos, dar, adiar, recusar e desfazer. Um estado só para Hoje e para o cliente.
- `frases.ts` e `historia.ts`: tudo o que a tela diz. `lugares.ts`: o menu e as páginas de cada lugar.
- `contar.ts`, `pontes.ts` e `qr.ts`: as palavras e as contas de Contar, Se alguém sair e Fazer os ímãs. `NumeroNaFrase.vue` e
  `DiaNaFrase.vue`: um número e um dia que se trocam na própria frase. `Rostos.vue`: a fila de carinhas em que se escolhe uma.
- `usarCara.ts`: liga a classe `cara` e pinta a barra do navegador no celular. Toda tela fora da moldura que usa o visual novo
  (como `/comecar`) chama isto. `Escala.vue`: as notas para experimentar, na Pesquisa e no Começar.

## 5. Regras do toque

- **O que a tela mostra é o que sai.** Trocar uma palavra da frase muda a mensagem na hora.
- São 20 segundos para desfazer (`FOLGA_S`).
- **Agora não** guarda até amanhã, neste navegador; a decisão continua valendo. **Não precisa** recusa e pergunta por quê.
- Por e-mail, quem manda é o Toqqi, em nome de quem cuida. Pelo WhatsApp e por telefone, a pessoa recebe a mensagem pronta.
- Quem dá é quem fala, ou a pessoa não tem e-mail para ser avisada: a conversa abre no próprio clique (e a tela diz por quê).
- Pelo teclado, depois de um toque o foco vai para o próximo; no fim, para o recado.
- Reler a fila não apaga o que a pessoa escreveu.
- Com Hoje aberta, a fila é relida a cada 30 segundos. Quem chega é anunciado ("X acabou de chamar. Ver agora"), e quem está em cena
  continua.

## 6. Medidas

Numa conta com 1.000 clientes e 20 mil notas fiscais em 7 meses, `GET /ritmo` leva 0,25 s e `GET /ritmo/clientes`, 0,22 s; com 5.000
clientes e 100 mil notas, 1,5 s e 1,1 s (metade é ler as notas). A resposta não cresce: são até 40 clientes, cerca de 15 KB.

## 7. O que falta

Configurações e indicações ainda são as telas de antes, dentro da moldura.
