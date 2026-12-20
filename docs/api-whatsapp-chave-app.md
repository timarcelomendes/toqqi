# WhatsApp: a chave secreta do app da Meta de cada conta (0034)

Pedido do Marcelo em 20/12/2026 ("Resolver" os consertos de `claude/toqqi-agente.md`, no projeto).

## O problema
O guia de conexão manda cada cliente criar o próprio app na Meta, gerar o token nele e apontar o webhook desse app
para o Toqqi. A Meta assina cada aviso (entregue, lido, mensagem recebida) com a **chave secreta do app que recebe o
webhook**. O Toqqi só conferia a chave do app da plataforma (`WHATSAPP_APP_SECRET`), então todo aviso dessas contas
voltava 401: nem o SAIR chegava.

## Banco
- `whatsapp_contas.app_secret_cifrado` (text, null): a chave secreta do app da conta, cifrada como o token
  (`core.segredos`). Null: a conta usa o app da plataforma ou ainda não informou.
- `whatsapp_contas.ultimo_aviso_em` (timestamptz, null): o último aviso aceito para o número.

## API
- `PUT /integracoes/whatsapp` (conectar) aceita `app_secret` (opcional; 32 caracteres de 0-9 e a-f). Com ela, a API
  confere na Graph API se a chave é do app que gerou o token: `GET /{phone_number_id}?fields=id&appsecret_proof=…`,
  com a prova = HMAC-SHA256(chave, token). A Meta recusa a prova errada com o código 100 ("Invalid appsecret_proof
  provided in the API argument") → 422 no campo `app_secret` ("A Meta diz que esta chave secreta não é do app que
  gerou o token…"). Falha de rede ou outra recusa → 422 no mesmo campo ("Não conseguimos conferir… agora"). Nada é
  salvo quando a chave não confere. Sem `app_secret`, reconectar mantém a chave já salva.
- `PATCH /integracoes/whatsapp` aceita `app_secret` (só administrador): a mesma conferência, com o token salvo;
  auditoria `whatsapp_chave_app_salva` (atenção). Sem conexão: 409 `whatsapp_nao_conectado`.
- `GET /integracoes/whatsapp` ganha `chave_do_app` (bool; a chave nunca volta) e `ultimo_aviso_em` (ISO ou null).
- Auditoria `whatsapp_conectado` ganha `chave_do_app` (bool).

## Webhook (`POST /publico/whatsapp/webhook`)
1. Corpo acima de 1 MB: 413 (um aviso da Meta tem poucos KB).
2. `X-Hub-Signature-256` precisa começar com `sha256=`.
3. Assinado com a chave da plataforma: o aviso inteiro vale, como antes.
4. Senão, os `phone_number_id` do aviso só servem para achar as contas e as chaves a testar; vale a chave de cada
   conta que conferir, e **só as mudanças dos números dessas contas** são processadas (um app não fala pelo número de
   outra conta, mesmo dentro do mesmo aviso).
5. Nenhuma chave confere: 401, sem processar nada.
Cada mudança aceita marca `ultimo_aviso_em` da conta.

## Telas
- Guia de conexão, passo 5: onde copiar a chave (Configurações do app › Básico › Chave secreta do app). Passo 6:
  campo "Chave secreta do app", obrigatório na tela.
- Painel conectado: linha "Avisos da Meta" (recebendo, com a data do último; falta a chave; nenhum aviso ainda) e o
  cartão "Chave secreta do app" enquanto ela não estiver salva; com ela salva, "Trocar a chave secreta" nos dados do
  webhook.

## Testes
`api/tests/test_whatsapp_chave_app.py` (a Graph API falsa confere o `appsecret_proof`) e
`web/tests/whatsappChaveApp.test.ts`.
