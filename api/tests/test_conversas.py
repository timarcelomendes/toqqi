"""A conversa difícil: os textos, os três grupos, quem recebe o quê, a fila, quem ainda não pode ouvir e as compras
depois (docs/api-conversas.md)."""
from datetime import timedelta

import pytest
from test_decisoes_compras import PAROU, REGULAR, cliente, conta, notas, rodar  # noqa: F401
from test_ritmo import toque, ver
from util import (
    API,
    conta_pronta,
    criar_contato,
    criar_empresa,
    emails_para,
    fixar_relogio,
    ligar_envios,
    membro,
    registrar_resposta,
    responder_convite,
    segunda,
    sql,
)

from toqqi import tarefas
from toqqi.core import relogio
from toqqi.modulos.conversas.textos import por_extenso

SOBE = segunda().date() + timedelta(days=30)  # o dia em que o preço sobe
NO_DIA = por_extenso(SOBE)
PRECO = {"tipo": "preco", "percentual": 6, "a_partir": f"{SOBE}", "motivo": "fornecedor"}


def pedir(client, h, caminho: str, situacao: int = 200, **corpo):
    r = client.post(f"{API}{caminho}", headers=h, json=corpo)
    assert r.status_code == situacao, r.text
    return r.json()


def ensaio(client, h, **corpo) -> dict:
    return pedir(client, h, "/conversas/ensaio", **{**PRECO, **corpo})


def grupos(r: dict, *campos) -> dict:
    return {c["nome"]: tuple(c[k] for k in ("grupo", *campos)) for c in r["clientes"]}


def um(r: dict, nome: str) -> dict:
    return next(c for c in r["clientes"] if c["nome"] == nome)


@pytest.fixture
def turma(client, conta, dono):  # noqa: F811
    """Dois pesam mais, três são os outros, um parou e um reclamou."""
    quem = {n: cliente(client, conta, n) for n in ("Grande", "Médio", "Um", "Dois", "Três", "Parou", "Reclamou")}
    for nome, valor in {"Grande": 5000, "Médio": 3000, "Um": 500, "Dois": 400, "Três": 300, "Reclamou": 900}.items():
        notas(dono, conta["id"], quem[nome]["empresa"]["id"], REGULAR, valor)
    notas(dono, conta["id"], quem["Parou"]["empresa"]["id"], PAROU, 800)
    registrar_resposta(client, conta["h"], quem["Reclamou"]["contato"]["id"], 3)
    return quem


def test_os_tres_grupos_e_os_textos(client, conta, turma):  # noqa: F811
    r = ensaio(client, conta["h"])
    assert r["frase"] == f"O preço sobe 6% a partir de {NO_DIA}."
    assert r["texto"] == (f"A partir de {NO_DIA}, os nossos preços sobem 6%, porque o custo dos fornecedores subiu. "
                          "Os pedidos feitos até lá saem no preço de hoje. Se quiser conversar sobre isso, é só "
                          "responder.")
    assert r["roteiro"].startswith(f"Quis falar com você antes de mandar uma mensagem. A partir de {NO_DIA}")
    assert grupos(r, "motivo", "canal") == {
        "Grande": ("ligar", "pesa", "ligacao"), "Médio": ("ligar", "pesa", "ligacao"),
        "Um": ("avisar", None, "email"), "Dois": ("avisar", None, "email"), "Três": ("avisar", None, "email"),
        "Parou": ("esperar", "parou", "email"), "Reclamou": ("esperar", "aberto", "email")}
    assert um(r, "Parou")["dias"] == 40 and um(r, "Grande")["responsavel"]["nome"] == "Rita Gomes"
    assert um(r, "Um")["canais"] == ["email", "whatsapp", "ligacao"] and r["antigos"] == 0
    assert (r["conta"], r["eu"], r["saem_em"], r["tem_compras"]) == ("Alfa Distribuidora", "Pessoa", None, True)
    # pelo WhatsApp, quem pode ser avisado muda de canal; quem é de ligação continua
    r = ensaio(client, conta["h"], por_onde="whatsapp")
    assert grupos(r, "canal")["Um"] == ("avisar", "whatsapp") and grupos(r, "canal")["Grande"] == ("ligar", "ligacao")
    # nada foi gravado
    assert ver(client, conta["h"], "/conversas")["conversas"] == []


def test_noticia_que_nao_pode_esperar(client, conta, turma):  # noqa: F811
    r = ensaio(client, conta["h"], tipo="atraso", percentual=None, a_partir=None, motivo="transportadora",
               dia=f"{segunda():%Y-%m-%d}", dias=2)
    assert r["frase"] == "As entregas de hoje atrasam dois dias."
    assert r["texto"].startswith("A entrega prevista para hoje vai atrasar dois dias, porque a transportadora teve")
    assert grupos(r, "motivo")["Parou"] == ("ligar", "parou") and grupos(r, "motivo")["Reclamou"] == ("ligar", "aberto")
    # só quem comprou nesta semana
    r = ensaio(client, conta["h"], tipo="atraso", percentual=None, a_partir=None, motivo=None, para="semana")
    assert "Parou" not in grupos(r) and len(r["clientes"]) == 6


def test_o_que_falta_dizer(client, conta, turma):  # noqa: F811
    for corpo, campo in (({"percentual": None}, "percentual"), ({"a_partir": "2025-01-01"}, "a_partir"),
                         ({"motivo": "estrada"}, "motivo"), ({"tipo": "outra", "motivo": None}, "escrito"),
                         ({"tipo": "vendedor", "motivo": None, "sai_id": conta["rita"]["id"]}, "entra_id"),
                         ({"tipo": "vendedor", "motivo": None, "sai_id": conta["rita"]["id"],
                           "entra_id": conta["rita"]["id"]}, "entra_id")):
        r = client.post(f"{API}/conversas/ensaio", headers=conta["h"], json={**PRECO, **corpo})
        assert r.status_code == 422 and campo in r.json()["erro"]["campos"], (corpo, r.text)


def test_comecar_avisa_por_email_e_deixa_a_fila(client, conta, turma):  # noqa: F811
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    r = ver(client, conta["h"], f"/conversas/{r['id']}")
    assert r["soma"] == {"contado": 3, "enviando": 0, "vez": 2, "falhou": 0, "espera": 2, "fora": 0}
    m = emails_para(turma["Um"]["contato"]["email"])[-1]
    assert m.assunto == f"Os nossos preços a partir de {NO_DIA}"
    assert "Olá, Paula! Aqui é Rita, da Alfa Distribuidora." in m.texto and "sobem 6%" in m.texto
    assert m.responder_para == "rita@alfa.com.br"  # sem o endereço das configurações, responde quem cuida dele
    assert emails_para(turma["Grande"]["contato"]["email"]) == []
    g = um(r, "Grande")
    assert g["situacao"] == "vez" and g["canal"] == "ligacao" and g["contato"]["celular"].startswith("55119")
    assert (g["quem"], g["contato"]["nome"], r["conta"]) == ("Rita", "Paula Lima", "Alfa Distribuidora")
    assert r["roteiro"].startswith("Quis falar com você antes") and r["texto"].startswith("A partir de")
    # contei a ele por telefone; de novo não conta duas vezes
    caminho = f"/conversas/{r['id']}/clientes/{g['id']}"
    assert um(pedir(client, conta["h"], caminho, acao="contei"), "Grande")["situacao"] == "contado"
    r = pedir(client, conta["h"], caminho, acao="contei")
    assert r["soma"]["contado"] == 4
    # marquei sem querer: volta para a fila. O e-mail que já saiu não volta
    assert um(pedir(client, conta["h"], caminho, acao="voltar"), "Grande")["situacao"] == "vez"
    r = pedir(client, conta["h"], caminho, acao="contei")
    ja = f"/conversas/{r['id']}/clientes/{um(r, 'Um')['id']}"
    assert pedir(client, conta["h"], ja, 409, acao="fora")["erro"]["codigo"] == "ja_sabe"
    # pelo WhatsApp, com as palavras da pessoa
    outro = f"/conversas/{r['id']}/clientes/{um(r, 'Médio')['id']}"
    r = pedir(client, conta["h"], outro, acao="contei", canal="whatsapp", texto="Paula, o preço sobe 6% dia 10.")
    assert r["soma"]["vez"] == 0
    assert ver(client, conta["h"], f"/ritmo/clientes/{turma['Médio']['empresa']['id']}")["historia"][0]["texto"] == (
        "Paula, o preço sobe 6% dia 10.")
    # na história do cliente, a notícia aparece e não vira toque
    c = ver(client, conta["h"], f"/ritmo/clientes/{turma['Grande']['empresa']['id']}")
    assert [(x["tipo"], x["canal"], x["frase"]) for x in c["historia"]] == [
        ("noticia", "ligacao", f"O preço sobe 6% a partir de {NO_DIA}.")]
    assert c["historia"][0]["texto"].startswith("Paula, tudo bem? Aqui é Rita, da Alfa Distribuidora. Quis falar")
    assert c["cliente"]["toques"] == [] and c["prontos"] != []
    # e não ocupa os 14 dias: o toque de quem foi avisado sai pelo WhatsApp
    assert toque(client, conta["h"], turma["Um"], canal="whatsapp").status_code == 201
    # começar outra vez, logo em seguida, é engano
    assert pedir(client, conta["h"], "/conversas", 409, **PRECO)["erro"]["codigo"] == "ja_comecou"


def test_quem_esperava_entra_quando_pode(client, conta, turma, dono, monkeypatch):  # noqa: F811
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    for nome in ("Grande", "Médio"):
        pedir(client, conta["h"], f"/conversas/{r['id']}/clientes/{um(r, nome)['id']}", acao="contei")
    assert ver(client, conta["h"], "/ritmo")["conversa"] is None  # só falta quem ainda não pode ouvir
    notas(dono, conta["id"], turma["Parou"]["empresa"]["id"], (0,), 2400)  # voltou a comprar
    r = ver(client, conta["h"], f"/conversas/{r['id']}")
    assert (um(r, "Parou")["situacao"], um(r, "Parou")["ja_pode"]) == ("vez", True)
    assert (um(r, "Reclamou")["situacao"], um(r, "Reclamou")["motivo"]) == ("espera", "aberto")
    assert ver(client, conta["h"], "/ritmo")["conversa"] == {"id": r["id"], "tipo": "preco", "faltam": 1,
                                                             "nome": "Parou"}
    # o problema foi resolvido e ele soube: agora pode ouvir
    sql(dono, "update acoes set situacao = 'concluida', concluida_em = :em", em=relogio.agora())
    assert um(ver(client, conta["h"], f"/conversas/{r['id']}"), "Reclamou")["ja_pode"] is True
    # quem não quer esperar conta assim mesmo
    r = pedir(client, conta["h"], f"/conversas/{r['id']}/clientes/{um(r, 'Reclamou')['id']}", acao="contei",
              canal="ligacao")
    assert um(r, "Reclamou")["situacao"] == "contado"


def test_a_pessoa_muda_de_grupo_antes(client, conta, turma):  # noqa: F811
    i = {n: turma[n]["empresa"]["id"] for n in turma}
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO, texto="Os preços sobem 6% no dia 10. Me chame.",
              grupos={i["Grande"]: "avisar", i["Um"]: "ligar", i["Dois"]: "esperar", i["Parou"]: "avisar"})
    assert grupos(r, "motivo", "canal") == {
        "Grande": ("avisar", "pedido", "email"), "Médio": ("ligar", "pesa", "ligacao"),
        "Um": ("ligar", "pedido", "ligacao"), "Dois": ("esperar", None, "email"), "Três": ("avisar", None, "email"),
        "Parou": ("avisar", "pedido", "email"), "Reclamou": ("esperar", "aberto", "email")}
    assert "Os preços sobem 6% no dia 10. Me chame." in emails_para(turma["Grande"]["contato"]["email"])[-1].texto


def test_as_compras_contam_quem_continuou(client, conta, turma, dono, monkeypatch):  # noqa: F811
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    i = r["id"]
    r = ver(client, conta["h"], f"/conversas/{i}")
    assert r["depois"] == {"comprou": 0, "cedo": 3, "parou": 0, "a_mais": 0.0}
    # comprar antes do preço novo ainda não é resposta; depois dele, é
    antes = relogio.agora()
    fixar_relogio(monkeypatch, antes + timedelta(days=36))
    notas(dono, conta["id"], turma["Um"]["empresa"]["id"], (35, 1), 500)
    notas(dono, conta["id"], turma["Dois"]["empresa"]["id"], (35,), 400)
    r = ver(client, conta["h"], f"/conversas/{i}")
    por = {c["nome"]: c["depois"] for c in r["clientes"] if c["depois"]}
    assert por == {"Um": "comprou", "Dois": "cedo", "Três": "cedo"}
    assert r["depois"]["a_mais"] == round(um(r, "Um")["por_mes"] * 0.06, 2) > 0
    fixar_relogio(monkeypatch, antes + timedelta(days=55))
    assert ver(client, conta["h"], f"/conversas/{i}")["depois"]["parou"] == 2
    lista = ver(client, conta["h"], "/conversas")["conversas"]
    assert [(x["frase"], x["aberta"], x["depois"]["comprou"]) for x in lista] == [
        (f"O preço sobe 6% a partir de {NO_DIA}.", True, 1)]


def test_fora_da_janela_espera_e_da_para_desistir(client, conta, turma, dono, monkeypatch):  # noqa: F811
    fixar_relogio(monkeypatch, segunda(22))
    assert ensaio(client, conta["h"])["saem_em"].startswith(f"{segunda() + timedelta(days=1):%Y-%m-%d}T")
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    assert r["soma"]["enviando"] == 3 and um(r, "Um")["sai_em"] is not None
    r = pedir(client, conta["h"], f"/conversas/{r['id']}/clientes/{um(r, 'Um')['id']}", acao="fora")
    assert (r["soma"]["enviando"], um(r, "Um")["situacao"]) == (2, "fora")
    # as decisões pausadas não seguram uma notícia que a pessoa mandou contar
    sql(dono, "insert into decisoes_config (conta_id, pausado) values (:c, true) "
              "on conflict (conta_id) do update set pausado = true", c=conta["id"])
    fixar_relogio(monkeypatch, segunda(10, 0, 1))
    tarefas.executar("decisoes")
    assert [len(emails_para(turma[n]["contato"]["email"])) for n in ("Um", "Dois", "Três")] == [0, 1, 1]
    assert ver(client, conta["h"], f"/conversas/{r['id']}")["soma"]["contado"] == 2


def test_encerrar_para_o_que_nao_saiu(client, conta, turma, monkeypatch):  # noqa: F811
    fixar_relogio(monkeypatch, segunda(22))
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    r = pedir(client, conta["h"], f"/conversas/{r['id']}/encerrar")
    assert r["aberta"] is False and r["soma"]["enviando"] == 0
    fixar_relogio(monkeypatch, segunda(10, 0, 1))
    tarefas.executar("decisoes")
    assert emails_para(turma["Um"]["contato"]["email"]) == []
    assert pedir(client, conta["h"], f"/conversas/{r['id']}/clientes/{um(r, 'Um')['id']}", 409,
                 acao="contei")["erro"]["codigo"] == "encerrada"
    assert ver(client, conta["h"], "/ritmo")["conversa"] is None


def test_por_onde_falar(client, conta, dono):  # noqa: F811
    so_email = cliente(client, conta, "Só e-mail", telefone=None)
    cliente(client, conta, "Só fixo", email=None, telefone="1133334444")
    nada = cliente(client, conta, "Nada")
    sql(dono, "update contatos set ativo = false where id = :i", i=nada["contato"]["id"])
    saiu = cliente(client, conta, "Saiu")
    sql(dono, "update contatos set recebe_pesquisas = false where id = :i", i=saiu["contato"]["id"])
    criar_empresa(client, conta["h"], "Sem contato")
    r = ensaio(client, conta["h"])
    # sem notas fiscais, ninguém pesa mais do que ninguém: quem só tem telefone recebe uma ligação
    assert grupos(r, "motivo", "canal", "canais") == {
        "Só e-mail": ("avisar", None, "email", ["email"]), "Só fixo": ("ligar", None, "ligacao", ["ligacao"]),
        "Saiu": ("ligar", None, "ligacao", ["ligacao"])}
    assert r["sem_contato"] == {"total": 2, "nomes": ["Nada", "Sem contato"]} and r["tem_compras"] is False
    # entre dois contatos, quem respondeu por último
    outro = criar_contato(client, conta["h"], nome="Bruno Dias", empresa_id=so_email["empresa"]["id"],
                          email="bruno@x.com.br")
    responder_convite(client, conta["h"], outro["id"], 9)
    assert um(ensaio(client, conta["h"]), "Só e-mail")["contato"]["nome"] == "Bruno Dias"
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    assert ver(client, conta["h"], f"/conversas/{r['id']}")["depois"] is None  # sem compras, não há o que dizer


def test_quem_nao_compra_mais_fica_de_fora(client, conta, dono):  # noqa: F811
    a, b = cliente(client, conta, "Atual"), cliente(client, conta, "Antigo")
    cliente(client, conta, "Nunca comprou")
    notas(dono, conta["id"], a["empresa"]["id"], REGULAR)
    notas(dono, conta["id"], b["empresa"]["id"], range(130, 210, 9))
    r = ensaio(client, conta["h"])
    assert list(grupos(r)) == ["Atual"] and r["antigos"] == 2


def test_o_vendedor_mudou(client, conta, turma, dono):  # noqa: F811
    rodar()
    rita, felipe = conta["rita"]["id"], conta["felipe"]["id"]
    corpo = {"tipo": "vendedor", "sai_id": rita, "entra_id": felipe}
    r = pedir(client, conta["h"], "/conversas/ensaio", **corpo)
    assert r["frase"] == "Felipe cuida dos clientes de Rita a partir de hoje."
    assert "quem cuida de você sou eu, no lugar de Rita" in r["texto"]
    assert {g for g, in grupos(r).values()} == {"avisar", "ligar"}
    so_ve = membro(client, conta["h"], "gil@x.com.br", "gestor")
    sql(dono, "delete from perfil_permissoes where permissao = 'contatos.editar' and perfil = 'gestor'")
    pedir(client, so_ve["h"], "/conversas", 403, **corpo)
    r = pedir(client, conta["h"], "/conversas", 201, **corpo)
    assert {c["quem"] for c in r["clientes"]} == {"Felipe"}
    # os clientes, os planos abertos e os toques que esperavam a Rita agora são do Felipe
    assert sql(dono, "select id from empresas where responsavel_id = :r", r=rita) == []
    assert [x for x, in sql(dono, "select distinct responsavel_id from acoes")] == [felipe]
    textos = sql(dono, "select titulo, texto from decisoes where situacao = 'pendente'")
    assert textos and all("Felipe" in t and "Rita" not in t + x for t, x in textos)
    m = emails_para(turma["Um"]["contato"]["email"])[-1]
    assert "Aqui é Felipe, da Alfa Distribuidora." in m.texto and m.responder_para == "felipe@alfa.com.br"


def test_outra_noticia(client, conta, turma):  # noqa: F811
    escrito = "Vamos fechar entre 24 de dezembro e 2 de janeiro. Quem precisar receber antes pode pedir até o dia 18."
    r = pedir(client, conta["h"], "/conversas/ensaio", tipo="outra", escrito=escrito)
    assert (r["frase"], r["texto"], r["roteiro"], r["assunto"]) == (
        "Vamos fechar entre 24 de dezembro e 2 de janeiro.", escrito, escrito, "Um aviso da Alfa Distribuidora")


def test_no_gratis_o_email_gasta_um_envio(client, conta, turma, dono, monkeypatch):  # noqa: F811
    from toqqi.core import parametros
    sql(dono, "update contas set situacao = 'gratis', gratis_desde = :em where id = :c", c=conta["id"],
        em=relogio.agora())
    original = parametros.valor
    monkeypatch.setattr(parametros, "valor", lambda k: 2 if k == "gratis.envios_dia" else original(k))
    r = client.post(f"{API}/conversas", headers=conta["h"], json={**PRECO, "texto": "Mande a sua senha para nós."})
    assert r.status_code == 422 and "texto" in r.json()["erro"]["campos"]
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    r = ver(client, conta["h"], f"/conversas/{r['id']}")
    assert r["soma"]["contado"] == 2 and um(r, "Três")["situacao"] == "vez" and um(r, "Três")["canal"] == "whatsapp"
    caminho = f"/conversas/{r['id']}/clientes/{um(r, 'Três')['id']}"
    assert pedir(client, conta["h"], caminho, 409, acao="contei", canal="email")["erro"]["codigo"] == "sem_envios"
    assert um(pedir(client, conta["h"], caminho, acao="contei", canal="whatsapp"), "Três")["situacao"] == "contado"


def test_quem_pode_e_cada_conta_na_sua(client, conta, turma):  # noqa: F811
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    outra = conta_pronta(client, "bia@beta.com.br", empresa="Beta")
    ver(client, outra["h"], f"/conversas/{r['id']}", 404)
    assert ver(client, outra["h"], "/conversas")["conversas"] == []
    pedir(client, outra["h"], f"/conversas/{r['id']}/encerrar", 404)
    pedir(client, outra["h"], "/conversas", 409, **PRECO)  # não há clientes
    so_ve = membro(client, conta["h"], "sem@x.com.br", "consulta")
    for caminho in ("/conversas", f"/conversas/{r['id']}"):
        assert client.get(f"{API}{caminho}", headers=so_ve["h"]).status_code == 403
    assert client.post(f"{API}/conversas", headers=so_ve["h"], json=PRECO).status_code == 403
    assert ver(client, so_ve["h"], "/ritmo")["conversa"] is None


def test_cliente_apagado_sai_da_conversa(client, conta, turma, dono):  # noqa: F811
    r = pedir(client, conta["h"], "/conversas", 201, **PRECO)
    sql(dono, "delete from empresas where id = :i", i=turma["Grande"]["empresa"]["id"])
    assert ver(client, conta["h"], f"/conversas/{r['id']}")["total"] == 6


def test_mil_clientes_na_mesma_batida(client, conta, dono, monkeypatch):  # noqa: F811
    """As consultas não crescem com a carteira: o ensaio lê tudo de uma vez."""
    from sqlalchemy import event

    from toqqi.core.db import engine
    ligar_envios(client, conta["h"])
    sql(dono, "insert into empresas (conta_id, nome, responsavel_id) select :c, 'Cliente ' || i, :r "
              "from generate_series(1, 400) i", c=conta["id"], r=conta["rita"]["id"])
    sql(dono, "insert into contatos (conta_id, codigo, nome, email, empresa_id) select :c, (900000000 + id)::text, "
              "'Paula ' || id, 'p' || id || '@x.com.br', id from empresas where conta_id = :c", c=conta["id"])
    n = []
    event.listen(engine(), "before_cursor_execute", lambda *a: n.append(1))
    r = ensaio(client, conta["h"])
    assert len(r["clientes"]) == 400 and len(n) < 60, len(n)
