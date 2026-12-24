"""Conta de demonstração (0039, docs/api-demonstracao.md): só superadmin entra, a empresa inventada conta a história
certa em qualquer dia do mês, nada sai de verdade e ela não aparece nos números da Plataforma."""
from datetime import datetime, timedelta

import pytest
from util import API, conta_pronta, emails_para, fixar_relogio, segunda, sql

from toqqi import tarefas
from toqqi.core import email, relogio


@pytest.fixture
def root(client, monkeypatch):
    fixar_relogio(monkeypatch, segunda(10))
    return conta_pronta(client, "root@toqqi.com", empresa="Toqqi")


def entrar(client, root) -> dict:
    r = client.post(f"{API}/plataforma/demonstracao/entrar", headers=root["h"])
    assert r.status_code == 200, r.text
    return {**r.json(), "h": {"Authorization": f"Bearer {r.json()['token']}"}}


def ver(client, h, caminho: str):
    r = client.get(f"{API}{caminho}", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def test_so_superadmin(client):
    alfa = conta_pronta(client, "ana@alfa.com.br", empresa="Alfa")
    for acao in ("entrar", "recomecar"):
        assert client.post(f"{API}/plataforma/demonstracao/{acao}", headers=alfa["h"]).status_code == 403


@pytest.mark.parametrize("dia", ["2027-01-01", "2027-01-05", "2027-02-14", "2027-03-31"])
def test_a_historia_fecha_em_qualquer_dia(client, root, dono, monkeypatch, dia):
    fixar_relogio(monkeypatch, datetime.fromisoformat(f"{dia}T09:30:00").replace(tzinfo=relogio.FUSO))
    d = entrar(client, root)
    assert d["conta"]["demonstracao"] is True and d["conta"]["nome"] == "Distribuidora Aurora"
    assert d["usuario"]["superadmin"] is False and d["usuario"]["aceite"]["pendente"] is False
    r = ver(client, d["h"], "/decisoes/resumo")
    assert r["pendentes"] == 4
    nomes = {x["empresa"]["nome"]: x["tipo"] for x in ver(client, d["h"], "/decisoes?situacao=pendente")["itens"]}
    assert nomes == {"Embalagens Meia Ponte": "retorno_detrator", "Pequi Marista": "queda_compras",
                     "Empório Goiás": "retorno_detrator", "Restaurante Ipê": "retorno_concluido"}
    ima = next(x for x in r["proximas"] if x["empresa"]["nome"] == "Empório Goiás")
    assert ima["dados"]["ima"] is True and ima["dados"]["quem"] == "João" and "Recebi o recado" in ima["texto"]
    assert r["proximas"][0]["empresa"]["nome"] == "Embalagens Meia Ponte"
    assert r["proximas"][0]["grafico"] and not any(x["escrevendo"] for x in r["proximas"])
    c = ver(client, d["h"], "/decisoes/ciclo")
    assert 55 <= c["ouvir"]["percentual"] <= 70
    assert c["entender"]["motivos"][0]["chave"] == "prazo_entrega"
    assert [m["nps"] for m in c["nps"]] == [24, 22, 27, 31, 35, 38]
    t = ver(client, d["h"], "/decisoes/resultado")
    assert (t["clientes"], t["valor"]) == (6, 18000.0)
    assert [m["valor"] for m in t["por_mes"]] == [2100.0, 4300.0, 7600.0, 10900.0, 13600.0, 18000.0]
    # no fim do mês, a conversa do mês passado já tem 60 dias e também entra na conta
    com = t["comparacao"]["com"]
    assert com["total"] in (6, 7) and com["voltaram"] == com["total"] - 2
    assert t["comparacao"]["sem"] == {"total": 5, "voltaram": 1}
    # o panorama conta as mesmas voltas (mais as indicações), nunca mais do que o Resultado
    p = ver(client, d["h"], "/crescimento/panorama?periodo=90d")
    assert 0 < p["receita"]["recuperada"] <= t["valor"], p["receita"]
    # as linhas da tela Hoje: quem parou, os dois que compram menos, e os outros no ritmo (ou acabando de voltar)
    r = ver(client, d["h"], "/ritmo")
    assert (r["total"], r["motivo"], len(r["clientes"])) == (20, None, 20)
    fora = {c["nome"]: c["situacao"] for c in r["clientes"] if c["situacao"] not in ("no_ritmo", "voltou")}
    assert fora == {"Pequi Marista": "parou", "Empório Goiás": "caiu", "Embalagens Meia Ponte": "caiu"}
    assert r["situacoes"].get("voltou", 0) <= 1 and all(c["passo"] and len(c["compras"]) > 5 for c in r["clientes"])
    i = next(c["id"] for c in r["clientes"] if c["nome"] == "Embalagens Meia Ponte")
    h = ver(client, d["h"], f"/ritmo/clientes/{i}")
    # a notícia do aumento passado entra onde caiu, conforme o dia do mês
    assert [(x["tipo"], x.get("grupo")) for x in h["historia"] if x["tipo"] != "noticia"] == [
        ("resposta", "detrator"), ("toque", None), ("resposta", "neutro"), ("resposta", "promotor")]
    por = {x["tipo"]: x for x in h["historia"]}
    assert por["toque"]["resolucao"] == "Carla combinou entrega fixa às terças."
    assert por["noticia"]["frase"].startswith("O preço sobe 4% a partir de ")
    assert h["decisao"]["tipo"] == "retorno_detrator" and h["pesquisa_em"]
    # as outras telas simples
    r = ver(client, d["h"], "/ritmo/clientes")
    assert r["total"] == 20 and {c["nome"] for c in r["clientes"][:4]} == set(nomes) and not r["clientes"][4]["pede"]
    r = ver(client, d["h"], "/ritmo/vozes")
    assert r["temas"][0]["chave"] == "prazo_entrega" and r["humores"]["feliz"] > r["humores"]["triste"] > 0
    r = ver(client, d["h"], "/ritmo/pontes")
    assert {p["nome"]: (p["so"], len(p["com_ponte"])) for p in r["pessoas"]} == {
        "Carla Mendonça": ({"clientes": 6, "por_mes": 61800.0}, 1),
        "Felipe Araújo": ({"clientes": 6, "por_mes": 60100.0}, 1),
        "Ana Beatriz Rocha": ({"clientes": 5, "por_mes": 28100.0}, 1)}
    r = client.post(f"{API}/conversas/ensaio", headers=d["h"], json={
        "tipo": "preco", "percentual": 6, "a_partir": f"{relogio.hoje() + timedelta(days=20)}"}).json()
    grupos = {g: sum(c["por_mes"] for c in r["clientes"] if c["grupo"] == g) for g in ("avisar", "ligar", "esperar")}
    assert grupos["ligar"] == 68200 and sum(grupos.values()) == 158900
    # quem espera um toque e quem ainda está sendo atendido
    esperam = {c["nome"]: c["motivo"] for c in r["clientes"] if c["grupo"] == "esperar"}
    assert set(nomes) < set(esperam) and [m for n, m in esperam.items() if n not in nomes] == ["aberto"]
    (antes,) = ver(client, d["h"], "/conversas")["conversas"]
    assert antes["soma"]["contado"] == 20 and not antes["aberta"]
    assert antes["depois"] == {"comprou": 20, "cedo": 0, "parou": 0, "a_mais": 6356.0}
    r = ver(client, d["h"], "/imas")
    assert len(r["clientes"]) == 20 and all(c["codigo"] for c in r["clientes"])
    assert sum(c["toques"] for c in r["clientes"]) == 7
    r = ver(client, d["h"], "/ritmo/pesquisa")
    assert (r["estado"], r["pergunta"]["texto"]) == (
        "ligado", "De 0 a 10, quanto você recomendaria a Distribuidora Aurora?")
    assert r["sai"] and r["respostas"]["percentual"] == c["ouvir"]["percentual"]
    agora = relogio.agora().isoformat()
    for tabela, coluna in (("respostas", "criada_em"), ("notas_fiscais", "emitida_em"), ("envios", "enviado_em"),
                           ("acoes", "concluida_em"), ("decisoes", "executada_em")):
        futuro = sql(dono, f"select count(*) from {tabela} where {coluna} > cast(:a as timestamptz)", a=agora)
        assert futuro == [(0,)], tabela


def test_nada_sai_de_verdade(client, root, dono, monkeypatch):
    d = entrar(client, root)
    x = ver(client, d["h"], "/decisoes/resumo")["proximas"][0]
    antes = len(email.caixa_memoria)
    r = client.post(f"{API}/decisoes/{x['id']}/aceitar", headers=d["h"], json={})
    assert r.status_code == 200 and r.json()["situacao"] == "executada"
    monkeypatch.setattr(email, "provedor", lambda: pytest.fail("a demonstração chamou o provedor de e-mail"))
    fixar_relogio(monkeypatch, segunda(10) + timedelta(days=1))
    r = tarefas.executar("tudo")
    assert not [k for k, v in r.items() if tarefas.falhou(v)], r
    assert len(email.caixa_memoria) == antes and not emails_para("carla@aurora.example")
    assert sql(dono, "select count(*) from emails_enviados where situacao = 'falhou'") == [(0,)]


def test_mesmo_dia_guarda_o_que_foi_feito_outro_dia_refaz(client, root, dono, monkeypatch):
    d = entrar(client, root)
    x = ver(client, d["h"], "/decisoes/resumo")["proximas"][0]
    client.post(f"{API}/decisoes/{x['id']}/aceitar", headers=d["h"], json={})
    assert entrar(client, root)["conta"]["id"] == d["conta"]["id"]
    assert ver(client, d["h"], "/decisoes/resumo")["pendentes"] == 3
    assert client.post(f"{API}/plataforma/demonstracao/recomecar", headers=root["h"]).status_code == 204
    assert client.get(f"{API}/eu", headers=d["h"]).status_code == 401  # a sessão antiga caiu com a conta
    novo = entrar(client, root)
    assert ver(client, novo["h"], "/decisoes/resumo")["pendentes"] == 4
    fixar_relogio(monkeypatch, segunda(10) + timedelta(days=1))
    assert entrar(client, root)["conta"]["id"] != novo["conta"]["id"]
    assert sql(dono, "select count(*) from contas where demonstracao") == [(1,)]
    assert ver(client, root["h"], "/eu")["conta"]["nome"] == "Toqqi"  # a sessão de quem abriu segue


def test_fora_dos_numeros_da_plataforma(client, root):
    antes = ver(client, root["h"], "/plataforma/visao")["totais"]
    d = entrar(client, root)
    assert ver(client, root["h"], "/plataforma/visao")["totais"] == antes
    conta = next(c for c in ver(client, root["h"], "/plataforma/contas") if c["id"] == d["conta"]["id"])
    assert conta["demonstracao"] is True and conta["risco"] is None
