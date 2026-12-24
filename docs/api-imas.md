# O cliente também dá um toque: o ímã (0041)

Aprovado pelo Marcelo em 23/12/2026. A pesquisa pergunta quando a empresa quer. O ímã deixa o cliente falar quando acontece:
ele encosta o celular, escolhe uma carinha, escreve se quiser, e quem cuida dele fica sabendo na hora.

## 1. O código de cada cliente

| Rota | O que faz |
| --- | --- |
| `GET /imas` (`contatos.ver`) | Os clientes ativos com contato, com `codigo`, quem cuida, quantos toques e o último. `sem_contato`: quantos ficaram de fora. |
| `POST /imas` (`+ decisoes.aceitar`) | `{empresas?}`: cria o código de quem ainda não tem (todos, sem a lista). |
| `POST /imas/{empresa_id}/trocar` (`+ decisoes.aceitar`) | O ímã sumiu: código novo, e o antigo para de valer. |

O código tem 12 letras e números sorteados (sem os que se confundem) e é único no Toqqi inteiro (`empresas.codigo_toque`).

## 2. A página: `/t/{codigo}`, sem login

- `GET /publico/toque/{codigo}`: `{conta, logo_url, cliente, quem, recebido_em, mencao_toqqi}`. Só o nome da empresa, o do cliente e o
  primeiro nome de quem cuida dele. `recebido_em`: um recado que ainda espera resposta, para a página dizer que ele chegou.
- `POST /publico/toque/{codigo}`: `{cara: feliz | neutro | triste, texto?, nome?}` → 201 `{quem, junto}`.
- Código trocado, de cliente inativo ou inventado: 404 `link_invalido`, sem dizer qual. Limite por IP, como nas pesquisas.
- **Um assunto por vez**: de novo em 24 horas, antes de alguém responder, o recado novo entra no mesmo toque (`junto`). Um "tudo certo" não se
  mistura com uma reclamação. No máximo oito por dia e por cliente (429 `muitos_toques`).

A página é um site à parte (`web/toque.html`, `src/publico/toque.ts`), leve, com a regra `/t/*` no `render.yaml`. Se a regra ainda não
valer no servidor, `src/entrada.ts` abre a mesma página.

## 3. O que acontece com o recado

- É uma resposta como as outras: canal **`ima`**, satisfação 5, 3 ou 1, num formulário do sistema ("Toque do cliente",
  `formularios.do_toque`) que não aparece na lista, não conta no limite do plano e não manda agradecimento.
- **Algo deu errado** e **Mais ou menos** viram plano de ação e **toque em Hoje logo depois da resposta** (`decisoes/na_hora.py`), com a mensagem de
  quem responde a um recado ("Recebi o recado de vocês…"). Não gastam o máximo de decisões por dia.
- **Sem os 14 dias**: foi o cliente quem chamou, então a resposta a ele sai mesmo com uma mensagem recente.
- Quem ouve: quem escreveu o nome, se é um contato do cliente; senão, quem costuma responder. O nome aparece na tela mesmo sem cadastro.
- Quem cuida recebe o e-mail "X deu um toque" quando algo deu errado.
- **Fora do CSAT e da taxa de resposta**: quem chama quase sempre tem um problema, e ninguém perguntou nada. Os comentários entram
  nos assuntos das reclamações e nas vozes de Respostas.
- Webhooks e a API de integração mandam `canal: "ima"`.

## 4. As telas

- **`/imas`** (`ImasView`): o ímã como sai, "Imprimir" (oito por folha A4, com linha de corte), "Só este", "Copiar o link" (para gravar num
  adesivo NFC), "Experimentar" e "O ímã sumiu". O QR Code é feito no navegador (`qr.ts`): o endereço não passa por serviço de fora.
- **Hoje**: com a tela aberta, ela olha a fila a cada 30 segundos e ao voltar para a aba. Quem chegou aparece em "X acabou de chamar.
  Ver agora", sem tirar de cena o cliente que a pessoa está vendo.
- **Um cliente**: "O ímã dele", com "Copiar o link".

## 5. Banco (migração `0041_conversas_imas`)

`empresas.codigo_toque`, `respostas.canal` aceita `ima` e `formularios.do_toque` (um por conta).
