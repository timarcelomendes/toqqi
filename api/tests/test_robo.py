"""O robô dentro da API (toqqi/robo.py) e o toque que nasce na hora (decisoes/na_hora.py)."""
import asyncio

import pytest
from sqlalchemy import text
from util import API, conta_pronta, criar_contato, criar_empresa, criar_responsavel, emails_para, fixar_relogio
from util import responder_convite, segunda

from toqqi import robo, tarefas
from toqqi.core.config import config
from toqqi.core.db import engine


@pytest.fixture
def cliente(client, monkeypatch):
    monkeypatch.setattr(config(), "TOQUE_NA_HORA", True)
    fixar_relogio(monkeypatch, segunda(10))
    h = conta_pronta(client, "ana@alfa.com.br", empresa="Alfa Distribuidora")["h"]
    rita = criar_responsavel(client, h, "Rita Gomes", email="rita@alfa.com.br")
    e = criar_empresa(client, h, "Atacado Norte", responsavel_id=rita["id"], valor_mensal="6500.00")
    c = criar_contato(client, h, nome="Paula Lima", email="paula@norte.com.br", telefone="11988887777", empresa_id=e["id"])
    return {"h": h, "contato": c}


def pendentes(client, h) -> list:
    return client.get(f"{API}/decisoes", headers=h, params={"aba": "pendentes"}).json()["itens"]


def test_uma_rodada_por_vez(client, monkeypatch):
    chamadas = []
    monkeypatch.setattr(tarefas, "executar", lambda qual: chamadas.append(qual) or {"ok": 1})
    with engine().connect() as c:  # outra instância está no meio de uma rodada
        c.execute(text("select pg_advisory_lock(hashtextextended(:k, 0))"), {"k": robo.TRAVA})
        assert robo.rodada() == {"ocupado": True} and chamadas == []
        monkeypatch.setattr(config(), "TAREFAS_TOKEN", "t" * 20)
        r = client.post(f"{API}/interno/tarefas", headers={"X-Tarefas-Token": "t" * 20})
        assert r.status_code == 200 and r.json() == {"ocupado": True}
        c.execute(text("select pg_advisory_unlock_all()"))
    assert robo.rodada() == {"ok": 1} and robo.rodada() == {"ok": 1}  # a trava se solta depois de cada rodada
    assert chamadas == ["tudo", "tudo"]


def test_o_laco_passa_de_novo_mesmo_com_erro(monkeypatch):
    voltas, esperas = [], []

    def rodada():
        voltas.append(1)
        if len(voltas) == 1:
            raise RuntimeError("banco fora do ar")

    async def dormir(segundos):
        esperas.append(segundos)
        if len(esperas) == 4:
            raise asyncio.CancelledError

    monkeypatch.setattr(config(), "ROBO_MINUTOS", 10)
    monkeypatch.setattr(robo, "rodada", rodada)
    monkeypatch.setattr(robo.asyncio, "sleep", dormir)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(robo.morar())
    assert len(voltas) == 3 and esperas == [robo.PRIMEIRA, 600, 600, 600]


def test_a_saude_mostra_o_robo(client, monkeypatch):
    assert "robo" not in client.get(f"{API}/saude").json()  # desligado: nada a mostrar
    monkeypatch.setattr(config(), "ROBO_MINUTOS", 10)
    monkeypatch.setattr(robo, "_ultima", None)
    assert client.get(f"{API}/saude").json()["robo"] == {"minutos": 10, "ultima": None}
    monkeypatch.setattr(tarefas, "executar", lambda qual: {})
    robo.rodada()
    assert client.get(f"{API}/saude").json()["robo"]["ultima"] is not None


def test_a_nota_baixa_vira_toque_na_hora_e_avisa_o_gestor(client, cliente):
    responder_convite(client, cliente["h"], cliente["contato"]["id"], 3, comentario="A entrega atrasou de novo")
    d, = pendentes(client, cliente["h"])  # sem nenhuma rodada das tarefas
    assert d["tipo"] == "retorno_detrator" and d["empresa"]["nome"] == "Atacado Norte" and not d["escrevendo"]
    assert [m.assunto for m in emails_para("ana@alfa.com.br") if "decisão" in m.assunto] == [
        "1 decisão para você (R$ 6.500/mês em jogo)"]
    assert tarefas.executar("decisoes")["decisoes"]["criadas"] == 0  # a rodada não repete


def test_nota_alta_nao_gera_e_de_noite_o_email_espera(client, cliente, monkeypatch):
    responder_convite(client, cliente["h"], cliente["contato"]["id"], 10)
    assert pendentes(client, cliente["h"]) == []
    fixar_relogio(monkeypatch, segunda(22))
    responder_convite(client, cliente["h"], cliente["contato"]["id"], 2)
    assert len(pendentes(client, cliente["h"])) == 1
    assert not [m for m in emails_para("ana@alfa.com.br") if "decisão" in m.assunto]


def test_um_erro_no_toque_nao_estraga_a_resposta(client, cliente, monkeypatch):
    from toqqi.modulos.decisoes import geracao

    def quebra(conta_id):
        raise RuntimeError("falhou")

    monkeypatch.setattr(geracao, "gerar_conta", quebra)
    responder_convite(client, cliente["h"], cliente["contato"]["id"], 1)
    monkeypatch.undo()
    fixar_relogio(monkeypatch, segunda(11))
    assert tarefas.executar("decisoes")["decisoes"]["criadas"] == 1  # a rodada seguinte faz
