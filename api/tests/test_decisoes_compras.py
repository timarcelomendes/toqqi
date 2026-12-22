"""Decisões pelas compras (0038, docs/api-decisoes.md §10 e §11): quem parou ou caiu nas notas fiscais, o que nunca pode
virar decisão (integração parada, queda geral), o gráfico, trocar quem fala e quando, desfazer, o ciclo e o
resultado."""
from datetime import timedelta

import pytest
from util import (
    API,
    conta_pronta,
    criar_contato,
    criar_empresa,
    criar_responsavel,
    emails_para,
    fixar_relogio,
    membro,
    responder_convite,
    segunda,
    sql,
)

from toqqi import tarefas
from toqqi.core import relogio

_n = iter(range(1, 10**6))


@pytest.fixture
def conta(client, monkeypatch):
    fixar_relogio(monkeypatch, segunda(10))
    d = conta_pronta(client, "ana@alfa.com.br", empresa="Alfa Distribuidora")
    h = d["h"]
    return {"h": h, "id": d["conta"]["id"], "rita": criar_responsavel(client, h, "Rita Gomes",
                                                                    email="rita@alfa.com.br"),
            "felipe": criar_responsavel(client, h, "Felipe Reis", email="felipe@alfa.com.br")}


def notas(dono, conta_id: int, empresa_id: int, dias, valor: float = 1000) -> None:
    for d in dias:
        sql(dono, "INSERT INTO notas_fiscais "
                  "(conta_id, provedor, chave, cliente_externo, empresa_id, valor, emitida_em) "
                "VALUES (:c, 'bling', :k, 'bling:1', :e, :v, :em)", c=conta_id, k=f"nfe:{next(_n)}", e=empresa_id,
            v=valor, em=relogio.agora() - timedelta(days=d))


def cliente(client, conta, nome: str, **contato) -> dict:
    e = criar_empresa(client, conta["h"], nome, responsavel_id=conta["rita"]["id"])
    c = criar_contato(client, conta["h"], nome="Paula Lima", empresa_id=e["id"],
                      **{"email": f"paula{e['id']}@x.com.br", "telefone": f"1198888{e['id']:04d}", **contato})
    return {"empresa": e, "contato": c}


REGULAR = range(1, 210, 10)
PAROU = range(40, 210, 10)


def rodar() -> dict:
    r = tarefas.executar("decisoes")["decisoes"]
    assert not any(isinstance(v, dict) and set(v) == {"erro"} for v in r.values()), r
    return r


def resumo(client, h) -> dict:
    r = client.get(f"{API}/decisoes/resumo", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def aceitar(client, h, d, **corpo):
    return client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h, json=corpo)


@pytest.fixture
def parou(client, conta, dono):
    a, b = cliente(client, conta, "Atacado Norte"), cliente(client, conta, "Padaria Sol")
    notas(dono, conta["id"], a["empresa"]["id"], PAROU)
    notas(dono, conta["id"], b["empresa"]["id"], REGULAR)
    rodar()
    return a


def test_quem_parou_vira_decisao_com_valor_e_grafico(client, conta, parou):
    r = resumo(client, conta["h"])
    assert r["pendentes"] == 1
    d = r["proximas"][0]
    assert (d["tipo"], d["canal"], d["acao_id"], d["valor_em_jogo"]) == ("queda_compras", "whatsapp", None, 2833.0)
    assert d["manchete"] == "Atacado Norte não compra há 40 dias."
    assert "o costume é comprar a cada 10 dias, cerca de R$ 2.833 por mês" in d["porque"]
    assert d["texto"].startswith("Olá, Paula! Aqui é Rita, da Alfa Distribuidora. Senti falta")
    assert set(d["mensagens"]) == {"whatsapp", "email", "ligacao"}
    assert d["mensagens"]["whatsapp"]["original"] == d["texto"]
    assert "{" not in str([list(m.values()) for m in d["mensagens"].values()])
    g = d["grafico"]
    assert g["meses"][-1]["valor"] == 0 or g["ate"].endswith("31")
    assert g["normal"] > 0 and 0 <= g["normal_ate_hoje"] <= g["normal"]
    assert [p["nome"] for p in r["responsaveis"]] == ["Felipe Reis", "Rita Gomes"]


def test_le_uma_vez_por_dia_e_nao_repete_a_empresa(client, conta, parou, monkeypatch, dono):
    rodar()
    assert resumo(client, conta["h"])["pendentes"] == 1
    d = resumo(client, conta["h"])["proximas"][0]
    client.post(f"{API}/decisoes/{d['id']}/recusar", headers=conta["h"], json={"motivo": "eu_mesmo"})
    fixar_relogio(monkeypatch, segunda(10) + timedelta(days=2))
    assert rodar()["criadas"] == 0


def test_quem_so_diminuiu_e_o_valor_que_falta(client, conta, dono):
    a, b = cliente(client, conta, "Atacado Norte"), cliente(client, conta, "Padaria Sol")
    notas(dono, conta["id"], a["empresa"]["id"], range(31, 210, 6), 1000)
    notas(dono, conta["id"], a["empresa"]["id"], (4, 10), 500)
    notas(dono, conta["id"], b["empresa"]["id"], REGULAR)
    rodar()
    d = resumo(client, conta["h"])["proximas"][0]
    assert d["manchete"] == "Atacado Norte está comprando 80% menos."
    assert d["valor_em_jogo"] == 4000.0
    # continuar comprando pouco não é "voltou"; chegar a 80% do normal é
    assert aceitar(client, conta["h"], d).status_code == 200
    from toqqi.core.db import em_conta
    from toqqi.modulos.decisoes.compras import voltou_ao_normal
    agora = relogio.agora()
    notas(dono, conta["id"], a["empresa"]["id"], (-5,), 900)
    with em_conta(conta["id"]) as s:
        assert voltou_ao_normal(s, a["empresa"]["id"], agora, agora + timedelta(days=60), 5000) is None
    notas(dono, conta["id"], a["empresa"]["id"], (-12,), 3200)
    with em_conta(conta["id"]) as s:
        assert voltou_ao_normal(s, a["empresa"]["id"], agora, agora + timedelta(days=60), 5000) is not None


def test_integracao_parada_nao_acusa_ninguem(client, conta, dono):
    a = cliente(client, conta, "Atacado Norte")
    notas(dono, conta["id"], a["empresa"]["id"], PAROU)
    rodar()
    assert resumo(client, conta["h"])["pendentes"] == 0
    r = client.get(f"{API}/decisoes/achados", headers=conta["h"]).json()
    assert (r["motivo"], r["clientes"], r["valor"]) == ("notas_paradas", 0, 0)


def test_queda_geral_nao_acusa_ninguem(client, conta, dono):
    for i in range(6):
        c = cliente(client, conta, f"Cliente {i}")
        notas(dono, conta["id"], c["empresa"]["id"], REGULAR if i == 0 else PAROU)
    r = client.get(f"{API}/decisoes/achados", headers=conta["h"]).json()
    assert (r["motivo"], r["comparaveis"], r["clientes"]) == ("queda_geral", 6, 0)


def test_quem_ficou_de_fora(client, conta, dono):
    regular = cliente(client, conta, "Padaria Sol")
    notas(dono, conta["id"], regular["empresa"]["id"], REGULAR)
    esporadico = cliente(client, conta, "Compra a cada dois meses")
    notas(dono, conta["id"], esporadico["empresa"]["id"], (35, 95, 155))
    antigo = cliente(client, conta, "Parou faz tempo")
    notas(dono, conta["id"], antigo["empresa"]["id"], range(130, 210, 10))
    novo = cliente(client, conta, "Cliente novo")
    notas(dono, conta["id"], novo["empresa"]["id"], (40, 45))
    assert client.get(f"{API}/decisoes/achados", headers=conta["h"]).json()["clientes"] == 0


def test_achados_soma_o_que_esta_em_jogo(client, conta, parou):
    r = client.get(f"{API}/decisoes/achados", headers=conta["h"]).json()
    assert (r["empresas"], r["comparaveis"], r["clientes"], r["valor"], r["motivo"]) == (2, 2, 1, 2833.0, None)
    assert r["maiores"][0]["empresa"]["nome"] == "Atacado Norte"


def test_trocar_quem_fala_e_aceitar_na_hora(client, conta, parou):
    d = resumo(client, conta["h"])["proximas"][0]
    r = aceitar(client, conta["h"], d, responsavel_id=conta["felipe"]["id"])
    assert r.status_code == 200, r.text
    r = r.json()
    assert r["situacao"] == "executada" and r["ajustada"] and r["responsavel"]["nome"] == "Felipe Reis"
    assert "Aqui é Felipe" in r["texto"] and "Rita" not in r["texto"]
    assert r["titulo"].startswith("Felipe procura")
    assert emails_para("felipe@alfa.com.br") and not emails_para("rita@alfa.com.br")


def test_responsavel_de_outra_conta_nao_serve(client, conta, parou):
    outra = conta_pronta(client, "bia@beta.com.br", empresa="Beta")
    intruso = criar_responsavel(client, outra["h"], "Intruso")
    d = resumo(client, conta["h"])["proximas"][0]
    r = aceitar(client, conta["h"], d, responsavel_id=intruso["id"])
    assert r.status_code == 422 and "responsavel_id" in r.text
    assert client.post(f"{API}/decisoes/{d['id']}/desfazer", headers=outra["h"]).status_code == 404


def test_aceitar_para_amanha_desfazer_e_sair_na_hora(client, conta, parou, monkeypatch):
    d = resumo(client, conta["h"])["proximas"][0]
    r = aceitar(client, conta["h"], d, quando="amanha").json()
    assert (r["situacao"], r["pode_desfazer"]) == ("aceita", True)
    assert not emails_para("rita@alfa.com.br")
    r = client.post(f"{API}/decisoes/{d['id']}/desfazer", headers=conta["h"])
    assert r.status_code == 200 and r.json()["situacao"] == "pendente" and r.json()["decidida_por"] is None
    assert client.post(f"{API}/decisoes/{d['id']}/desfazer", headers=conta["h"]).status_code == 409
    aceitar(client, conta["h"], d, quando="amanha")
    fixar_relogio(monkeypatch, segunda(9, 1) + timedelta(days=1))
    assert client.post(f"{API}/decisoes/{d['id']}/desfazer", headers=conta["h"]).status_code == 409
    rodar()
    assert client.get(f"{API}/decisoes/{d['id']}", headers=conta["h"]).json()["situacao"] == "executada"
    assert emails_para("rita@alfa.com.br")


def test_ciclo_e_resultado(client, conta, parou, dono, monkeypatch):
    h = conta["h"]
    responder_convite(client, h, parou["contato"]["id"], 3, comentario="A entrega atrasou de novo")
    d = resumo(client, h)["proximas"][0]
    aceitar(client, h, d)
    c = client.get(f"{API}/decisoes/ciclo", headers=h).json()
    assert set(c["ouvir"]) == {"percentual", "responderam", "convidados"}
    assert c["entender"]["motivos"][0]["chave"] == "prazo_entrega"
    assert len(c["nps"]) == 6 and c["resultado"]["valor"] == 0
    notas(dono, conta["id"], parou["empresa"]["id"], (-3,))
    fixar_relogio(monkeypatch, segunda(10) + timedelta(days=4))
    rodar()
    r = client.get(f"{API}/decisoes/resultado", headers=h).json()
    assert (r["clientes"], r["valor"], r["tem_notas"], r["comparacao"]) == (1, 2833.0, True, None)
    assert r["voltaram"][0]["empresa"]["nome"] == "Atacado Norte"
    assert r["por_mes"][-1]["valor"] == 2833.0


def test_ciclo_mostra_so_o_que_a_pessoa_pode_ver(client, conta, parou):
    h = membro(client, conta["h"], "vera@alfa.com.br", "consulta")["h"]
    c = client.get(f"{API}/decisoes/ciclo", headers=h).json()
    assert c["resultado"] is None and c["agir"]["pendentes"] == 0
    assert client.get(f"{API}/decisoes/resultado", headers=h).status_code == 403
    assert client.get(f"{API}/decisoes/achados", headers=h).status_code == 403
