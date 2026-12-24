# Conta de demonstração (0039)

Uma empresa inventada, a **Distribuidora Aurora**, com seis meses de vida, para a equipe Toqqi testar e mostrar o produto.
Abre em **Ver demo**, no alto de qualquer tela (só superadmin), ou em Plataforma › Contas › **Abrir demonstração**, em outra aba.

| Rota | O que faz |
| --- | --- |
| `POST /plataforma/demonstracao/entrar` | Devolve uma sessão de administrador da demonstração, na forma do login. Faz a conta se não existe ou se é de outro dia. |
| `POST /plataforma/demonstracao/recomecar` | Apaga e refaz (204). As sessões abertas nela caem. |

- **Uma só**: `contas.demonstracao`, com índice único. `conta.demonstracao` vem em `GET /eu`, no login e na lista de contas.
- **Refeita na primeira entrada de cada dia**, porque as datas são relativas a hoje. Dentro do dia, o que foi feito fica.
- **Nenhum e-mail sai**: `core.email` registra o envio e não chama o provedor. Endereços em `.example`, telefones inválidos.
- **Fora dos números**: não entra em Plataforma › Visão geral nem recebe nota de risco.
- **No site**: a sessão vale só na aba em que abriu (`sessionStorage`); o login de quem abriu não muda. **Sair da demo** devolve a aba a
  ele: o do `localStorage` ou, quando valia só naquela aba, o que ficou guardado ao lado (`toqqi.sessao-de-antes`). A página carrega de
  novo na entrada e na saída, para nada de uma conta ficar na memória da outra. Se a demonstração recomeça em outra aba, a que ficou
  para trás também volta sozinha.
- **Recomeçar a demo**, no menu da conta, sai, refaz e entra de novo (`/demonstracao?recomecar=1`).
- As decisões pendentes saem do `gerar` de verdade, lendo as respostas e notas gravadas por
  `api/toqqi/modulos/plataforma/demonstracao.py`.

O que ela mostra: 4 decisões na fila (uma nota 4 com compras caindo, um cliente parado há um mês, um comprando menos e um
problema resolvido sem retorno), NPS de 24 a 38 em seis meses e R$ 18 mil por mês que voltaram. Os envios estão no automático,
como numa conta em uso.

A **Embalagens Meia Ponte** tem história para a tela do cliente: três respostas em seis meses (elogio, ressalva, reclamação) e um
toque da Carla há pouco mais de dois meses ("Carla combinou entrega fixa às terças."). Os números da conta não mudam por causa dela.

Desde a 0041 ela mostra também as três telas novas: o **Empório Goiás** reclamou pelo ímã; uma notícia de dois meses e meio atrás ("O preço
sobe 4%…") já tem resultado (os 20 clientes continuaram, R$ 6.356 a mais por mês); e, se alguém sair, a Carla é a única que conhece boa parte das
compras. Contar uma notícia de aumento separa sempre 11 para avisar, 4 para ligar e 5 que ainda não podem.

O visual é o mesmo das outras contas (docs/cara-a-cara.md); o topo mostra "Sair da demo".
