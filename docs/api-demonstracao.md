# Conta de demonstração (0039)

Uma empresa inventada, a **Distribuidora Aurora**, com seis meses de vida, para a equipe Toqqi testar e mostrar o produto.
Fica em Plataforma › Contas › **Abrir demonstração** (só superadmin).

| Rota | O que faz |
| --- | --- |
| `POST /plataforma/demonstracao/entrar` | Devolve uma sessão de administrador da demonstração, na forma do login. Faz a conta se não existe ou se é de outro dia. |
| `POST /plataforma/demonstracao/recomecar` | Apaga e refaz (204). As sessões abertas nela caem. |

- **Uma só**: `contas.demonstracao`, com índice único. `conta.demonstracao` vem em `GET /eu`, no login e na lista de contas.
- **Refeita na primeira entrada de cada dia**, porque as datas são relativas a hoje. Dentro do dia, o que foi feito fica.
- **Nenhum e-mail sai**: `core.email` registra o envio e não chama o provedor. Endereços em `.example`, telefones inválidos.
- **Fora dos números**: não entra em Plataforma › Visão geral nem recebe nota de risco.
- **No site**: a sessão vale só na aba em que abriu (`sessionStorage`); o login de quem abriu não muda.
- As decisões pendentes saem do `gerar` de verdade, lendo as respostas e notas gravadas por
  `api/toqqi/modulos/plataforma/demonstracao.py`.

O que ela mostra: 4 decisões na fila (uma nota 4 com compras caindo, um cliente parado há um mês, um comprando menos e um
problema resolvido sem retorno), NPS de 24 a 38 em seis meses e R$ 18 mil por mês que voltaram. Os envios estão no automático,
como numa conta em uso.

A **Embalagens Meia Ponte** tem história para a tela do cliente: três respostas em seis meses (elogio, ressalva, reclamação) e um
toque da Carla há pouco mais de dois meses ("Carla combinou entrega fixa às terças."). Os números da conta não mudam por causa dela.

É também a única conta com o visual novo (docs/cara-a-cara.md).
