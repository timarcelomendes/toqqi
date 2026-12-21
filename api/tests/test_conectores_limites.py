"""Correções antes de produção (20/12/2026): pausa do Bling (429) com tentativas limitadas, renovação do token do
Bling sem gastar o refresh token duas vezes, e o limite de consumo do Omie."""
import json

import httpx
import pytest
from test_etapa5j_bling import admin, falso  # noqa: F401 - fixtures

from toqqi.modulos.conectores import bling, omie


def _resp(status: int, corpo=None, headers=None) -> httpx.Response:
    return httpx.Response(status, content=json.dumps(corpo or {}).encode(), headers=headers or {},
                          request=httpx.Request("GET", "https://exemplo"))


@pytest.fixture
def sem_espera(monkeypatch):
    esperas = []
    monkeypatch.setattr(bling.time, "sleep", esperas.append)
    monkeypatch.setattr(omie.time, "sleep", esperas.append)
    return esperas


def test_bling_tenta_de_novo_quando_pede_pausa_e_depois_segue(monkeypatch, sem_espera):
    respostas = iter([_resp(429), _resp(429, headers={"Retry-After": "3"}), _resp(200, {"data": [1]})])
    monkeypatch.setattr(httpx, "get", lambda *a, **k: next(respostas))
    assert bling.pedir({"access": "x"}, "/contatos") == {"data": [1]}
    assert sem_espera == [1.0, 3.0]


def test_bling_desiste_depois_de_tres_pausas(monkeypatch, sem_espera):
    chamadas = []
    monkeypatch.setattr(httpx, "get", lambda *a, **k: chamadas.append(1) or _resp(429, headers={"Retry-After": "60"}))
    with pytest.raises(bling.ErroBling, match="pausa"):
        bling.pedir({"access": "x"}, "/contatos")
    assert len(chamadas) == 4 and sem_espera == [10.0, 10.0, 10.0]  # o Retry-After fica em no máximo 10 s


def test_omie_espera_quando_recusa_por_consumo(monkeypatch, sem_espera):
    respostas = iter([
        _resp(500, {"faultstring": "ERROR: Consumo redundante detectado. Aguarde 6 segundos e tente novamente."}),
        _resp(200, {"clientes_cadastro": [], "total_de_paginas": 1}),
    ])
    monkeypatch.setattr(httpx, "post", lambda *a, **k: next(respostas))
    omie.conferir({"app_key": "k", "app_secret": "s"})
    assert sem_espera == [6.0]


def test_omie_desiste_e_explica_quando_continua_bloqueado(monkeypatch, sem_espera):
    bloqueado = _resp(425, {"faultstring": "API bloqueada por consumo indevido"})
    monkeypatch.setattr(httpx, "post", lambda *a, **k: bloqueado)
    with pytest.raises(omie.ErroOmie, match="limite de consumo"):
        omie.conferir({"app_key": "k", "app_secret": "s"})
    assert sem_espera == [3.0, 8.0]


def test_omie_chave_errada_continua_dizendo_que_e_a_chave(monkeypatch, sem_espera):
    monkeypatch.setattr(httpx, "post", lambda *a, **k: _resp(500, {"faultstring": "app_key inválida"}))
    with pytest.raises(omie.ErroOmie, match="recusou as chaves"):
        omie.conferir({"app_key": "k", "app_secret": "s"})
    assert sem_espera == []


def test_bling_duas_renovacoes_gastam_o_refresh_token_uma_vez(client, dono, admin, falso, monkeypatch):  # noqa: F811
    """O aviso e a rodada diária pedem o token vencido ao mesmo tempo: só um renova; o outro espera a linha do
    conector e usa os tokens que o primeiro salvou (renovar de novo gastaria um refresh token já trocado)."""
    import threading
    import time as tempo

    from test_etapa5j_bling import _conectar

    from toqqi.modulos.conectores import servico_bling

    monkeypatch.setattr(bling, "trocar_codigo", lambda codigo: {"access": "a1", "refresh": "r1",
                                                               "expira": "2000-01-01T00:00:00+00:00"})
    _conectar(client, admin["h"])
    # a conexão já sincronizou (e renovou); volta o token para vencido, com o refresh token r1
    from toqqi.core.db import em_conta
    with em_conta(admin["conta"]["id"]) as s:
        c = servico_bling._obter(s)
        c.token_cifrado = servico_bling.cifrar(json.dumps({"access": "a1", "refresh": "r1",
                                                           "expira": "2000-01-01T00:00:00+00:00"}))
    usados = []

    def renovar(refresh):
        usados.append(refresh)
        tempo.sleep(0.4)  # a renovação demora: o segundo pedido chega no meio dela
        if refresh != "r1":
            raise bling.ErroBling("refresh token já usado")
        return {"access": "a2", "refresh": "r2", "expira": "2099-01-01T00:00:00+00:00"}

    monkeypatch.setattr(bling, "renovar", renovar)
    resultados = []

    def pedir():
        try:
            resultados.append(servico_bling._tokens_validos(admin["conta"]["id"])["access"])
        except Exception as e:  # o teste mostra o erro, se houver
            resultados.append(repr(e))

    a, b = threading.Thread(target=pedir), threading.Thread(target=pedir)
    a.start()
    tempo.sleep(0.1)
    b.start()
    a.join(5)
    b.join(5)
    assert (usados, resultados) == (["r1"], ["a2", "a2"])
