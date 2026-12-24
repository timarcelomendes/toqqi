"""O ímã de cada cliente: o código, a página sem login, o toque que chega na hora e o recado que se completa
(docs/api-imas.md)."""
from datetime import timedelta

import pytest
from test_decisoes_compras import cliente, conta  # noqa: F401
from test_ritmo import toque, ver
from util import (
    API,
    conta_pronta,
    criar_contato,
    criar_empresa,
    emails_para,
    fixar_relogio,
    formularios,
    ligar_envios,
    membro,
    segunda,
    sql,
)

from toqqi.core import relogio
from toqqi.core.config import config


@pytest.fixture(autouse=True)
def na_hora(monkeypatch):
    monkeypatch.setattr(config(), "TOQUE_NA_HORA", True)


@pytest.fixture
def ima(client, conta, dono):  # noqa: F811
    sql(dono, "update contas set ia_passos_acoes = false")  # a mensagem pronta, sem a IA
    c = cliente(client, conta, "Mercado Central")
    r = client.post(f"{API}/imas", headers=conta["h"], json={"empresas": [c["empresa"]["id"]]})
    assert r.status_code == 200, r.text
    c["codigo"] = r.json()["clientes"][0]["codigo"]
    return c


def tocar(client, codigo: str, cara: str = "triste", situacao: int = 201, **corpo) -> dict:
    r = client.post(f"{API}/publico/toque/{codigo}", json={"cara": cara, **corpo})
    assert r.status_code == situacao, r.text
    return r.json()


def pendentes(client, conta) -> list:  # noqa: F811
    return ver(client, conta["h"], "/decisoes/resumo")["proximas"]


def test_a_lista_e_os_codigos(client, conta, ima):  # noqa: F811
    outro = cliente(client, conta, "Atacado Norte")
    criar_empresa(client, conta["h"], "Sem contato")
    r = ver(client, conta["h"], "/imas")
    assert (r["conta"], r["sem_contato"]) == ("Alfa Distribuidora", 1)
    assert [(c["nome"], c["codigo"], c["quem"], c["toques"]) for c in r["clientes"]] == [
        ("Atacado Norte", None, "Rita", 0), ("Mercado Central", ima["codigo"], "Rita", 0)]
    assert len(ima["codigo"]) == 12
    # para todos: quem já tinha fica com o mesmo
    r = client.post(f"{API}/imas", headers=conta["h"], json={}).json()
    codigos = {c["nome"]: c["codigo"] for c in r["clientes"]}
    assert codigos["Mercado Central"] == ima["codigo"] and codigos["Atacado Norte"] not in (None, ima["codigo"])
    # o ímã sumiu: o código antigo para de valer
    novo = client.post(f"{API}/imas/{ima['empresa']['id']}/trocar", headers=conta["h"]).json()["codigo"]
    assert client.get(f"{API}/publico/toque/{ima['codigo']}").status_code == 404
    assert client.get(f"{API}/publico/toque/{novo}").status_code == 200
    assert outro


def test_a_pagina_so_diz_o_necessario(client, conta, ima, dono):  # noqa: F811
    r = client.get(f"{API}/publico/toque/{ima['codigo'].upper()}").json()
    assert r == {"conta": "Alfa Distribuidora", "logo_url": None, "cliente": "Mercado Central", "quem": "Rita",
                 "recebido_em": None, "mencao_toqqi": r["mencao_toqqi"]}
    for errado in ("aaaaaaaaaaaa", "curto", "com espaço aí", "%27or%271"):
        assert client.get(f"{API}/publico/toque/{errado}").status_code == 404
    sql(dono, "update empresas set ativa = false where id = :i", i=ima["empresa"]["id"])
    assert client.get(f"{API}/publico/toque/{ima['codigo']}").status_code == 404
    tocar(client, ima["codigo"], situacao=404)


def test_o_toque_chega_na_hora(client, conta, ima):  # noqa: F811
    ligar_envios(client, conta["h"])
    r = tocar(client, ima["codigo"], texto="Vieram duas caixas a menos.", nome="João")
    assert r == {"quem": "Rita", "junto": False}
    (d,) = pendentes(client, conta)
    assert d["manchete"] == "Mercado Central deu um toque." and d["dados"]["quem"] == "João"
    assert d["porque"].startswith("Encostou no ímã em ") and "Vieram duas caixas a menos" in d["porque"]
    assert d["texto"] == ("Olá, Paula! Aqui é Rita, da Alfa Distribuidora. Recebi o recado de vocês e quero entender o "
                          "que aconteceu para resolver. Podemos conversar agora?")
    assert "avaliação" not in str([list(m.values()) for m in d["mensagens"].values()])
    # quem cuida dele recebe o aviso; o cliente não recebe agradecimento de pesquisa nenhuma
    assert emails_para("rita@alfa.com.br")[0].assunto == "Mercado Central deu um toque"
    assert emails_para(ima["contato"]["email"]) == []
    # vale como resposta: a carinha dele fica triste e a história conta
    linha = next(c for c in ver(client, conta["h"], "/ritmo")["clientes"] if c["nome"] == "Mercado Central")
    assert linha["respostas"] == [[0, 1, "csat"]]
    h = ver(client, conta["h"], f"/ritmo/clientes/{ima['empresa']['id']}")["historia"]
    assert [(x["tipo"], x["canal"], x["texto"], x["quem"]) for x in h] == [
        ("resposta", "ima", "Vieram duas caixas a menos.", "João")]
    planos = client.get(f"{API}/acoes", headers=conta["h"]).json()
    assert planos["itens"][0]["titulo"] == "[Toque do cliente] Algo deu errado: Mercado Central"
    # a página diz que o recado chegou
    assert client.get(f"{API}/publico/toque/{ima['codigo']}").json()["recebido_em"] is not None


def test_o_recado_se_completa(client, conta, ima, monkeypatch):  # noqa: F811
    tocar(client, ima["codigo"], "neutro")
    (d,) = pendentes(client, conta)
    assert "quero saber o que dá para melhorar" in d["texto"] and d["dados"]["comentario"] is None
    # de novo, antes de alguém responder: o mesmo toque, com o que ele escreveu
    assert tocar(client, ima["codigo"], "triste", texto="Ninguém ligou ainda.")["junto"] is True
    tocar(client, ima["codigo"], "triste", texto="Ninguém ligou ainda.")
    (d,) = pendentes(client, conta)
    assert (d["dados"]["comentario"], d["dados"]["nota"]) == ("Ninguém ligou ainda.", 1)
    assert "quero entender o que aconteceu" in d["texto"]
    assert ver(client, conta["h"], "/respostas")["total"] == 1
    # alguém respondeu: o próximo já é outro assunto, sem esperar os 14 dias
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=conta["h"], json={})
    assert r.status_code == 200 and r.json()["situacao"] == "executada"
    assert client.get(f"{API}/publico/toque/{ima['codigo']}").json()["recebido_em"] is None
    fixar_relogio(monkeypatch, relogio.agora() + timedelta(hours=2))
    assert tocar(client, ima["codigo"], "triste", texto="Agora foi o boleto.")["junto"] is False
    (d,) = pendentes(client, conta)
    assert d["dados"]["comentario"] == "Agora foi o boleto."
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=conta["h"], json={})
    assert r.json()["situacao"] == "executada", r.text


def test_carinha_feliz_nao_pede_nada(client, conta, ima):  # noqa: F811
    tocar(client, ima["codigo"], "feliz", texto="Entrega no horário, obrigado!")
    assert pendentes(client, conta) == []
    v = ver(client, conta["h"], "/ritmo/vozes")
    assert v["humores"] == {"feliz": 1, "neutro": 0, "triste": 0} and v["vozes"][0]["canal"] == "ima"
    # feliz de novo não enche a lista; algo deu errado depois é outro assunto
    tocar(client, ima["codigo"], "feliz")
    tocar(client, ima["codigo"], "triste")
    assert ver(client, conta["h"], "/respostas")["total"] == 2 and len(pendentes(client, conta)) == 1


def test_o_chamado_nao_mexe_nos_indices(client, conta, ima, dono):  # noqa: F811
    """Quem chama quase sempre tem um problema: o toque do ímã fica fora do CSAT e da taxa de resposta."""
    tocar(client, ima["codigo"], "triste", texto="A entrega atrasou.")
    r = client.get(f"{API}/painel?periodo=30", headers=conta["h"]).json()
    assert r["csat"]["total"] == 0 and r["taxa_resposta"]["responderam"] == 0
    assert ver(client, conta["h"], "/respostas")["metricas"]["csat"] is None
    # mas o que ele escreveu conta como reclamação, com o tema
    assert ver(client, conta["h"], "/ritmo/vozes")["temas"][0]["chave"] == "prazo_entrega"


def test_com_quem_falar(client, conta, ima, dono):  # noqa: F811
    bruno = criar_contato(client, conta["h"], nome="Bruno Dias", empresa_id=ima["empresa"]["id"],
                          email="bruno@x.com.br", telefone="11977776666")
    tocar(client, ima["codigo"], nome="bruno")
    assert pendentes(client, conta)[0]["contato"]["nome"] == "Bruno Dias"
    assert bruno
    # sem ninguém para responder, o recado fica guardado e o plano nasce
    so = criar_empresa(client, conta["h"], "Sozinho")
    c = criar_contato(client, conta["h"], nome="Ana", empresa_id=so["id"], email="ana@so.com.br")
    codigo = next(x["codigo"] for x in client.post(f"{API}/imas", headers=conta["h"], json={}).json()["clientes"]
                  if x["nome"] == "Sozinho")
    sql(dono, "update contatos set ativo = false where id = :i", i=c["id"])
    tocar(client, codigo, texto="Alguém aí?")
    assert ver(client, conta["h"], "/respostas")["total"] == 2 and len(pendentes(client, conta)) == 1


def test_o_formulario_e_do_sistema(client, conta, ima, dono):  # noqa: F811
    tocar(client, ima["codigo"])
    assert sorted(f["nome"] for f in client.get(f"{API}/formularios", headers=conta["h"]).json()) == sorted(
        f["nome"] for f in formularios(client, conta["h"]).values())
    i, publico = sql(dono, "select id, codigo_publico from formularios where do_toque")[0]
    assert client.get(f"{API}/formularios/{i}", headers=conta["h"]).status_code == 404
    assert client.get(f"{API}/publico/formularios/{publico}").status_code == 404
    r = ver(client, conta["h"], "/respostas?canal=ima")
    assert r["total"] == 1 and r["itens"][0]["formulario"]["nome"] == "Toque do cliente"


def test_limites_e_cada_conta_na_sua(client, conta, ima, dono, monkeypatch):  # noqa: F811
    for i in range(8):
        fixar_relogio(monkeypatch, segunda(10) + timedelta(minutes=i))
        tocar(client, ima["codigo"], "feliz" if i % 2 else "triste")
    tocar(client, ima["codigo"], "triste", 429)
    outra = conta_pronta(client, "bia@beta.com.br", empresa="Beta")
    assert ver(client, outra["h"], "/imas")["clientes"] == []
    assert client.post(f"{API}/imas/{ima['empresa']['id']}/trocar", headers=outra["h"]).status_code == 404
    so_ve = membro(client, conta["h"], "sem@x.com.br", "consulta")
    assert client.get(f"{API}/imas", headers=so_ve["h"]).status_code == 200
    assert client.post(f"{API}/imas", headers=so_ve["h"], json={}).status_code == 403


def test_o_cliente_da_pesquisa_que_muda_a_nota_tira_o_toque(client, conta, dono):  # noqa: F811
    """A resposta editada vale para qualquer toque que esperava, não só para o do ímã."""
    from util import form_padrao, link_pesquisa

    def responder(nota_, texto_):
        r = client.post(f"{API}/publico/convites/{codigo}/responder",
                        json={"respostas": {nota: nota_, texto: texto_}})
        assert r.status_code == 201, r.text

    c = cliente(client, conta, "Padaria Sol")
    f = form_padrao(client, conta["h"])
    sql(dono, "update formularios set permite_editar = true where id = :i", i=f["id"])
    codigo = link_pesquisa(client, conta["h"], c["contato"]["id"])
    nota, texto = f["perguntas"][0]["id"], f["perguntas"][1]["id"]
    responder(3, "Atrasou")
    (d,) = pendentes(client, conta)
    assert d["dados"]["comentario"] == "Atrasou"
    responder(3, "Atrasou duas vezes")
    assert "Atrasou duas vezes" in pendentes(client, conta)[0]["porque"]
    responder(9, "Resolveram")
    assert pendentes(client, conta) == []
    # e a pessoa ainda pode dar um toque por conta própria
    assert toque(client, conta["h"], c, canal="ligacao").status_code == 201
