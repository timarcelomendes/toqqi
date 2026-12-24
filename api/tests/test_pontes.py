"""Se alguém sair: quanto das compras só conhece uma pessoa da equipe, e a apresentação de outra (docs/api-ritmo.md,
§8)."""
from test_decisoes_compras import PAROU, REGULAR, cliente, conta, notas, rodar  # noqa: F401
from test_ritmo import toque, ver
from util import API, conta_pronta, criar_empresa, emails_para, membro, sql


def da_rita(client, conta) -> dict:  # noqa: F811
    return next(p for p in ver(client, conta["h"], "/ritmo/pontes")["pessoas"] if p["nome"] == "Rita Gomes")


def test_quem_so_uma_pessoa_conhece(client, conta, dono):  # noqa: F811
    grande, pequeno, parou = (cliente(client, conta, n) for n in ("Grande", "Pequeno", "Parou"))
    do_felipe = cliente(client, conta, "Do Felipe")
    sql(dono, "update empresas set responsavel_id = :r where id = :i", r=conta["felipe"]["id"],
        i=do_felipe["empresa"]["id"])
    criar_empresa(client, conta["h"], "De ninguém")
    for c, valor in ((grande, 5000), (pequeno, 1000), (do_felipe, 2000)):
        notas(dono, conta["id"], c["empresa"]["id"], REGULAR, valor)
    notas(dono, conta["id"], parou["empresa"]["id"], PAROU, 500)
    rodar()  # o Parou espera um toque
    r = ver(client, conta["h"], "/ritmo/pontes")
    assert [(p["nome"], p["total"]["clientes"], p["so"]["clientes"]) for p in r["pessoas"]] == [
        ("Rita Gomes", 3, 3), ("Felipe Reis", 1, 1)]
    rita = r["pessoas"][0]
    assert [c["nome"] for c in rita["clientes"]] == ["Grande", "Pequeno", "Parou"]
    assert rita["so"]["por_mes"] == rita["total"]["por_mes"] == round(sum(c["por_mes"] for c in rita["clientes"]), 2)
    assert (rita["clientes"][0]["canais"], rita["clientes"][0]["contato"]["nome"]) == (
        ["email", "whatsapp", "ligacao"], "Paula Lima")
    assert [c["espera"] for c in rita["clientes"]] == [False, False, True]
    assert r["sem_ninguem"] == {"clientes": 1, "por_mes": 0} and r["tem_compras"] is True
    # o Felipe se apresenta ao Grande: a mensagem é dele, e a resposta do cliente também vai para ele
    texto = "Olá, Paula! Aqui é Felipe, da Alfa Distribuidora. Trabalho com a Rita e também cuido de vocês."
    t = toque(client, conta["h"], grande, canal="email", texto=texto, assunto="Muito prazer",
              responsavel_id=conta["felipe"]["id"])
    assert t.status_code == 201, t.text
    m = emails_para(grande["contato"]["email"])[-1]
    assert (m.assunto, m.responder_para) == ("Muito prazer", "felipe@alfa.com.br") and texto in m.texto
    rita = da_rita(client, conta)
    assert (rita["so"]["clientes"], rita["total"]["clientes"]) == (2, 3)
    assert [(c["nome"], c["ponte"]["nome"], c["canais"]) for c in rita["com_ponte"]] == [
        ("Grande", "Felipe Reis", ["ligacao"])]  # acabou de receber mensagem: por 14 dias, só telefone
    # um toque da própria Rita não é outra ponte
    toque(client, conta["h"], pequeno, canal="ligacao")
    assert da_rita(client, conta)["so"]["clientes"] == 2


def test_quem_pode_ver(client, conta, dono):  # noqa: F811
    cliente(client, conta, "Mercado")
    so_ve = membro(client, conta["h"], "sem@x.com.br", "consulta")
    assert client.get(f"{API}/ritmo/pontes", headers=so_ve["h"]).status_code == 403
    outra = conta_pronta(client, "bia@beta.com.br", empresa="Beta")
    assert ver(client, outra["h"], "/ritmo/pontes")["pessoas"] == []
    r = ver(client, conta["h"], "/ritmo/pontes")
    assert r["tem_compras"] is False and r["pessoas"][0]["so"] == {"clientes": 1, "por_mes": 0}
