# A conversa difícil: contar uma notícia aos clientes (0041)

Pedido do Marcelo em 23/12/2026 ("pense em potencial de funcionalidade que o mercado ainda não pensou e que gera fricção") e
aprovado no mesmo dia ("Curti todas, pode implementar"). Um aumento de preço dito na hora errada vira motivo para o cliente
sair. O Toqqi olha como cada um está e separa quem já pode ouvir, com quem é melhor falar e quem ainda não pode.

Permissão em todas as rotas: `contatos.ver` e `decisoes.aceitar`. Trocar quem atende pede também `contatos.editar`.

## 1. As rotas

| Rota | O que faz |
| --- | --- |
| `POST /conversas/ensaio` | Os textos e os três grupos. **Não grava nem manda nada.** |
| `POST /conversas` | Começa (201): grava a conversa e avisa por e-mail quem pode ser avisado. |
| `GET /conversas` | As 20 mais novas, cada uma com quantos já sabem e no que deu. |
| `GET /conversas/{id}` | Como está, cliente por cliente. |
| `POST /conversas/{id}/clientes/{empresa_id}` | `{acao: contei \| fora \| voltar, canal?, texto?}` |
| `POST /conversas/{id}/encerrar` | Acabou. O e-mail que ainda esperava a hora não sai mais. |

## 2. A notícia e as palavras (`textos.py`)

| `tipo` | Campos | A frase |
| --- | --- | --- |
| `preco` | `percentual` (até 100), `a_partir` (até um ano), `motivo` (fornecedor, frete, custos) | O preço sobe 6% a partir de 1º de fevereiro. |
| `atraso` | `dia`, `dias` (1 a 60), `motivo` (transportadora, estoque, estrada) | As entregas de quinta atrasam dois dias. |
| `vendedor` | `sai_id`, `entra_id` | Ana cuida dos clientes de Felipe a partir de hoje. |
| `outra` | `escrito` (10 a 1.200 letras) | A primeira frase do que a pessoa escreveu. |

- `para`: `todos` ou `semana` (quem comprou nos últimos sete dias). `por_onde`: `email` ou `whatsapp`, para quem pode ser avisado.
- Saem três textos prontos: `texto` (mensagem), `roteiro` (o que dizer ao telefone) e `assunto`. A pessoa muda o que quiser.
- **A saudação fica fora do texto**: "Olá, Paula! Aqui é Felipe, da Aurora." entra na hora, com o contato e quem cuida de cada um
  (`textos.completo`; na tela, `mensagemInteira`, que tem de dizer o mesmo). Sem vendedor, assina quem está contando.

## 3. Os três grupos (`grupos.py`)

- **`esperar`, "Ainda não"**, com o `motivo`: `reclamou` (e nada mostra que passou), `parou`, `caiu`, `falta_contar` (o problema
  dele foi resolvido e ele ainda não sabe) ou `aberto` (um plano de ação de nota baixa sem fim).
- **`ligar`, "Ligue você"**: os que somam 60% das compras do mês, no máximo oito (`pesa`), e quem só tem telefone.
- **`avisar`, "Pode avisar"**: os outros.
- **O que não pode esperar** (`atraso` e `vendedor`): quem ficaria em "Ainda não" vai para "Ligue você", com o motivo à vista.
- Quem não compra há mais de quatro meses fica de fora (`antigos`), só nas contas com notas fiscais e nunca quando muda quem atende.
  Quem não tem telefone nem e-mail aparece em `sem_contato`.
- Em `grupos: {empresa_id: grupo}` a pessoa muda alguém de grupo. O motivo dessa linha vira `pedido`.
- Tudo é lido em lote: mil clientes custam as mesmas consultas que dez.

## 4. Depois de começar

Cada cliente tem uma `situacao`: `enviando` (o e-mail está na fila, com `sai_em`), `contado`, `vez` (falta contar), `espera`, `falhou`
(com `erro`) ou `fora`. `soma` conta cada uma.

- **Quem esperava entra na fila sozinho** quando nada mais o segura (`ja_pode`). Dá para contar antes, se a pessoa quiser.
- `contei` por e-mail manda; pelo WhatsApp e por telefone, registra o que a pessoa fez. O segundo clique não conta duas vezes.
- `voltar` desfaz o e-mail que ainda não saiu e o que foi marcado à mão. E-mail enviado: 409 `ja_sabe`.
- Cada cliente avisado vira uma decisão do tipo **`noticia`**, com a mensagem inteira. Ela aparece na conversa com o cliente
  (docs/api-ritmo.md §2), mas não é toque: não entra na lista de decisões, no Boletim nem no Resultado, não ocupa os 14 dias entre
  uma mensagem e outra e sai mesmo com as decisões em pausa.
- `GET /ritmo` traz `conversa: {id, tipo, faltam, nome}` enquanto alguém ainda precisa ouvir: é a linha de Hoje.
- **Depois**, por 60 dias, as compras contam: `comprou`, `cedo` (menos de 15 dias, ou do dobro do costume dele) ou `parou`. No aumento, comprar
  antes de o preço novo valer ainda não é resposta, e `a_mais` soma quanto entra a mais por mês de quem continuou.
- Quando muda quem atende, os clientes, os planos de ação abertos e os toques que esperavam passam para a pessoa nova, com o
  nome trocado na mensagem.

## 5. Limites

- Cinco conversas por dia; a mesma notícia de novo em 10 minutos: 409 `ja_comecou`.
- Conta em análise ou sem assinatura não começa. Quem saiu da lista só aparece para ligação. O e-mail respeita a janela de envios.
- **Plano Grátis**: cada e-mail gasta um dos envios do mês. Quando acabam, o cliente fica para WhatsApp ou telefone. A mensagem não pode
  pedir senha, cartão, dados bancários ou código (422).
- Auditoria: `conversa_iniciada` e `conversa_encerrada`.

## 6. As telas (`web/src/modulos/cara`)

- **`/contar`** (`ContarView`): o que é → a frase com as palavras que se trocam → os três grupos, com a mensagem de cada um ou o
  motivo → "Avisar". O endereço guarda o tipo (`?tipo=preco`; `?tipo=vendedor&sai=5` vem de "Se alguém sair").
- **`/contar/{id}`** (`ContandoView`): um cliente por vez, com o telefone e o que dizer; embaixo, quem já sabe e quem ainda não pode. No fim,
  quem continuou comprando.
- As contas e as frases ficam em `contar.ts`.

## 7. Banco (migração `0041_conversas_imas`)

`conversas` e `conversas_clientes` (com o isolamento por conta), `decisoes.tipo` aceita `noticia` e `decisoes.conversa_id`.
