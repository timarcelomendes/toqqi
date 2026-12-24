"""O Toqqi decide, o gestor dá o aceite (0036, docs/api-decisoes.md): a decisão do retorno ao cliente insatisfeito, o
canal escolhido, a mensagem pela IA (sem nomes), aceitar como veio ou ajustando, recusar com motivo e Regra da casa,
expirar, os limites duros, quem vê e quem aceita (delegação), o aceite permanente, a janela de envios, o resultado
em reais, o Boletim e o e-mail "Para você decidir"."""
import re
from datetime import timedelta
from urllib.parse import unquote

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
from toqqi.core import ia_texto
from toqqi.core.email import caixa_memoria


@pytest.fixture
def admin(client, monkeypatch):
    fixar_relogio(monkeypatch, segunda(10))  # dentro da janela de envios (8h às 18h, dia útil)
    return conta_pronta(client, "ana@alfa.com.br", empresa="Alfa Distribuidora")


@pytest.fixture
def cliente(client, admin):
    """Empresa de R$ 6.500/mês com responsável (e-mail) e um contato com e-mail e celular."""
    h = admin["h"]
    rita = criar_responsavel(client, h, "Rita Gomes", email="rita@alfa.com.br")
    e = criar_empresa(client, h, "Atacado Norte", responsavel_id=rita["id"], valor_mensal="6500.00")
    c = criar_contato(client, h, nome="Paula Lima", email="paula@norte.com.br", telefone="11988887777",
                      empresa_id=e["id"])
    return {"h": h, "rita": rita, "empresa": e, "contato": c, "conta_id": admin["conta"]["id"]}


def rodar() -> dict:
    r = tarefas.executar("decisoes")["decisoes"]
    assert not any(isinstance(v, dict) and set(v) == {"erro"} for v in r.values()), r
    return r


def lista(client, h, aba: str = "pendentes") -> dict:
    r = client.get(f"{API}/decisoes", headers=h, params={"aba": aba})
    assert r.status_code == 200, r.text
    return r.json()


def detrator(client, cliente, nota: int = 2, comentario: str = "A entrega atrasou de novo e ninguém avisou") -> dict:
    responder_convite(client, cliente["h"], cliente["contato"]["id"], nota, comentario=comentario)
    rodar()
    itens = lista(client, cliente["h"])["itens"]
    assert itens, "nenhuma decisão"
    return itens[0]


# ---- geração --------------------------------------------------------------------------------------------------------

def test_detrator_vira_decisao_com_whatsapp_e_mensagem_da_ia(client, cliente):
    d = detrator(client, cliente)
    assert (d["tipo"], d["camada"], d["canal"], d["situacao"]) == (
        "retorno_detrator", "cliente", "whatsapp", "pendente")
    assert d["titulo"] == "Rita manda hoje uma mensagem no WhatsApp para Paula Lima (Atacado Norte)"
    assert d["porque"].startswith('Nota 2 (NPS) em ') and "A entrega atrasou de novo" in d["porque"]
    assert "Prazo e entrega" in d["porque"]
    assert d["valor_em_jogo"] == 6500.0 and d["pode_aceitar"] and d["acao_id"]
    # a IA escreveu com as marcas; o Toqqi trocou pelos nomes de verdade
    assert d["texto_origem"] == "ia" and not d["escrevendo"]
    assert d["texto"].startswith("Olá, Paula! Aqui é Rita, da Alfa Distribuidora.") and "{" not in d["texto"]
    corpo = ia_texto.memoria.corpos[-1]
    enviado = corpo["input"][0]["content"]
    assert "Paula" not in enviado and "Atacado Norte" not in enviado and "Rita" not in enviado
    assert "11988887777" not in enviado and "paula@norte.com.br" not in enviado
    assert '"canal": "whatsapp"' in enviado and '"tem_representante": true' in enviado
    # a tarefa de novo não duplica; a ação continua "a fazer" até o aceite
    rodar()
    assert lista(client, cliente["h"])["resumo"] == {"pendentes": 1, "valor_em_jogo": 6500.0, "pausado": False,
                                                     "pode_configurar": True}
    assert client.get(f"{API}/acoes/{d['acao_id']}", headers=cliente["h"]).json()["situacao"] == "a_fazer"


def test_canal_pelo_contato_e_quem_saiu_da_lista(client, cliente, dono):
    h = cliente["h"]
    so_email = criar_contato(client, h, nome="Bruno Dias", email="bruno@norte.com.br",
                             empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, so_email["id"], 3)
    fixo = criar_contato(client, h, nome="Caio Reis", email="caio@norte.com.br", telefone="1133334444",
                         empresa_id=cliente["empresa"]["id"])
    sql(dono, "update contatos set recebe_pesquisas = false where id = :c", c=fixo["id"])
    responder_convite(client, h, fixo["id"], 1)
    sem_telefone = criar_contato(client, h, nome="Davi Melo", email="davi@norte.com.br",
                                 empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, sem_telefone["id"], 0)
    sql(dono, "update contatos set recebe_pesquisas = false where id = :c", c=sem_telefone["id"])
    rodar()
    por_contato = {d["contato"]["nome"]: d for d in lista(client, h)["itens"]}
    assert set(por_contato) == {"Bruno Dias", "Caio Reis"}  # o Davi saiu da lista e não tem telefone: sem decisão
    bruno, caio = por_contato["Bruno Dias"], por_contato["Caio Reis"]
    assert (bruno["canal"], bruno["assunto"]) == ("email", "Queremos resolver o que aconteceu")
    assert bruno["texto"].startswith("Olá, Bruno!") and "Equipe Alfa Distribuidora" in bruno["texto"]
    assert bruno["titulo"] == "Responder hoje por e-mail a Bruno Dias (Atacado Norte)"
    assert caio["canal"] == "ligacao" and caio["texto"].startswith("Roteiro da ligação:")
    assert caio["titulo"] == "Rita liga hoje para Caio Reis (Atacado Norte)"
    assert "saiu da lista" in caio["alternativa"] and caio["texto_origem"] == "modelo"
    assert [c["valor"] for c in caio["canais"]] == ["ligacao"]
    assert [c["valor"] for c in bruno["canais"]] == ["email"]


def test_sem_ia_na_conta_fica_o_modelo(client, cliente, dono):
    sql(dono, "update contas set ia_passos_acoes = false where id = :c", c=cliente["conta_id"])
    d = detrator(client, cliente)
    assert d["texto_origem"] == "modelo" and not ia_texto.memoria.corpos
    assert d["texto"] == ("Olá, Paula! Aqui é Rita, da Alfa Distribuidora. Vi a sua avaliação e quero entender melhor "
                          "o que aconteceu para resolver. Podemos conversar hoje?")


def test_pausado_desligado_e_maximo_por_dia(client, cliente):
    h = cliente["h"]
    r = client.put(f"{API}/decisoes/configuracao", headers=h, json={"pausado": True})
    assert r.status_code == 200 and r.json()["pausado"] is True
    responder_convite(client, h, cliente["contato"]["id"], 2)
    assert rodar()["criadas"] == 0
    client.put(f"{API}/decisoes/configuracao", headers=h,
               json={"pausado": False, "tipos": {"retorno_detrator": {"nivel": "desligado"}}})
    assert rodar()["criadas"] == 0
    client.put(f"{API}/decisoes/configuracao", headers=h,
               json={"max_por_dia": 1, "tipos": {"retorno_detrator": {"nivel": "caso_a_caso"}}})
    outro = criar_contato(client, h, nome="Bruno Dias", email="bruno@norte.com.br",
                          empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, outro["id"], 1)
    assert rodar()["criadas"] == 1 and rodar()["criadas"] == 0
    assert lista(client, h)["resumo"]["pendentes"] == 1


# ---- aceitar --------------------------------------------------------------------------------------------------------

def test_aceitar_whatsapp_avisa_o_responsavel_e_comeca_a_acao(client, cliente):
    h = cliente["h"]
    d = detrator(client, cliente)
    caixa_memoria.clear()
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h)
    assert r.status_code == 200, r.text
    x = r.json()
    assert (x["situacao"], x["aceite"], x["ajustada"], x["decidida_por"]) == ("executada", "caso_a_caso", False,
                                                                              "Pessoa")
    assert x["link_whatsapp"].startswith("https://wa.me/5511988887777?text=Ol%C3%A1%2C%20Paula")
    aviso, = emails_para("rita@alfa.com.br")
    assert aviso.assunto == "Mensagem pronta para Paula Lima (Atacado Norte)"
    assert "wa.me/5511988887777" in aviso.texto and "Pessoa aceitou a decisão do Toqqi" in aviso.texto
    assert not emails_para("paula@norte.com.br")  # pelo WhatsApp, quem manda é a Rita, do celular dela
    assert client.get(f"{API}/acoes/{d['acao_id']}", headers=h).json()["situacao"] == "em_andamento"
    # de novo: já decidida
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h)
    assert (r.status_code, r.json()["erro"]["codigo"]) == (409, "ja_decidida")
    tomadas = lista(client, h, "tomadas")["itens"]
    assert [t["id"] for t in tomadas] == [d["id"]]
    eventos = client.get(f"{API}/auditoria", headers=h, params={"grupo": "decisoes"}).json()["itens"]
    assert eventos[0]["evento"] == "decisao_aceita" and eventos[0]["detalhe"]["canal"] == "whatsapp"


def test_aceitar_ajustando_para_email_manda_ao_cliente(client, cliente):
    h = cliente["h"]
    d = detrator(client, cliente)
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h,
                    json={"canal": "email", "texto": "Olá, Paula!\n\nVamos te ligar hoje para resolver a entrega.",
                          "assunto": "Sobre a entrega", "regra": "Sempre oferecer uma ligação no e-mail"})
    assert r.status_code == 200, r.text
    x = r.json()
    assert (x["canal"], x["ajustada"], x["situacao"]) == ("email", True, "aceita")  # o e-mail sai depois da resposta
    assert x["titulo"] == "Responder hoje por e-mail a Paula Lima (Atacado Norte)"
    assert client.get(f"{API}/decisoes/{d['id']}", headers=h).json()["situacao"] == "executada"
    m, = emails_para("paula@norte.com.br")
    assert m.assunto == "Sobre a entrega" and "Vamos te ligar hoje para resolver a entrega." in m.texto
    assert "/sair/" in m.texto  # o link de descadastro, como nos outros e-mails ao cliente
    regras = client.get(f"{API}/decisoes/configuracao", headers=h).json()["regras"]
    assert [(g["texto"], g["origem"]) for g in regras] == [("Sempre oferecer uma ligação no e-mail", "ajuste")]


def test_ajuste_invalido(client, cliente):
    h = cliente["h"]
    d = detrator(client, cliente)
    url = f"{API}/decisoes/{d['id']}/aceitar"
    for corpo, campo in [({"texto": "oi"}, "texto"), ({"canal": "fax"}, "canal"), ({"texto": "x" * 1501}, "texto")]:
        r = client.post(url, headers=h, json=corpo)
        assert r.status_code == 422 and campo in r.json()["erro"]["campos"], corpo
    assert lista(client, h)["itens"][0]["situacao"] == "pendente"


def test_email_fora_da_janela_espera_e_sai_quando_abre(client, cliente, monkeypatch):
    h = cliente["h"]
    so_email = criar_contato(client, h, nome="Bruno Dias", email="bruno@norte.com.br",
                             empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, so_email["id"], 3)
    rodar()
    d = lista(client, h)["itens"][0]
    fixar_relogio(monkeypatch, segunda(20))
    x = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h).json()
    assert x["situacao"] == "aceita" and x["executar_em"].startswith(segunda(8, mais_dias=1).date().isoformat())
    assert not emails_para("bruno@norte.com.br")
    fixar_relogio(monkeypatch, segunda(9, mais_dias=1))
    assert rodar()["agendadas"] == 1
    assert len(emails_para("bruno@norte.com.br")) == 1
    assert lista(client, h, "tomadas")["itens"][0]["situacao"] == "executada"


# ---- recusar, expirar, limites --------------------------------------------------------------------------------------

def test_recusar_com_motivo_e_regra_vai_para_a_ia(client, cliente):
    h = cliente["h"]
    d = detrator(client, cliente)
    r = client.post(f"{API}/decisoes/{d['id']}/recusar", headers=h,
                    json={"motivo": "eu_mesmo", "detalhe": "Conheço o cliente",
                          "regra": "Contas acima de R$ 5 mil: o gestor liga pessoalmente"})
    assert r.status_code == 200, r.text
    x = r.json()
    assert (x["situacao"], x["motivo_recusa"], x["motivo_rotulo"]) == ("recusada", "eu_mesmo", "Eu mesmo vou cuidar")
    assert client.get(f"{API}/acoes/{d['acao_id']}", headers=h).json()["situacao"] == "a_fazer"
    assert client.post(f"{API}/decisoes/{d['id']}/recusar", headers=h, json={"motivo": "outro"}).status_code == 409
    assert client.post(f"{API}/decisoes/{d['id']}/recusar", headers=h, json={"motivo": "sei_la"}).status_code == 422
    # a regra entra nos dados da próxima mensagem da IA
    outro = criar_contato(client, h, nome="Bruno Dias", telefone="11977776666", empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, outro["id"], 4)
    rodar()
    assert "Contas acima de R$ 5 mil: o gestor liga pessoalmente" in ia_texto.memoria.corpos[-1]["input"][0]["content"]
    # regras: criar, limite e apagar
    regras = client.get(f"{API}/decisoes/configuracao", headers=h).json()["regras"]
    r = client.delete(f"{API}/decisoes/regras/{regras[0]['id']}", headers=h)
    assert r.status_code == 200 and r.json()["regras"] == []
    assert client.post(f"{API}/decisoes/regras", headers=h, json={"texto": "  "}).status_code == 422
    r = client.post(f"{API}/decisoes/regras", headers=h, json={"texto": "Tom formal com indústrias"})
    assert r.status_code == 201 and r.json()["regras"][0]["origem"] == "gestor"


def test_expira_sem_decisao(client, cliente, monkeypatch):
    h = cliente["h"]
    d = detrator(client, cliente)
    fixar_relogio(monkeypatch, segunda(10, mais_dias=2) + timedelta(minutes=1))
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h)
    assert (r.status_code, r.json()["erro"]["codigo"]) == (409, "expirada")
    assert rodar()["expiradas"] == 1
    assert lista(client, h)["itens"] == []
    assert lista(client, h, "tomadas")["itens"][0]["situacao"] == "expirada"


def test_no_maximo_uma_mensagem_por_contato_em_14_dias(client, cliente, monkeypatch, dono):
    h = cliente["h"]
    sql(dono, "update contas set situacao = 'cortesia' where id = :c", c=cliente["conta_id"])  # o teste grátis acaba
    d = detrator(client, cliente)
    client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h)
    responder_convite(client, h, cliente["contato"]["id"], 0, comentario="Piorou")
    assert rodar()["criadas"] == 0
    fixar_relogio(monkeypatch, segunda(10, mais_dias=15))
    responder_convite(client, h, cliente["contato"]["id"], 1, comentario="Continua ruim")
    assert rodar()["criadas"] == 1


# ---- quem vê e quem aceita ------------------------------------------------------------------------------------------

def test_gestor_aceita_consulta_so_com_delegacao(client, cliente, admin):
    h = cliente["h"]
    d = detrator(client, cliente)
    gestor = membro(client, h, "gil@alfa.com.br", perfil="gestor")
    assert lista(client, gestor["h"])["resumo"]["pendentes"] == 1
    consulta = membro(client, h, "rita@alfa.com.br", perfil="consulta")  # a Rita, responsável da empresa
    assert lista(client, consulta["h"])["itens"] == []
    assert client.get(f"{API}/decisoes/{d['id']}", headers=consulta["h"]).status_code == 404
    assert client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=consulta["h"]).status_code == 404
    assert client.get(f"{API}/decisoes/configuracao", headers=consulta["h"]).status_code == 403
    # o gestor delega o retorno ao responsável: a Rita vê e aceita as das empresas dela
    r = client.put(f"{API}/decisoes/configuracao", headers=gestor["h"],
                   json={"tipos": {"retorno_detrator": {"delegar": True}}})
    assert r.status_code == 200 and r.json()["tipos"][0]["delegar"] is True
    resumo = client.get(f"{API}/decisoes/resumo", headers=consulta["h"]).json()
    assert (resumo["pendentes"], resumo["pode_configurar"], resumo["proximas"][0]["pode_aceitar"]) == (1, False, True)
    outro = membro(client, h, "zeca@alfa.com.br", perfil="consulta")  # não é responsável: continua sem ver
    assert lista(client, outro["h"])["itens"] == []
    r = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=consulta["h"])
    assert r.status_code == 200 and r.json()["situacao"] == "executada"
    # quem aceitou é a própria Rita: o link já está na tela (só o alerta de risco da nota, de antes)
    assert [m.assunto for m in emails_para("rita@alfa.com.br")] == ["Alerta de risco: Atacado Norte deu nota 2"]


def test_outra_conta_nao_ve(client, cliente):
    d = detrator(client, cliente)
    outra = conta_pronta(client, "bia@beta.com.br", empresa="Beta")
    assert lista(client, outra["h"])["itens"] == []
    assert client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=outra["h"]).status_code == 404


def test_contato_apagado_leva_a_decisao(client, cliente, dono):
    d = detrator(client, cliente)
    sql(dono, "delete from contatos where id = :c", c=cliente["contato"]["id"])
    assert sql(dono, "select count(*) from decisoes where id = :d", d=d["id"])[0][0] == 0


# ---- aceite permanente ----------------------------------------------------------------------------------------------

def test_aceite_permanente_com_limites(client, cliente):
    h = cliente["h"]
    r = client.put(f"{API}/decisoes/configuracao", headers=h,
                   json={"valor_caso_a_caso": "5000.00", "tipos": {"retorno_detrator": {"nivel": "permanente"}}})
    assert r.status_code == 200
    tipo = r.json()["tipos"][0]
    assert tipo["nivel"] == "permanente" and tipo["permanente_por"]["nome"] == "Pessoa"
    # a empresa vale R$ 6.500 (acima do limite): espera o aceite caso a caso
    d = detrator(client, cliente)
    assert d["situacao"] == "pendente"
    # abaixo do limite, sai sozinha
    pequena = criar_empresa(client, h, "Mercadinho Sul", responsavel_id=cliente["rita"]["id"], valor_mensal="900.00")
    c = criar_contato(client, h, nome="Lia Souza", telefone="11966665555", empresa_id=pequena["id"])
    responder_convite(client, h, c["id"], 3, comentario="Demorou")
    rodar()
    feita = next(x for x in lista(client, h, "tomadas")["itens"] if x["contato"]["nome"] == "Lia Souza")
    assert (feita["situacao"], feita["aceite"], feita["decidida_por"]) == ("executada", "permanente",
                                                                          "Pessoa (aceite permanente)")
    assert "Mensagem pronta para Lia Souza (Mercadinho Sul)" in [m.assunto for m in emails_para("rita@alfa.com.br")]
    # texto com promessa (desconto, prazo…) sempre espera o gestor
    c2 = criar_contato(client, h, nome="Mário Paz", telefone="11955554444", empresa_id=pequena["id"])
    responder_convite(client, h, c2["id"], 2)
    ia_texto.memoria.programar({"texto": "Olá, {nome}! Podemos dar um desconto na próxima compra. Conversamos?",
                                "assunto": ""})
    rodar()
    espera = next(x for x in lista(client, h)["itens"] if x["contato"]["nome"] == "Mário Paz")
    assert espera["situacao"] == "pendente" and espera["pede_caso_a_caso"]


def test_sugere_aceite_permanente_depois_de_20_sem_ajuste(client, cliente, dono):
    h = cliente["h"]
    assert client.get(f"{API}/decisoes/configuracao", headers=h).json()["tipos"][0]["sugerir_permanente"] is False
    sql(dono, """insert into decisoes (conta_id, camada, tipo, titulo, porque, canal, expira_em, situacao, aceite,
                 decidida_em) select :c, 'cliente', 'retorno_detrator', 'x', 'y', 'whatsapp', now(), 'executada',
                 'caso_a_caso', now() from generate_series(1, 20)""", c=cliente["conta_id"])
    tipo = client.get(f"{API}/decisoes/configuracao", headers=h).json()["tipos"][0]
    assert (tipo["aceitas_sem_ajuste"], tipo["sugerir_permanente"]) == (20, True)


# ---- resultado, Boletim e e-mail ------------------------------------------------------------------------------------

def test_resultado_quando_volta_a_comprar_e_boletim(client, cliente, dono, monkeypatch):
    h = cliente["h"]
    d = detrator(client, cliente)
    client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h)
    assert rodar()["resultados"] == 0  # ainda em aberto
    fixar_relogio(monkeypatch, segunda(10, mais_dias=10))
    sql(dono, """insert into notas_fiscais (conta_id, provedor, chave, cliente_externo, empresa_id, valor, emitida_em)
                 values (:c, 'bling', 'n1', 'bling:1', :e, 1200, :quando)""",
        c=cliente["conta_id"], e=cliente["empresa"]["id"], quando=segunda(10, mais_dias=9))
    assert rodar()["resultados"] == 1
    x = lista(client, h, "tomadas")["itens"][0]
    assert x["resultado"]["voltou"] is True and x["resultado"]["sem_compras"] is False
    b = client.get(f"{API}/decisoes/boletim", headers=h).json()
    assert (b["total"], b["aceitas"], b["executadas"]) == (1, 1, 1)
    assert b["resultados"]["recuperados"] == 1 and b["resultados"]["valor_recuperado"] == 6500.0
    assert b["por_tipo"][0]["rotulo"] == "Retorno ao cliente insatisfeito"


def test_email_para_voce_decidir(client, cliente, monkeypatch):
    h = cliente["h"]
    responder_convite(client, h, cliente["contato"]["id"], 2, comentario="Atrasou")
    caixa_memoria.clear()
    r = rodar()
    assert r["emails"] == 1
    m, = emails_para("ana@alfa.com.br")
    assert m.assunto == "1 decisão para você (R$ 6.500/mês em jogo)"
    assert "Rita manda hoje uma mensagem no WhatsApp para Paula Lima" in m.texto and "/decidir/" in m.texto
    assert "Nada sai sem você." in m.texto
    # outra decisão logo depois: espera 3 h
    outro = criar_contato(client, h, nome="Bruno Dias", telefone="11977776666", empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, outro["id"], 1)
    assert rodar()["emails"] == 0
    fixar_relogio(monkeypatch, segunda(13, minuto=1))
    assert rodar()["emails"] == 1
    m = emails_para("ana@alfa.com.br")[-1]
    assert m.assunto.startswith("2 decisões para você")
    # um toque só, e o caminho para o outro
    assert len(set(re.findall(r"/decidir/[^\s\"<]+", m.html))) == 1 and "Mais uma no Toqqi" in m.html
    # quem desliga em Minha conta não recebe; nem fora das 8h às 20h
    assert client.patch(f"{API}/eu", headers=h, json={"recebe_decisoes": False}).json()["recebe_decisoes"] is False
    terceiro = criar_contato(client, h, nome="Caio Reis", telefone="11966665555", empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, terceiro["id"], 0)
    fixar_relogio(monkeypatch, segunda(17))
    assert rodar()["emails"] == 0


def test_link_do_whatsapp_tem_a_mensagem_inteira(client, cliente):
    d = detrator(client, cliente)
    x = client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=cliente["h"]).json()
    assert unquote(x["link_whatsapp"].split("?text=", 1)[1]) == x["texto"]


# ---- 0037: contar ao cliente o que foi feito, aceitar pelo e-mail, prestação de contas --------------------------------

def concluir(client, h, acao_id: int, resolucao: str = "Trocamos a transportadora da sua região e o pedido chega "
             "em 2 dias") -> None:
    r = client.patch(f"{API}/acoes/{acao_id}", headers=h, json={"situacao": "concluida", "resolucao": resolucao})
    assert r.status_code == 200, r.text


def test_plano_concluido_vira_retorno_por_email(client, cliente):
    h = cliente["h"]
    d = detrator(client, cliente)
    client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h)  # WhatsApp hoje: o retorno do mesmo plano não espera
    concluir(client, h, d["acao_id"])
    assert rodar()["criadas"] == 1
    r, = lista(client, h)["itens"]
    assert (r["tipo"], r["canal"], r["tipo_rotulo"]) == ("retorno_concluido", "email",
                                                         "Contar ao cliente o que foi feito")
    assert r["titulo"] == "Contar por e-mail a Paula Lima (Atacado Norte) o que foi feito"
    assert r["porque"].startswith('Plano de ação concluído em ') and "Trocamos a transportadora" in r["porque"]
    assert [c["valor"] for c in r["canais"]] == ["whatsapp", "email"]  # sem ligação
    assert r["texto_origem"] == "ia" and "Fizemos isto: Trocamos a transportadora" in r["texto"]
    assert r["texto"].startswith("Olá, Paula!") and "{" not in r["texto"]
    enviado = ia_texto.memoria.corpos[-1]["input"][0]["content"]
    assert '"o_que_foi_feito": "Trocamos a transportadora' in enviado and '"tipo": "retorno_concluido"' in enviado
    assert "Paula" not in enviado and "Atacado Norte" not in enviado
    caixa_memoria.clear()
    client.post(f"{API}/decisoes/{r['id']}/aceitar", headers=h)
    x = client.get(f"{API}/decisoes/{r['id']}", headers=h).json()
    assert x["situacao"] == "executada"
    m, = emails_para("paula@norte.com.br")
    assert "Fizemos isto" in m.texto
    acao = client.get(f"{API}/acoes/{d['acao_id']}", headers=h).json()
    assert acao["situacao"] == "concluida" and acao["retorno_em"] and acao["retorno_texto"] == x["texto"]
    assert rodar()["criadas"] == 0  # um retorno por plano


def test_retorno_sem_ia_usa_o_modelo_e_whatsapp_sem_email(client, cliente, dono):
    h = cliente["h"]
    sql(dono, "update contas set ia_passos_acoes = false where id = :c", c=cliente["conta_id"])
    so_celular = criar_contato(client, h, nome="Bruno Dias", telefone="11977776666",
                               empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, so_celular["id"], 3, comentario="Faltou produto")
    rodar()
    d = lista(client, h)["itens"][0]
    client.post(f"{API}/decisoes/{d['id']}/recusar", headers=h, json={"motivo": "eu_mesmo"})
    concluir(client, h, d["acao_id"], "Repusemos o estoque do item.")
    rodar()
    r, = lista(client, h)["itens"]
    assert (r["tipo"], r["canal"]) == ("retorno_concluido", "whatsapp")
    assert r["titulo"] == "Rita conta no WhatsApp a Bruno Dias (Atacado Norte) o que foi feito"
    assert r["texto"] == ("Olá, Bruno! Aqui é Rita, da Alfa Distribuidora. Sobre o que você contou na nossa pesquisa: "
                          "Repusemos o estoque do item. Obrigado por nos ajudar a melhorar!")
    x = client.post(f"{API}/decisoes/{r['id']}/aceitar", headers=h).json()
    assert x["situacao"] == "executada" and x["link_whatsapp"].startswith("https://wa.me/5511977776666")
    assert client.get(f"{API}/acoes/{d['acao_id']}", headers=h).json()["retorno_em"]


def test_avisar_pela_tela_do_plano_encerra_a_decisao(client, cliente):
    h = cliente["h"]
    d = detrator(client, cliente)
    client.post(f"{API}/decisoes/{d['id']}/recusar", headers=h, json={"motivo": "eu_mesmo"})
    concluir(client, h, d["acao_id"])
    rodar()
    r, = lista(client, h)["itens"]
    resp = client.post(f"{API}/acoes/{d['acao_id']}/retorno", headers=h, json={"texto": "Olá! Resolvemos o atraso."})
    assert resp.status_code == 200, resp.text
    x = client.get(f"{API}/decisoes/{r['id']}", headers=h).json()
    assert (x["situacao"], x["motivo_recusa"], x["decidida_por"]) == ("recusada", "eu_mesmo", "Pessoa")
    assert lista(client, h)["resumo"]["pendentes"] == 0


def _token(texto: str) -> str:
    return re.search(r"/decidir/([A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+)", texto).group(1)


def test_aceitar_pelo_link_do_email(client, cliente, dono):
    h = cliente["h"]
    responder_convite(client, h, cliente["contato"]["id"], 2, comentario="Atrasou")
    caixa_memoria.clear()
    rodar()
    m, = emails_para("ana@alfa.com.br")
    token = _token(m.texto)
    # abrir só mostra
    r = client.get(f"{API}/publico/decisoes/{token}")
    assert r.status_code == 200, r.text
    corpo = r.json()
    assert (corpo["conta"], corpo["usuario"]) == ("Alfa Distribuidora", "Pessoa")
    assert corpo["decisao"]["situacao"] == "pendente" and corpo["decisao"]["pode_aceitar"]
    assert lista(client, h)["resumo"]["pendentes"] == 1
    # assinatura mexida
    falso = token[:-2] + ("AA" if not token.endswith("AA") else "BB")
    assert client.get(f"{API}/publico/decisoes/{falso}").status_code == 404
    assert client.post(f"{API}/publico/decisoes/{falso}/aceitar").status_code == 404
    caixa_memoria.clear()
    r = client.post(f"{API}/publico/decisoes/{token}/aceitar")
    assert r.status_code == 200, r.text
    x = r.json()["decisao"]
    assert (x["situacao"], x["decidida_por"], x["aceite"]) == ("executada", "Pessoa", "caso_a_caso")
    assert emails_para("rita@alfa.com.br")  # a Rita recebe a mensagem pronta para o WhatsApp
    r = client.post(f"{API}/publico/decisoes/{token}/aceitar")
    assert (r.status_code, r.json()["erro"]["codigo"]) == (409, "ja_decidida")
    eventos = client.get(f"{API}/auditoria", headers=h, params={"grupo": "decisoes"}).json()["itens"]
    assert eventos[0]["detalhe"]["origem"] == "email"
    # quem foi bloqueado não usa mais o link
    sql(dono, "update usuarios set situacao = 'bloqueado' where email = 'ana@alfa.com.br'")
    assert client.get(f"{API}/publico/decisoes/{token}").status_code == 404


def test_link_de_quem_perdeu_a_permissao(client, cliente, admin, dono):
    h = cliente["h"]
    g = membro(client, h, "gil@alfa.com.br", "gestor")
    responder_convite(client, h, cliente["contato"]["id"], 2)
    caixa_memoria.clear()
    rodar()
    m, = emails_para("gil@alfa.com.br")
    token = _token(m.texto)
    sql(dono, "delete from perfil_permissoes where conta_id = :c and perfil = 'gestor' and permissao = "
              "'decisoes.aceitar'", c=cliente["conta_id"])
    assert client.get(f"{API}/publico/decisoes/{token}").status_code == 404
    assert client.post(f"{API}/publico/decisoes/{token}/aceitar").status_code == 404
    assert g


def test_prestacao_de_contas_no_resumo_semanal_e_no_mensal(client, cliente, dono, monkeypatch):
    from toqqi.core.db import em_conta
    from toqqi.modulos.decisoes import servico as decisoes
    from toqqi.modulos.relatorios import emails as rel_emails
    from toqqi.modulos.relatorios import mensal

    h = cliente["h"]
    d = detrator(client, cliente)
    client.post(f"{API}/decisoes/{d['id']}/aceitar", headers=h)
    outro = criar_contato(client, h, nome="Bruno Dias", email="bruno@norte.com.br",
                          empresa_id=cliente["empresa"]["id"])
    responder_convite(client, h, outro["id"], 1)
    rodar()
    segunda_ = lista(client, h)["itens"][0]
    client.post(f"{API}/decisoes/{segunda_['id']}/recusar", headers=h, json={"motivo": "nao_prioridade"})
    sql(dono, """insert into notas_fiscais (conta_id, provedor, chave, cliente_externo, empresa_id, valor, emitida_em)
                 values (:c, 'bling', 'n1', 'bling:1', :e, 1200, :quando)""",
        c=cliente["conta_id"], e=cliente["empresa"]["id"], quando=segunda(10, mais_dias=3))
    fixar_relogio(monkeypatch, segunda(10, mais_dias=4))
    rodar()
    dia = segunda(10).date()
    with em_conta(cliente["conta_id"]) as s:
        p = decisoes.prestacao(s, dia, dia + timedelta(days=6))
        assunto, paragrafos = rel_emails._conteudo_resumo(s, cliente["conta_id"], dia)
    assert (p["total"], p["aceitas"], p["recusadas"]) == (2, 1, 1)
    assert p["resultados"]["voltaram"] == 1 and p["resultados"]["valor_recuperado"] == 6500
    frases = decisoes.frases_prestacao(p)
    assert frases[0] == "O Toqqi tomou 2 decisões: 1 aceita e 1 recusada."
    assert frases[1] == "Nos últimos 90 dias, 1 de 1 clientes voltaram a comprar (R$ 6.500/mês recuperados)."
    texto = " ".join(str(getattr(x, "texto", x)) for x in paragrafos)
    assert "O que o Toqqi decidiu e o que deu" in texto and "voltou a comprar em" in texto
    pdf = mensal.pdf_da_conta(cliente["conta_id"], dia.replace(day=1))
    from pypdf import PdfReader
    import io
    lido = " ".join(" ".join((pg.extract_text() or "").split()) for pg in PdfReader(io.BytesIO(pdf)).pages)
    assert "O que o Toqqi decidiu e o que deu" in lido and "Paula Lima" in lido
