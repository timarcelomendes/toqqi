"""Notas fiscais dos ERPs (19/12/2026): o valor mensal automático das empresas pelas notas do Bling (aviso e histórico
dos últimos 12 meses), o valor digitado sempre vence (o gatilho desliga o automático), e a pesquisa adiada ("enviar
N dias depois da nota") no Bling e no Omie. O Bling é o falso de test_etapa5j_bling.py."""
from datetime import timedelta
from decimal import Decimal

from test_etapa5j_bling import _assinado, _conectar, admin, falso  # noqa: F401 - fixtures
from util import API, fixar_relogio, ligar_envios, sql

from toqqi import tarefas
from toqqi.core import relogio
from toqqi.core.email import caixa_memoria
from toqqi.modulos.conectores.notas import valor_mensal

URL_AVISO = f"{API}/publico/conectores/bling/aviso"


def _aviso(client, nota_id: int, contato: int = 9, valor=None, evento: str = "invoice.created", data: str | None = None):
    dados = {"id": nota_id, "numero": str(1000 + nota_id), "contato": {"id": contato}}
    if valor is not None:
        dados["valorNota"] = valor
    if data:
        dados["dataEmissao"] = data
    bruto, cab = _assinado({"eventId": f"ev{nota_id}", "event": evento, "companyId": "emp-123", "data": dados})
    assert client.post(URL_AVISO, content=bruto, headers=cab).status_code == 200


def _empresa(dono, codigo: str):
    linhas = sql(dono, "select id, valor_mensal, valor_mensal_auto from empresas where codigo_externo = :c", c=codigo)
    return linhas[0] if linhas else None


def test_conta_do_valor_mensal():
    agora = relogio.agora()
    assert valor_mensal(Decimal("900"), agora - timedelta(days=1), agora) == Decimal("300.00")  # no mínimo 3 meses
    assert valor_mensal(Decimal("1200"), agora - timedelta(days=150), agora) == Decimal("240.00")  # 5 meses
    assert valor_mensal(Decimal("2400"), agora - timedelta(days=364), agora) == Decimal("200.00")  # no máximo 12


def test_aviso_grava_a_nota_e_calcula_o_valor(client, dono, admin, falso):
    h = admin["h"]
    ligar_envios(client, h)
    _conectar(client, h)
    _aviso(client, 77, valor=900.5)
    assert [m.para for m in caixa_memoria][-1:] == ["novo@cliente.com.br"]  # a pesquisa saiu na hora (padrão)
    (nid, valor, cliente, empresa_id), = sql(dono, "select id, valor, cliente_externo, empresa_id from notas_fiscais")
    assert (valor, cliente) == (Decimal("900.50"), "bling:9") and empresa_id
    assert _empresa(dono, "bling:9")[1:] == (Decimal("300.17"), True)
    hist = sql(dono, "select tipo, origem from empresa_historico where empresa_id = :e order by id", e=empresa_id)
    assert hist[-1] == ("valor", "notas")
    # o mesmo aviso de novo não conta duas vezes; sem valor no aviso, o detalhe da nota é consultado
    _aviso(client, 77, valor=900.5)
    ha_seis_meses = (relogio.agora() - timedelta(days=180)).strftime("%Y-%m-%d %H:%M:%S")
    falso["detalhe_nota"]["78"] = {"valorNota": "299.50", "dataEmissao": ha_seis_meses}
    _aviso(client, 78)
    assert sql(dono, "select count(*), sum(valor) from notas_fiscais")[0] == (2, Decimal("1200.00"))
    assert _empresa(dono, "bling:9")[1] == Decimal("200.00")  # 1.200 em 6 meses desde a primeira nota


def test_valor_digitado_vence(client, dono, admin, falso):
    h = admin["h"]
    ligar_envios(client, h)
    _conectar(client, h)  # a sincronização cria "Mercado Azul" (bling:1) sem valor
    _aviso(client, 10, contato=1, valor=600)
    eid, valor, auto = _empresa(dono, "bling:1")
    assert (valor, auto) == (Decimal("200.00"), True)
    r = client.get(f"{API}/empresas/{eid}", headers=h).json()
    assert r["valor_mensal_auto"] is True
    # alguém muda o valor à mão: o automático desliga e as notas seguintes não mexem mais
    assert client.patch(f"{API}/empresas/{eid}", headers=h, json={"valor_mensal": 5000}).status_code == 200
    assert _empresa(dono, "bling:1")[1:] == (Decimal("5000.00"), False)
    _aviso(client, 11, contato=1, valor=900)
    assert _empresa(dono, "bling:1")[1:] == (Decimal("5000.00"), False)
    # salvar a empresa sem mudar o valor não desliga o automático de outra (o gatilho só olha mudança de valor)
    _aviso(client, 12, contato=2, valor=300)
    eid2 = _empresa(dono, "bling:2")[0]
    assert client.patch(f"{API}/empresas/{eid2}", headers=h, json={"nome": "Padaria Sol Ltda"}).status_code == 200
    assert _empresa(dono, "bling:2")[2] is True


def _lista_e_detalhe(falso, recurso: str, notas: list[dict]) -> None:
    """Como a API v3 do Bling: a lista (`GET /nfe`, `GET /nfce`) não traz `valorNota`; o valor só vem no detalhe."""
    falso["notas"][recurso] = [{k: v for k, v in n.items() if k != "valorNota"} for n in notas]
    for n in notas:
        falso["detalhe_nota"][str(n["id"])] = n


def test_historico_na_primeira_sincronizacao(client, dono, admin, falso):
    hoje = relogio.hoje().isoformat()
    _lista_e_detalhe(falso, "/nfe", [
        {"id": 501, "numero": "1", "contato": {"id": 1}, "valorNota": 1500, "situacao": 5, "dataEmissao": f"{hoje} 09:00:00"},
        {"id": 502, "numero": "2", "contato": {"id": 1}, "valorNota": 999, "situacao": 2, "dataEmissao": f"{hoje} 09:00:00"},
        {"id": 503, "numero": "3", "contato": {"id": 2}, "valorNota": 300, "situacao": 6, "dataEmissao": f"{hoje} 10:00:00"},
    ])
    _lista_e_detalhe(falso, "/nfce", [{"id": 601, "contato": {"id": 2}, "valorNota": 60, "situacao": 5,
                                       "dataEmissao": f"{hoje} 11:00:00"}])
    h = admin["h"]
    _conectar(client, h)  # a sincronização começa sozinha e traz o histórico
    assert sql(dono, "select chave from notas_fiscais order by chave") == [("nfce:601",), ("nfe:501",), ("nfe:503",)]
    assert _empresa(dono, "bling:1")[1:] == (Decimal("500.00"), True)  # a cancelada (situação 2) não conta
    assert _empresa(dono, "bling:2")[1:] == (Decimal("120.00"), True)
    assert client.get(f"{API}/integracoes/conectores", headers=h).json()["bling"]["notas_importadas"] == 3
    # o aviso de uma nota que já veio pelo histórico não conta de novo
    _aviso(client, 501, contato=1, valor=1500)
    assert sql(dono, "select count(*) from notas_fiscais")[0][0] == 3
    # o histórico é uma vez por conexão
    falso["notas"]["/nfe"].append({"id": 504, "contato": {"id": 1}, "situacao": 5, "dataEmissao": f"{hoje} 12:00:00"})
    assert client.post(f"{API}/integracoes/conectores/bling/sincronizar", headers=h).status_code == 202
    assert sql(dono, "select count(*) from notas_fiscais")[0][0] == 3


def test_valor_das_notas_vem_do_detalhe_aos_poucos(client, dono, admin, falso, monkeypatch):
    """0035: a lista do Bling não traz o valor. O primeiro lote sai na sincronização; o resto, na tarefa `conectores`
    (um lote por rodada). A nota que o detalhe mostra cancelada sai; a que o Bling não devolve não é pedida de novo."""
    from toqqi.modulos.conectores import servico_bling

    hoje = relogio.hoje()
    monkeypatch.setattr(servico_bling, "LOTE_VALORES", 2)
    lidas: list[str] = []
    original = falso["detalhe_nota"]

    def detalhe(tokens, recurso, nota_id):
        lidas.append(f"{recurso}:{nota_id}")
        return original.get(str(nota_id), {})

    from toqqi.modulos.conectores import bling
    monkeypatch.setattr(bling, "nota", detalhe)
    dia = lambda n: f"{(hoje - timedelta(days=n)).isoformat()} 10:00:00"  # noqa: E731
    _lista_e_detalhe(falso, "/nfe", [
        {"id": 701, "contato": {"id": 1}, "valorNota": 900, "situacao": 5, "dataEmissao": dia(1)},
        {"id": 702, "contato": {"id": 1}, "valorNota": 900, "situacao": 5, "dataEmissao": dia(31)},
        {"id": 703, "contato": {"id": 1}, "valorNota": 900, "situacao": 5, "dataEmissao": dia(61)},
        {"id": 704, "contato": {"id": 1}, "valorNota": 5000, "situacao": 5, "dataEmissao": dia(91)},
        {"id": 705, "contato": {"id": 1}, "situacao": 5, "dataEmissao": dia(121)},  # o Bling não devolve o detalhe
    ])
    original["704"] = {**original["704"], "situacao": 2}  # cancelada depois da lista
    del original["705"]
    _conectar(client, admin["h"])
    # na sincronização: as 2 mais novas ganham o valor
    assert lidas == ["/nfe:701", "/nfe:702"]
    assert sql(dono, "select chave, valor from notas_fiscais where valor is not null order by chave") == [
        ("nfe:701", Decimal("900.00")), ("nfe:702", Decimal("900.00"))]
    # a tarefa completa o resto, um lote por rodada
    def rodada() -> dict:
        return tarefas.executar("conectores")["conectores"]["notas_valores"]

    assert rodada() == {"lidas": 2, "completadas": 1, "removidas": 1}
    assert rodada() == {"lidas": 1, "completadas": 0, "removidas": 0}
    assert rodada() == {"lidas": 0, "completadas": 0, "removidas": 0}
    assert lidas == ["/nfe:701", "/nfe:702", "/nfe:703", "/nfe:704", "/nfe:705"]  # nenhuma pedida duas vezes
    assert sql(dono, "select chave from notas_fiscais order by chave") == [
        ("nfe:701",), ("nfe:702",), ("nfe:703",), ("nfe:705",)]  # a cancelada saiu
    # o valor mensal conta só as que têm valor: 3 x 900 desde a primeira (há 61 dias: 3 meses no mínimo)
    assert _empresa(dono, "bling:1")[1:] == (Decimal("900.00"), True)


def test_pesquisa_adiada(client, dono, admin, falso, monkeypatch):
    h = admin["h"]
    ligar_envios(client, h)
    _conectar(client, h)
    r = client.patch(f"{API}/integracoes/conectores/bling", headers=h, json={"dias_apos_nota": 5})
    assert r.status_code == 200 and r.json()["dias_apos_nota"] == 5 and r.json()["pesquisar_ao_faturar"] is True
    assert client.patch(f"{API}/integracoes/conectores/bling", headers=h, json={"dias_apos_nota": 4}).status_code == 422
    antes = len(caixa_memoria)
    _aviso(client, 90, valor=100)
    _aviso(client, 90, valor=100)  # repetido
    assert len(caixa_memoria) == antes  # nada saiu na hora
    (pesquisar_em, pesquisada), = sql(dono, "select pesquisar_em, pesquisada_em from notas_fiscais")
    assert pesquisada is None
    assert tarefas.executar("conectores")["conectores"]["notas"]["enviadas"] == 0  # ainda não é o dia
    fixar_relogio(monkeypatch, pesquisar_em + timedelta(minutes=1))
    assert tarefas.executar("conectores")["conectores"]["notas"]["enviadas"] == 1
    assert [m.para for m in caixa_memoria[antes:]] == ["novo@cliente.com.br"]
    assert tarefas.executar("conectores")["conectores"]["notas"]["enviadas"] == 0  # uma vez só
    # desligar a pesquisa antes do dia descarta a guardada
    _aviso(client, 91, valor=100)
    client.patch(f"{API}/integracoes/conectores/bling", headers=h, json={"pesquisar_ao_faturar": False})
    fixar_relogio(monkeypatch, pesquisar_em + timedelta(days=6))
    assert tarefas.executar("conectores")["conectores"]["notas"] == {"enviadas": 0, "descartadas": 1,
                                                                    "empresas_atualizadas": 0}
    assert client.get(f"{API}/integracoes/conectores", headers=h).json()["bling"]["dias_apos_nota"] == 5


def test_omie_aceita_o_atraso_so_dos_valores_da_lista(client, admin):
    h = admin["h"]
    assert client.patch(f"{API}/integracoes/conectores/omie", headers=h, json={"dias_apos_nota": 3}).status_code == 404
    assert client.patch(f"{API}/integracoes/conectores/omie", headers=h, json={"dias_apos_nota": 30}).status_code == 422
