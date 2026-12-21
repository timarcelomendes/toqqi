"""Etapa 5j, conector do Omie (o Omie é falso: as funções de `conectores.omie` são trocadas). Conectar (chaves
conferidas e cifradas, endereço do aviso estável ao reconectar), sincronizar (cliente → empresa + contato, inativo e
sem contato ficam de fora, sem duplicar) e o aviso de pedido faturado (pesquisa uma vez por pedido; aviso de outro
aplicativo, tópico fora da lista e segredo errado não fazem nada; cliente ainda não sincronizado é consultado)."""
import pytest
from util import API, conta_pronta, form_padrao, ligar_envios, membro, sql

from toqqi.core.email import caixa_memoria
from toqqi.modulos.conectores import omie

CHAVES = {"app_key": "1234567890123", "app_secret": "segredo-do-app-omie-abc"}
CLIENTES = [
    {"codigo_cliente_omie": 101, "razao_social": "Mercado Azul Ltda", "nome_fantasia": "Mercado Azul",
     "cnpj_cpf": "11.222.333/0001-81", "email": "compras@azul.com.br; outro@azul.com.br", "contato": "Ana Azul",
     "inativo": "N"},
    {"codigo_cliente_omie": 102, "razao_social": "Padaria Sol", "telefone1_ddd": "11", "telefone1_numero": "98765-4321",
     "inativo": "N"},
    {"codigo_cliente_omie": 103, "razao_social": "Antiga SA", "email": "x@antiga.com.br", "inativo": "S"},
    {"codigo_cliente_omie": 104, "razao_social": "Sem Contato Ltda", "inativo": "N"},
]


@pytest.fixture
def falso(monkeypatch):
    estado = {"ok": True, "consultas": [], "notas": [], "pedidos_notas": []}

    def conferir(chaves):
        if not estado["ok"]:
            raise omie.ErroOmie("O Omie recusou as chaves.")

    def cliente(chaves, codigo):
        estado["consultas"].append(codigo)
        return {"codigo_cliente_omie": int(codigo), "nome_fantasia": "Cliente Novo", "email": "novo@cliente.com.br"}

    monkeypatch.setattr(omie, "conferir", conferir)
    monkeypatch.setattr(omie, "clientes", lambda chaves, maximo: iter(CLIENTES))
    monkeypatch.setattr(omie, "cliente", cliente)

    def pagina_notas(chaves, de, ate, pagina):  # 2 por página
        estado["pedidos_notas"].append((de, ate, pagina))
        todas = estado["notas"]
        return todas[(pagina - 1) * 2:pagina * 2], max(1, -(-len(todas) // 2))

    monkeypatch.setattr(omie, "pagina_notas", pagina_notas)
    return estado


def _nf(nid, cliente, valor, emissao, **ide):
    return {"ide": {"nNF": str(nid), "dEmi": emissao, "tpNF": "1", "tpAmb": "1", "finNFe": "1", **ide},
            "compl": {"nIdNF": nid}, "nfDestInt": {"nCodCli": cliente}, "total": {"ICMSTot": {"vNF": valor}}}


@pytest.fixture
def admin(client):
    return conta_pronta(client, "ana@alfa.com.br", empresa="Alfa")


def _conectar(client, h, **corpo):
    return client.put(f"{API}/integracoes/conectores/omie", headers=h, json={**CHAVES, **corpo})


def test_conectar_e_endereco_estavel(client, dono, admin, falso):
    h = admin["h"]
    r = _conectar(client, h)
    assert r.status_code == 200, r.text
    url = r.json()["url_aviso"]
    assert "/api/v1/publico/conectores/omie/" in url and "VendaProduto.Faturada" in r.json()["eventos"]
    (cifrado,), = sql(dono, "select token_cifrado from conectores where provedor = 'omie'")
    assert CHAVES["app_secret"] not in cifrado
    assert _conectar(client, h).json()["url_aviso"] == url  # reconectar não troca o endereço já cadastrado no Omie
    falso["ok"] = False
    assert _conectar(client, h).status_code == 502
    gestor = membro(client, h, "gil@alfa.com.br", perfil="gestor")
    assert _conectar(client, gestor["h"]).status_code == 403


def test_sincronizar(client, dono, admin, falso):
    h = admin["h"]
    _conectar(client, h)
    r = client.post(f"{API}/integracoes/conectores/omie/sincronizar", headers=h)
    assert r.status_code == 200, r.text
    assert r.json() == {"empresas_novas": 3, "empresas_existentes": 0, "contatos_novos": 2, "contatos_existentes": 0,
                        "sem_email_ou_telefone": 1, "inativos": 1, "limite_do_plano": False, "cortado": False,
                        "notas_novas": 0, "notas_lendo": False}
    linhas = sql(dono, "select c.nome, c.email, c.telefone, e.nome, e.documento from contatos c "
                       "join empresas e on e.id = c.empresa_id order by c.nome")
    assert [tuple(x)[:2] + (tuple(x)[3], tuple(x)[4]) for x in linhas] == [
        ("Ana Azul", "compras@azul.com.br", "Mercado Azul", "11222333000181"),
        ("Padaria Sol", None, "Padaria Sol", None)]
    r = client.post(f"{API}/integracoes/conectores/omie/sincronizar", headers=h).json()
    assert (r["empresas_novas"], r["contatos_novos"], r["contatos_existentes"]) == (0, 0, 2)


def test_pedido_faturado(client, dono, admin, falso):
    h = admin["h"]
    form_padrao(client, h)
    ligar_envios(client, h)
    url = _conectar(client, h).json()["url_aviso"]
    caminho = "/api/v1" + url.split("/api/v1", 1)[1]
    client.post(f"{API}/integracoes/conectores/omie/sincronizar", headers=h)
    aviso = {"topic": "VendaProduto.Faturada", "appKey": CHAVES["app_key"], "messageId": "m1",
             "event": {"idPedido": 555, "idCliente": 101}}
    antes = len(caixa_memoria)
    assert client.post(caminho, json=aviso).status_code == 200
    assert [m.para for m in caixa_memoria[antes:]] == ["compras@azul.com.br"]
    assert client.post(caminho, json=aviso).status_code == 200  # repetido: não manda de novo
    for outro in ({**aviso, "appKey": "outro"}, {**aviso, "topic": "Produto.Alterado"}, {"topic": "x"}):
        client.post(caminho, json=outro)
    client.post(f"{API}/publico/conectores/omie/errado", json=aviso)
    assert len(caixa_memoria) == antes + 1
    (ref,), = sql(dono, "select referencia from convites")
    assert ref == "Pedido 555"
    # cliente ainda não sincronizado: consulta no Omie e cria o contato
    novo = {**aviso, "event": {"idPedido": 556, "idCliente": 900}}
    client.post(caminho, json=novo)
    assert falso["consultas"] == ["900"] and caixa_memoria[-1].para == "novo@cliente.com.br"
    # desligado: nada
    client.patch(f"{API}/integracoes/conectores/omie", headers=h, json={"pesquisar_ao_faturar": False})
    client.post(caminho, json={**aviso, "event": {"idPedido": 557, "idCliente": 101}})
    assert caixa_memoria[-1].para == "novo@cliente.com.br" and len(caixa_memoria) == antes + 2


def test_desconectar(client, dono, admin, falso):
    h = admin["h"]
    _conectar(client, h)
    assert client.delete(f"{API}/integracoes/conectores/omie", headers=h).status_code == 204
    assert sql(dono, "select count(*) from conectores")[0][0] == 0
    assert client.get(f"{API}/integracoes/conectores", headers=h).json()["omie"] == {"conectado": False}


def test_pedido_faturado_adiado(client, dono, admin, falso, monkeypatch):
    """19/12/2026: com "enviar N dias depois", a pesquisa fica guardada e a tarefa `conectores` manda no dia."""
    from datetime import timedelta

    from util import fixar_relogio

    from toqqi import tarefas

    h = admin["h"]
    form_padrao(client, h)
    ligar_envios(client, h)
    url = _conectar(client, h).json()["url_aviso"]
    caminho = "/api/v1" + url.split("/api/v1", 1)[1]
    client.post(f"{API}/integracoes/conectores/omie/sincronizar", headers=h)
    r = client.patch(f"{API}/integracoes/conectores/omie", headers=h, json={"dias_apos_nota": 3})
    assert r.json()["dias_apos_nota"] == 3 and r.json()["pesquisar_ao_faturar"] is True
    aviso = {"topic": "VendaProduto.Faturada", "appKey": CHAVES["app_key"], "messageId": "m1",
             "event": {"idPedido": 555, "idCliente": 101}}
    antes = len(caixa_memoria)
    client.post(caminho, json=aviso)
    client.post(caminho, json=aviso)  # repetido
    assert len(caixa_memoria) == antes
    (quando,), = sql(dono, "select pesquisar_em from notas_fiscais where provedor = 'omie'")
    fixar_relogio(monkeypatch, quando + timedelta(minutes=1))
    assert tarefas.executar("conectores")["conectores"]["notas"]["enviadas"] == 1
    assert [m.para for m in caixa_memoria[antes:]] == ["compras@azul.com.br"]
    # reconectar (trocar as chaves) não perde o atraso
    assert _conectar(client, h).json()["dias_apos_nota"] == 3


def test_notas_do_omie_dao_o_valor_mensal(client, dono, admin, falso, monkeypatch):
    """21/12/2026: as NF-e de saída dos últimos 12 meses entram ao sincronizar e dão o valor mensal automático; a
    entrada, a de teste e a devolução não contam; a cancelada sai; o histórico grande continua na tarefa."""
    from datetime import date, timedelta

    from toqqi import tarefas
    from toqqi.core import relogio
    from toqqi.modulos.conectores import servico_omie

    h = admin["h"]
    _conectar(client, h)
    hoje = relogio.hoje()
    dia = (hoje - timedelta(days=100)).strftime("%d/%m/%Y")
    falso["notas"] = [_nf(1, 101, "1500.00", dia), _nf(2, 101, "1500.00", dia), _nf(3, 101, "999", dia, tpNF="0"),
                      _nf(4, 101, "999", dia, tpAmb="2"), _nf(5, 101, "999", dia, finNFe="4"), _nf(6, 0, "999", dia)]
    monkeypatch.setattr(servico_omie, "PAGINAS_NOTAS", 2)  # 3 páginas: a última fica para a tarefa
    r = client.post(f"{API}/integracoes/conectores/omie/sincronizar", headers=h).json()
    assert (r["notas_novas"], r["notas_lendo"]) == (2, True)
    assert falso["pedidos_notas"][0] == (hoje - timedelta(days=365), hoje, 1)
    # 3000 em ~4 meses (100 dias) → 750 por mês
    assert sql(dono, "select valor_mensal::text, valor_mensal_auto from empresas where codigo_externo = 'omie:101'"
               )[0] == ("750.00", True)
    assert tarefas.executar("conectores")["conectores"]["omie_notas"] == {"contas": 1, "novas": 0}
    assert sql(dono, "select opcoes->>'notas_ate', opcoes ? 'notas_lendo' from conectores where provedor = 'omie'"
               )[0] == (hoje.isoformat(), False)
    # depois: só desde a última leitura (com folga), e a nota cancelada sai
    falso["pedidos_notas"].clear()
    falso["notas"] = [_nf(2, 101, "1500.00", dia, dCan=dia)]
    r = client.post(f"{API}/integracoes/conectores/omie/sincronizar", headers=h).json()
    assert falso["pedidos_notas"] == [(hoje - timedelta(days=3), hoje, 1)] and r["notas_lendo"] is False
    assert sql(dono, "select count(*) from notas_fiscais where provedor = 'omie'")[0][0] == 1
    assert sql(dono, "select valor_mensal::text from empresas where codigo_externo = 'omie:101'")[0][0] == "375.00"
    assert isinstance(hoje, date)


def test_notas_do_omie_falha_nao_derruba_os_clientes(client, dono, admin, falso, monkeypatch):
    h = admin["h"]
    _conectar(client, h)

    def recusar(*a):
        raise omie.ErroOmie("O Omie pediu uma pausa (limite de consumo da API). Tente de novo em 1 minuto.")

    monkeypatch.setattr(omie, "pagina_notas", recusar)
    r = client.post(f"{API}/integracoes/conectores/omie/sincronizar", headers=h)
    assert r.status_code == 200 and r.json()["contatos_novos"] == 2 and r.json()["notas_lendo"] is True
    assert "as notas não vieram" in client.get(f"{API}/integracoes/conectores", headers=h).json()["omie"]["erro"]


def test_nota_da_lista_le_os_campos_do_omie():
    n = omie.nota_da_lista(_nf(77, 9, "1234,5", "05/03/2026"))
    assert n["chave"] == "nfe:77" and n["cliente"] == "9" and str(n["valor"]) == "1234.50"
    assert n["emitida_em"].date().isoformat() == "2026-03-05" and n["cancelada"] is False
    sem_id = _nf(0, 9, "10", "05/03/2026", serie="2", mod="55") | {"compl": {}}
    assert omie.nota_da_lista(sem_id)["chave"] == "nfe:55-2-0"
