"""WhatsApp, a chave secreta do app da Meta de cada conta (0034, pedido do Marcelo em 20/12/2026; contrato em
docs/api-whatsapp-chave-app.md). Quem conecta o próprio app (o caminho do guia) recebe os avisos assinados com a chave
desse app: com ela salva, o webhook aceita entregue, lido e SAIR; a chave é conferida na Meta pelo `appsecret_proof`
antes de ser salva, fica cifrada e nunca volta nas respostas; um app só fala pelos números das contas dele."""
import hashlib
import hmac

import pytest
from util import (
    API,
    APP_SECRET,
    CHAVE_APP_CLIENTE,
    TOKEN_META,
    aviso_meta,
    aviso_mensagem,
    conectar_whatsapp,
    conta_pronta,
    criar_contato,
    membro,
    sql,
)

from toqqi.core.config import config
from toqqi.core.segredos import decifrar

OUTRA_CHAVE = "fedcba9876543210fedcba9876543210"


def ver(client, h) -> dict:
    return client.get(f"{API}/integracoes/whatsapp", headers=h).json()


@pytest.fixture
def admin(client, dono, meta):
    a = conta_pronta(client, "ana@alfa.com.br", empresa="Alfa Distribuidora")
    sql(dono, "update contas set situacao = 'cortesia' where id = :c", c=a["conta"]["id"])
    criar_contato(client, a["h"], nome="João", email=None, telefone="11987654321")
    return a


def _provas(meta) -> list[str]:
    return [p.url.params["appsecret_proof"] for p in meta.pedidos if "appsecret_proof" in p.url.params]


def test_conectar_com_a_chave_do_app(client, admin, meta, dono):
    r = conectar_whatsapp(client, admin["h"], app_secret=CHAVE_APP_CLIENTE)
    assert r.status_code == 200, r.text
    assert (r.json()["chave_do_app"], r.json()["ultimo_aviso_em"]) == (True, None)
    assert CHAVE_APP_CLIENTE not in r.text and CHAVE_APP_CLIENTE not in client.get(
        f"{API}/integracoes/whatsapp", headers=admin["h"]).text
    # conferida na Meta pela prova (HMAC do token com a chave), e guardada cifrada
    assert _provas(meta) == [hmac.new(CHAVE_APP_CLIENTE.encode(), TOKEN_META.encode(), hashlib.sha256).hexdigest()]
    (cifrada,), = sql(dono, "select app_secret_cifrado from whatsapp_contas")
    assert cifrada != CHAVE_APP_CLIENTE and decifrar(cifrada) == CHAVE_APP_CLIENTE
    (detalhe,), = sql(dono, "select detalhe from auditoria where evento = 'whatsapp_conectado'")
    assert detalhe["chave_do_app"] is True and CHAVE_APP_CLIENTE not in str(detalhe)
    # reconectar sem a chave mantém a salva
    assert conectar_whatsapp(client, admin["h"]).json()["chave_do_app"] is True
    assert decifrar(sql(dono, "select app_secret_cifrado from whatsapp_contas")[0][0]) == CHAVE_APP_CLIENTE


def test_chave_de_outro_app_ou_em_formato_errado(client, admin, meta, dono):
    r = conectar_whatsapp(client, admin["h"], app_secret=OUTRA_CHAVE)
    assert r.status_code == 422 and r.json()["erro"]["campos"]["app_secret"].startswith(
        "A Meta diz que esta chave secreta não é do app que gerou o token.")
    assert sql(dono, "select count(*) from whatsapp_contas") == [(0,)]  # nada salvo
    for errada in ("curta", "g" * 32, CHAVE_APP_CLIENTE + "0"):
        r = conectar_whatsapp(client, admin["h"], app_secret=errada)
        assert r.status_code == 422 and "app_secret" in r.json()["erro"]["campos"]
    # a Meta fora do ar na conferência: não salva e pede para tentar de novo
    meta.erro_prova = (503, {"message": "Service temporarily unavailable", "code": 2})
    r = conectar_whatsapp(client, admin["h"], app_secret=CHAVE_APP_CLIENTE)
    assert r.status_code == 422 and r.json()["erro"]["campos"]["app_secret"].startswith(
        "Não conseguimos conferir a chave secreta com a Meta agora.")
    assert sql(dono, "select count(*) from whatsapp_contas") == [(0,)]


def test_salvar_a_chave_depois_pelo_painel(client, admin, meta, dono):
    h = admin["h"]
    url = f"{API}/integracoes/whatsapp"
    assert client.patch(url, headers=h, json={"app_secret": CHAVE_APP_CLIENTE}).status_code == 409  # não conectado
    assert conectar_whatsapp(client, h).json()["chave_do_app"] is False
    r = client.patch(url, headers=h, json={"app_secret": OUTRA_CHAVE})
    assert r.status_code == 422 and "app_secret" in r.json()["erro"]["campos"]
    assert ver(client, h)["chave_do_app"] is False
    r = client.patch(url, headers=h, json={"app_secret": CHAVE_APP_CLIENTE})
    assert r.status_code == 200 and r.json()["chave_do_app"] is True and r.json()["ativo"] is True
    assert sql(dono, "select count(*) from auditoria where evento = 'whatsapp_chave_app_salva'") == [(1,)]
    # quem não é administrador não mexe
    gestor = membro(client, h, "gestor@alfa.com.br", "gestor")
    assert client.patch(url, headers=gestor["h"], json={"app_secret": OUTRA_CHAVE}).status_code == 403


def test_webhook_aceita_o_aviso_assinado_pela_chave_da_conta(client, admin, meta, dono, monkeypatch):
    monkeypatch.setattr(config(), "WHATSAPP_APP_SECRET", "chave-da-plataforma-que-nao-e-a-do-cliente")
    assert conectar_whatsapp(client, admin["h"]).status_code == 200
    sair = aviso_mensagem("5511987654321", "SAIR")
    # sem a chave da conta salva: o aviso do app do cliente é recusado, como antes
    assert aviso_meta(client, sair, segredo=CHAVE_APP_CLIENTE).status_code == 401
    assert sql(dono, "select count(*) from descadastros") == [(0,)]
    client.patch(f"{API}/integracoes/whatsapp", headers=admin["h"], json={"app_secret": CHAVE_APP_CLIENTE})
    assert aviso_meta(client, sair, segredo=OUTRA_CHAVE).status_code == 401  # outra chave: recusado
    assert aviso_meta(client, sair, segredo=CHAVE_APP_CLIENTE).status_code == 200
    assert sql(dono, "select telefone, origem from descadastros") == [("5511987654321", "whatsapp")]
    assert meta.mensagens[-1]["text"]["body"].startswith("Pronto!")
    assert ver(client, admin["h"])["ultimo_aviso_em"] is not None
    # sem assinatura, com assinatura sem "sha256=" ou sem número no aviso: recusado
    assert client.post(f"{API}/publico/whatsapp/webhook", json=sair).status_code == 401
    assert client.post(f"{API}/publico/whatsapp/webhook", json=sair,
                       headers={"X-Hub-Signature-256": "md5=abc"}).status_code == 401
    assert aviso_meta(client, {"object": "whatsapp_business_account", "entry": []},
                      segredo=CHAVE_APP_CLIENTE).status_code == 401


def test_um_app_nao_fala_pelo_numero_de_outra_conta(client, admin, meta, dono, monkeypatch):
    """O aviso assinado pela chave da conta A só processa os números da A: a mudança de um número da B, no mesmo
    aviso, é ignorada. Assinado pela chave da plataforma, vale para todos."""
    monkeypatch.setattr(config(), "WHATSAPP_APP_SECRET", APP_SECRET)
    assert conectar_whatsapp(client, admin["h"], app_secret=CHAVE_APP_CLIENTE).status_code == 200
    beta = conta_pronta(client, "bia@beta.com.br", empresa="Beta")
    sql(dono, "update contas set situacao = 'cortesia' where id = :c", c=beta["conta"]["id"])
    criar_contato(client, beta["h"], nome="Carla", email=None, telefone="11912345678")
    meta.chave_do_app = OUTRA_CHAVE
    assert conectar_whatsapp(client, beta["h"], pnid="5555555555", app_secret=OUTRA_CHAVE).status_code == 200
    a = aviso_mensagem("5511987654321", "SAIR")
    b = aviso_mensagem("5511912345678", "SAIR", pnid="5555555555")
    misturado = {**a, "entry": a["entry"] + b["entry"]}
    assert aviso_meta(client, misturado, segredo=CHAVE_APP_CLIENTE).status_code == 200
    assert sql(dono, "select telefone from descadastros") == [("5511987654321",)]  # só o da Alfa
    assert aviso_meta(client, misturado, segredo=APP_SECRET).status_code == 200  # plataforma: os dois
    assert sorted(sql(dono, "select telefone from descadastros")) == [("5511912345678",), ("5511987654321",)]


def test_aviso_grande_demais(client, admin, meta):
    assert conectar_whatsapp(client, admin["h"], app_secret=CHAVE_APP_CLIENTE).status_code == 200
    r = client.post(f"{API}/publico/whatsapp/webhook", content=b"{" + b" " * 1_000_001 + b"}",
                    headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=" + "0" * 64})
    assert r.status_code == 413
