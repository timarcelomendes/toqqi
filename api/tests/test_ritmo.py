"""As linhas dos clientes, a história de um cliente, o toque por conta própria e os segundos de desfazer
(docs/api-ritmo.md)."""
from datetime import timedelta

import pytest
from test_decisoes_compras import PAROU, REGULAR, cliente, conta, notas, resumo, rodar  # noqa: F401
from util import API, conta_pronta, emails_para, fixar_relogio, membro, responder_convite, segunda, sql

from toqqi import tarefas
from toqqi.core import relogio
from toqqi.modulos.decisoes import execucao

FOLGA = 20


@pytest.fixture(autouse=True)
def sem_espera(monkeypatch):
    """Os segundos de desfazer não param o teste: com o relógio fixo, o toque espera a tarefa."""
    async def dormir(_s):
        return None

    monkeypatch.setattr(execucao.asyncio, "sleep", dormir)


def ver(client, h, caminho: str, situacao: int = 200):
    r = client.get(f"{API}{caminho}", headers=h)
    assert r.status_code == situacao, r.text
    return r.json()


def linha(client, h, nome: str) -> dict:
    return next(c for c in ver(client, h, "/ritmo")["clientes"] if c["nome"] == nome)


def toque(client, h, c: dict, **corpo):
    return client.post(f"{API}/ritmo/clientes/{c['empresa']['id']}/toque", headers=h,
                       json={"contato_id": c["contato"]["id"], **corpo})


@pytest.fixture
def carteira(client, conta, dono):  # noqa: F811
    quem = {n: cliente(client, conta, n) for n in ("Regular", "Parou", "Caiu", "Novo", "Sumiu", "Nunca")}
    dias = {"Regular": REGULAR, "Parou": PAROU, "Caiu": range(31, 210, 6), "Novo": (3, 13, 23),
            "Sumiu": range(130, 210, 9)}
    for nome, d in dias.items():
        notas(dono, conta["id"], quem[nome]["empresa"]["id"], d)
    notas(dono, conta["id"], quem["Caiu"]["empresa"]["id"], (4, 10), 300)
    return quem


def test_a_linha_de_cada_um(client, conta, carteira):  # noqa: F811
    r = ver(client, conta["h"], "/ritmo")
    assert (r["hoje"], r["dias"], r["motivo"], r["total"]) == (f"{segunda(10):%Y-%m-%d}", 120, None, 6)
    por = {c["nome"]: c for c in r["clientes"]}
    assert {n: c["situacao"] for n, c in por.items()} == {"Regular": "no_ritmo", "Parou": "parou", "Caiu": "caiu",
                                                          "Novo": "novo"}
    assert r["situacoes"] == {"no_ritmo": 1, "parou": 1, "caiu": 1, "novo": 1, "sumiu": 1, "sem_compras": 1}
    c = por["Regular"]
    assert (c["passo"], c["por_compra"], c["proxima"]) == (10, 1000.0, 9)
    assert c["compras"][:2] == [[1, 1000.0], [11, 1000.0]] and c["compras"][-1][0] <= 120
    assert c["responsavel"]["nome"] == "Rita Gomes" and c["toques"] == [] and c["marcado"] is None
    assert (por["Parou"]["proxima"], por["Parou"]["passo"], por["Parou"]["por_mes"]) == (None, 10, 2833.0)
    assert por["Caiu"]["por_compra"] == 1000.0 and por["Caiu"]["proxima"] == 2
    assert por["Novo"]["por_mes"] is None
    # quem saiu do ritmo vem antes; em cada parte, quem mais compra primeiro
    assert [c["nome"] for c in r["clientes"]] == ["Caiu", "Parou", "Regular", "Novo"]


def test_sem_notas_a_linha_e_feita_de_respostas(client, conta, dono):  # noqa: F811
    c = cliente(client, conta, "Mercado")
    cliente(client, conta, "Armazém")
    # antes da primeira resposta, a foto já tem todo mundo
    assert [(x["nome"], x["situacao"], x["respostas"]) for x in ver(client, conta["h"], "/ritmo")["clientes"]] == [
        ("Armazém", "sem_compras", []), ("Mercado", "sem_compras", [])]
    responder_convite(client, conta["h"], c["contato"]["id"], 4, "Atrasou")
    sql(dono, "update respostas set criada_em = :em", em=relogio.agora() - timedelta(days=3))
    r = ver(client, conta["h"], "/ritmo")
    assert r["motivo"] == "sem_notas" and r["notas_ate"] is None
    assert [(x["nome"], x["situacao"], x["respostas"]) for x in r["clientes"]] == [
        ("Mercado", "sem_compras", [[3, 4, "nps"]]), ("Armazém", "sem_compras", [])]
    f = ver(client, conta["h"], f"/ritmo/clientes/{c['empresa']['id']}")["historia"]
    assert [(x["tipo"], x["dia"], x["nota"], x["texto"], x["quem"]) for x in f] == [
        ("resposta", 3, 4, "Atrasou", "Paula Lima")]


def test_hoje_sabe_como_anda_a_pesquisa(client, conta, dono, monkeypatch):  # noqa: F811
    """O que a tela Hoje diz quando não há toque para dar: a pesquisa está desligada, no ar ou à espera de resposta."""
    pesquisa = lambda h=conta["h"]: ver(client, h, "/ritmo")["pesquisa"]  # noqa: E731
    assert pesquisa() == {"estado": "desligado", "mandada": False, "respondida": False}
    mudar = lambda **c: client.put(f"{API}/envios/configuracao", headers=conta["h"], json=c)  # noqa: E731
    assert mudar(envios_ativos=True).status_code == 200
    assert pesquisa()["estado"] == "manual"
    assert mudar(envio_automatico=True).status_code == 200
    assert pesquisa()["estado"] == "ligado"
    c = cliente(client, conta, "Mercado")
    r = client.post(f"{API}/envios/disparar", headers=conta["h"], json={"contato_ids": [c["contato"]["id"]]})
    assert r.status_code in (200, 202), r.text
    sql(dono, "update envios set situacao = 'enviado' where conta_id = :c", c=conta["id"])
    assert pesquisa() == {"estado": "ligado", "mandada": True, "respondida": False}
    responder_convite(client, conta["h"], c["contato"]["id"], 9, "Ótimo")
    assert pesquisa()["respondida"] is True
    # quem não vê os envios não recebe esta parte
    sem = membro(client, conta["h"], "sem@x.com.br", "consulta")
    sql(dono, "delete from perfil_permissoes where permissao = 'envios.ver' and perfil = 'consulta'")
    assert pesquisa(sem["h"]) is None


def test_notas_paradas_nao_acusam_ninguem(client, conta, dono):  # noqa: F811
    c = cliente(client, conta, "Atacado Norte")
    notas(dono, conta["id"], c["empresa"]["id"], PAROU)
    r = ver(client, conta["h"], "/ritmo")
    assert r["motivo"] == "notas_paradas"
    assert [(x["situacao"], x["proxima"]) for x in r["clientes"]] == [("indefinido", None)]
    h = ver(client, conta["h"], f"/ritmo/clientes/{c['empresa']['id']}")
    assert h["cliente"]["situacao"] == "indefinido" and h["prontos"][0]["tipo"] == "toque"


def test_cada_conta_ve_a_sua(client, conta, carteira):  # noqa: F811
    outra = conta_pronta(client, "bia@beta.com.br", empresa="Beta")
    assert ver(client, outra["h"], "/ritmo")["clientes"] == []
    i = carteira["Regular"]["empresa"]["id"]
    ver(client, outra["h"], f"/ritmo/clientes/{i}", 404)
    assert toque(client, outra["h"], carteira["Regular"]).status_code == 404
    assert ver(client, outra["h"], "/ritmo/clientes?busca=Regular")["clientes"] == []
    assert ver(client, outra["h"], "/ritmo/vozes")["total"] == 0


def test_todos_os_clientes_quem_pede_um_toque_primeiro(client, conta, carteira):  # noqa: F811
    rodar()
    r = ver(client, conta["h"], "/ritmo/clientes")
    assert (r["total"], r["mais"]) == (6, False)
    assert [(c["nome"], c["pede"] and c["pede"]["sinal"]) for c in r["clientes"]] == [
        ("Caiu", "caiu"), ("Parou", "parou"), ("Regular", None), ("Novo", None), ("Nunca", None), ("Sumiu", None)]
    c = r["clientes"][2]
    assert (c["situacao"], c["proxima"], c["por_mes"], c["nota"], c["atual"]) == ("no_ritmo", 9, 3000.0, None, True)
    # quem não decide não sabe quem pede um toque
    m = membro(client, conta["h"], "leo@alfa.com.br", "consulta")
    assert {c["pede"] for c in ver(client, m["h"], "/ritmo/clientes")["clientes"]} == {None}


def test_procurar_pelo_nome_ou_pelo_contato(client, conta, carteira):  # noqa: F811
    ipe = cliente(client, conta, "Restaurante Ipê")

    def achar(busca):
        return ver(client, conta["h"], f"/ritmo/clientes?busca={busca}")["clientes"]
    assert [(c["nome"], c["contato"]) for c in achar("regu")] == [("Regular", None)]
    assert [c["nome"] for c in achar("IPE")] == ["Restaurante Ipê"]
    r = achar("paula")
    assert len(r) == 7 and {c["contato"] for c in r} == {"Paula Lima"}
    # quem deixou de ser cliente só aparece na busca, no fim
    r = client.post(f"{API}/empresas/{ipe['empresa']['id']}/perda", headers=conta["h"], json={"motivo_perda": "preco"})
    assert r.status_code < 300, r.text
    assert "Restaurante Ipê" not in [c["nome"] for c in ver(client, conta["h"], "/ritmo/clientes")["clientes"]]
    assert [(c["nome"], c["atual"]) for c in achar("paula")][-1] == ("Restaurante Ipê", False)


def test_o_que_eles_disseram(client, conta, dono):  # noqa: F811
    c = cliente(client, conta, "Mercado")
    for nota, texto in ((10, "Tudo certo"), (8, ""), (3, "A entrega atrasou de novo")):
        responder_convite(client, conta["h"], c["contato"]["id"], nota, texto)
    r = ver(client, conta["h"], "/ritmo/vozes")
    assert (r["total"], r["humores"], r["nps"]) == (3, {"feliz": 1, "neutro": 1, "triste": 1}, 0)
    assert [t["chave"] for t in r["temas"]] == ["prazo_entrega"] and r["temas"][0]["vezes"] == 1
    # só quem escreveu, do mais novo ao mais antigo
    assert [(v["texto"], v["nota"], v["quem"], v["empresa"]["nome"]) for v in r["vozes"]] == [
        ("A entrega atrasou de novo", 3, "Paula Lima", "Mercado"), ("Tudo certo", 10, "Paula Lima", "Mercado")]
    t = ver(client, conta["h"], "/ritmo/vozes?humor=triste&tema=prazo_entrega")
    assert t["humores"] == r["humores"] and [v["nota"] for v in t["vozes"]] == [3]
    assert ver(client, conta["h"], "/ritmo/vozes?humor=feliz&tema=prazo_entrega")["vozes"] == []
    # a nota baixa conta entre os tristes da carteira, por 45 dias
    sql(dono, "delete from decisoes")
    assert ver(client, conta["h"], "/ritmo")["tristes"] == {"total": 1, "nome": "Mercado"}
    sql(dono, "update respostas set criada_em = :em", em=relogio.agora() - timedelta(days=50))
    assert ver(client, conta["h"], "/ritmo")["tristes"] == {"total": 0, "nome": None}


def test_a_pesquisa_como_o_cliente_ve(client, conta, dono):  # noqa: F811
    r = ver(client, conta["h"], "/ritmo/pesquisa")
    assert r["pergunta"]["texto"].startswith("Em uma escala de 0 a 10, quanto você recomendaria a ")
    assert "{" not in r["pergunta"]["texto"] and r["pergunta"]["tipo_nota"] == "nps"
    assert r["regra"] == {"intervalo_dias": 90, "canal": "email", "lembretes": 3}
    assert (r["tem_whatsapp"], r["pode_mudar"], r["respostas"]["percentual"]) == (False, True, None)
    assert r["estado"] == "desligado" and r["falta"]["mensagem"].startswith("Os envios estão desligados")
    # a regra muda pela mesma rota das configurações, um campo por vez
    corpo = {"envios_ativos": True, "envio_automatico": True, "lembretes": 1}
    assert client.put(f"{API}/envios/configuracao", headers=conta["h"], json=corpo).status_code == 200
    c = cliente(client, conta, "Mercado")
    sql(dono, "update contatos set proximo_envio = current_date where id = :i", i=c["contato"]["id"])
    r = ver(client, conta["h"], "/ritmo/pesquisa")
    assert (r["estado"], r["falta"], r["regra"]["lembretes"]) == ("ligado", None, 1)
    assert r["sai"] == {"em": 0, "pesquisas": 1, "lembretes": 0}
    m = membro(client, conta["h"], "leo@alfa.com.br", "consulta")
    assert ver(client, m["h"], "/ritmo/pesquisa")["pode_mudar"] is False


def test_quem_so_consulta_ve_a_linha_mas_nao_da_o_toque(client, conta, carteira):  # noqa: F811
    m = membro(client, conta["h"], "leo@alfa.com.br", "consulta")
    i = carteira["Regular"]["empresa"]["id"]
    assert ver(client, m["h"], f"/ritmo/clientes/{i}")["prontos"] == []
    assert toque(client, m["h"], carteira["Regular"]).status_code == 403


# ---- os segundos de desfazer ----------------------------------------------------------------------------------------

def aceitar(client, h, d, **corpo) -> dict:
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h, json=corpo)
    assert r.status_code == 200, r.text
    return r.json()


def desfazer(client, h, d, situacao: int = 200) -> dict:
    r = client.post(f"{API}/decisoes/{d['id']}/desfazer", headers=h)
    assert r.status_code == situacao, r.text
    return r.json()


def test_o_toque_de_agora_espera_uns_segundos(client, conta, carteira, monkeypatch):  # noqa: F811
    rodar()
    h = conta["h"]
    r = resumo(client, h)
    assert r["pendentes"] == 2 and len(ver(client, h, "/decisoes/resumo?quantas=1")["proximas"]) == 1
    d = r["proximas"][0]
    a = aceitar(client, h, d, folga=FOLGA)
    assert (a["situacao"], a["pode_desfazer"]) == ("aceita", True) and a["link_whatsapp"].startswith("https://wa.me/55")
    assert ver(client, h, "/ritmo")["clientes"][0]["marcado"] == 0
    assert desfazer(client, h, d)["situacao"] == "pendente"
    aceitar(client, h, d, folga=FOLGA)
    assert not emails_para("rita@alfa.com.br")
    fixar_relogio(monkeypatch, segunda(10) + timedelta(seconds=FOLGA + 1))
    assert execucao.executar_uma(conta["id"], d["id"], "ana@alfa.com.br") is True
    assert ver(client, h, f"/decisoes/{d['id']}")["situacao"] == "executada"
    assert len(emails_para("rita@alfa.com.br")) == 1
    desfazer(client, h, d, 409)
    assert execucao.executar_uma(conta["id"], d["id"]) is False


def test_a_tarefa_executa_se_o_processo_cair(client, conta, carteira, monkeypatch):  # noqa: F811
    rodar()
    d = resumo(client, conta["h"])["proximas"][0]
    aceitar(client, conta["h"], d, folga=FOLGA)
    fixar_relogio(monkeypatch, segunda(10) + timedelta(minutes=30))
    assert tarefas.executar("decisoes")["decisoes"]["agendadas"] == 1
    assert ver(client, conta["h"], f"/decisoes/{d['id']}")["situacao"] == "executada"


def test_o_que_impede_aparece_na_hora(client, conta, carteira, dono):  # noqa: F811
    rodar()
    d = resumo(client, conta["h"])["proximas"][0]
    sql(dono, "update contatos set recebe_pesquisas = false where id = :i", i=d["contato"]["id"])
    a = aceitar(client, conta["h"], d, folga=FOLGA)
    assert a["situacao"] == "falhou" and "saiu da lista" in a["erro"] and a["pode_desfazer"] is False


def test_desfazer_uma_recusa_de_agora(client, conta, carteira, monkeypatch):  # noqa: F811
    rodar()
    h = conta["h"]
    a, b = resumo(client, h)["proximas"]
    for d in (a, b):
        r = client.post(f"{API}/decisoes/{d['id']}/recusar", headers=h, json={"motivo": "eu_mesmo"})
        assert r.status_code == 200, r.text
    d = desfazer(client, h, a)
    assert (d["situacao"], d["motivo_recusa"], d["pode_aceitar"]) == ("pendente", None, True)
    fixar_relogio(monkeypatch, segunda(10) + timedelta(minutes=11))
    desfazer(client, h, b, 409)


# ---- o toque por conta própria --------------------------------------------------------------------------------------

def test_um_toque_em_quem_esta_no_ritmo(client, conta, carteira, monkeypatch, dono):  # noqa: F811
    h, c = conta["h"], carteira["Regular"]
    i = c["empresa"]["id"]
    antes = ver(client, h, f"/ritmo/clientes/{i}")
    assert antes["decisao"] is None and antes["cliente"]["compras"][-1][0] > 120
    p = antes["prontos"][0]
    assert (p["id"], p["tipo"], p["canal"], p["valor_em_jogo"]) == (None, "toque", "whatsapp", None)
    assert p["pode_aceitar"] is True
    assert p["texto"].startswith("Olá, Paula! Aqui é Rita, da Alfa Distribuidora. Passei para saber")
    assert set(p["mensagens"]) == {"whatsapp", "email", "ligacao"}
    r = toque(client, h, c, folga=FOLGA, texto="Olá, Paula! Chegou o produto que você pediu.")
    assert r.status_code == 201, r.text
    d = r.json()
    assert (d["situacao"], d["tipo_rotulo"], d["pode_desfazer"]) == ("aceita", "Toque por conta própria", True)
    assert toque(client, h, c).status_code == 409  # já tem um a caminho
    # desfeito: não vira uma decisão do Toqqi esperando aceite
    assert desfazer(client, h, d)["situacao"] == "desfeita"
    assert sql(dono, "select count(*) from decisoes where tipo = 'toque'") == [(0,)]
    d = toque(client, h, c).json()
    assert d["situacao"] == "executada" and linha(client, h, "Regular")["toques"] == [0]
    depois = ver(client, h, f"/ritmo/clientes/{i}")
    assert [(x["tipo"], x["quem"], x["com"]) for x in depois["historia"]] == [("toque", "Rita Gomes", "Paula Lima")]
    # quem acabou de receber mensagem, só por telefone
    assert depois["prontos"][0]["recente"] is True and set(depois["prontos"][0]["mensagens"]) == {"ligacao"}
    # não é decisão do Toqqi: fica fora do resultado, do Boletim e do que se mede
    fixar_relogio(monkeypatch, segunda(10) + timedelta(days=2))
    notas(dono, conta["id"], i, (1,))
    assert tarefas.executar("decisoes")["decisoes"]["resultados"] == 0
    t = ver(client, h, "/decisoes/resultado")
    assert (t["executadas"], t["medindo"], t["clientes"]) == (0, 0, 0)
    assert ver(client, h, "/decisoes/boletim")["executadas"] == 0


def test_um_toque_em_quem_parou_e_medido(client, conta, carteira, monkeypatch, dono):  # noqa: F811
    """Sem decisão na fila, o toque do gestor em quem parou de comprar vira a mesma decisão que o Toqqi tomaria."""
    h, c = conta["h"], carteira["Parou"]
    p = ver(client, h, f"/ritmo/clientes/{c['empresa']['id']}")["prontos"][0]
    assert (p["tipo"], p["valor_em_jogo"], p["dados"]["dias"]) == ("queda_compras", 2833.0, 40)
    assert toque(client, h, c, canal="ligacao").json()["situacao"] == "executada"
    fixar_relogio(monkeypatch, segunda(10) + timedelta(days=3))
    notas(dono, conta["id"], c["empresa"]["id"], (1,))
    assert tarefas.executar("decisoes")["decisoes"]["resultados"] == 1
    t = ver(client, h, "/decisoes/resultado")
    assert (t["clientes"], t["valor"]) == (1, 2833.0)
    h1 = ver(client, h, f"/ritmo/clientes/{c['empresa']['id']}")["historia"][0]
    assert (h1["voltou"], h1["voltou_em"], h1["dia"]) == (True, 2, 3)


def test_quem_espera_mostra_o_toque_que_espera(client, conta, carteira):  # noqa: F811
    rodar()
    h, c = conta["h"], carteira["Parou"]
    r = ver(client, h, f"/ritmo/clientes/{c['empresa']['id']}")
    assert r["prontos"] == [] and r["decisao"]["tipo"] == "queda_compras" and r["decisao"]["grafico"]
    r = toque(client, h, c)
    assert (r.status_code, r.json()["erro"]["codigo"]) == (409, "ja_espera")


def test_sem_telefone_nem_email_nao_ha_toque(client, conta, carteira, dono):  # noqa: F811
    c = carteira["Regular"]
    sql(dono, "update contatos set recebe_pesquisas = false, telefone = null where id = :i", i=c["contato"]["id"])
    assert ver(client, conta["h"], f"/ritmo/clientes/{c['empresa']['id']}")["prontos"] == []
    assert toque(client, conta["h"], c).status_code == 422
