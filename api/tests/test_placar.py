"""O placar completo (19/12/2026, claude/toqqi-oportunidades.md, prioridade 3): clientes recuperados na "Receita gerada
pelo Toqqi" (nota baixa, ação concluída e compra de novo, ao lado dos não tratados), a indicação que vira cliente pela
primeira nota fiscal e o custo por tema (o valor mensal das empresas com nota baixa que citam o tema)."""
from datetime import datetime, time, timedelta

from util import API, conta_pronta, criar_contato, criar_empresa, form_padrao, inserir_resposta, sql

from toqqi.core import relogio
from toqqi.modulos.conectores import notas


def _quando(dias_atras: int) -> datetime:
    return datetime.combine(relogio.hoje() - timedelta(days=dias_atras), time(10), tzinfo=relogio.FUSO)


def _nota(dono, conta_id, empresa_id, dias_atras, chave, cliente="bling:x"):
    sql(dono, "insert into notas_fiscais (conta_id, provedor, chave, cliente_externo, empresa_id, valor, emitida_em) "
              "values (:c, 'bling', :k, :x, :e, 100, :q)",
        c=conta_id, k=chave, x=cliente, e=empresa_id, q=_quando(dias_atras))


def _acao_concluida(dono, conta_id, empresa_id, dias_atras):
    sql(dono, "insert into acoes (conta_id, empresa_id, titulo, prioridade, situacao, concluida_em) "
              "values (:c, :e, 'Ligar', 'alta', 'concluida', :q)", c=conta_id, e=empresa_id, q=_quando(dias_atras))


def _conta(client):
    a = conta_pronta(client, "ana@alfa.com.br", empresa="Alfa")
    return a["h"], a["conta"]["id"], form_padrao(client, a["h"])["id"]


def test_clientes_recuperados(client, dono, relogio_estavel):
    h, cid, f = _conta(client)
    voltou = criar_empresa(client, h, "Voltou Tratada", valor_mensal="2000.00")
    sem_volta = criar_empresa(client, h, "Tratada Sem Volta", valor_mensal="700.00")
    sozinha = criar_empresa(client, h, "Voltou Sozinha", valor_mensal="900.00")
    aberta = criar_empresa(client, h, "Em Aberto", valor_mensal="300.00")
    nova = criar_empresa(client, h, "Nunca Comprou", valor_mensal="5000.00")
    for e in (voltou, sem_volta, sozinha, aberta, nova):
        c = criar_contato(client, h, empresa_id=e["id"])
        inserir_resposta(dono, cid, f, c, 3, relogio.hoje() - timedelta(days=80), comentario="Atrasou")
        if e is not nova:
            _nota(dono, cid, e["id"], 120, f"{e['id']}:antes")
    _acao_concluida(dono, cid, voltou["id"], 70)
    _nota(dono, cid, voltou["id"], 40, f"{voltou['id']}:volta")  # 30 dias depois da ação
    _acao_concluida(dono, cid, sem_volta["id"], 75)  # e nenhuma nota em 60 dias
    _nota(dono, cid, sozinha["id"], 50, f"{sozinha['id']}:volta")  # 30 dias depois da resposta, sem ação
    sql(dono, "update respostas set respondida_em = :q where empresa_id = :e", q=_quando(20), e=aberta["id"])

    p = client.get(f"{API}/crescimento/panorama", headers=h).json()
    assert p["receita"]["recuperada"] == 2000.0 and p["receita"]["total"] == 2000.0
    r = p["recuperacao"]
    assert (r["em_risco"], r["tratados"], r["voltaram"], r["recuperados"]) == (4, 2, 1, 1)
    assert (r["tratados_fechados"], r["nao_tratados"], r["nao_tratados_voltaram"], r["nao_tratados_fechados"]) == \
        (2, 2, 1, 1)  # "Em Aberto" ainda tem prazo para voltar: fora da taxa
    assert [i["empresa"]["nome"] for i in r["itens"]] == ["Voltou Tratada"]
    mes = relogio.hoje() - timedelta(days=80)
    assert next(m for m in p["meses"] if m["mes"] == mes.strftime("%Y-%m"))["recuperada"] == 2000.0

    resumo = client.get(f"{API}/crescimento/resumo", headers=h).json()
    assert resumo["recuperacao"] == {"empresas": 1, "receita": 2000.0}

    # perdida hoje: deixa de contar
    sql(dono, "update empresas set perdida_em = current_date, motivo_perda = 'preco', ativa = false where id = :e",
        e=voltou["id"])
    p = client.get(f"{API}/crescimento/panorama", headers=h).json()
    assert p["receita"]["recuperada"] == 0.0 and p["recuperacao"]["voltaram"] == 1


def test_sem_notas_nao_ha_recuperacao(client, dono, relogio_estavel):
    h, cid, f = _conta(client)
    p = client.get(f"{API}/crescimento/panorama", headers=h).json()
    assert p["recuperacao"] is None and p["receita"]["recuperada"] == 0.0


def test_indicacao_vira_cliente_pela_primeira_nota(client, dono, relogio_estavel):
    h, cid, f = _conta(client)

    def indicar(**corpo):
        r = client.post(f"{API}/crescimento/indicacoes", headers=h, json={"nome": "Pessoa", **corpo})
        assert r.status_code == 201, r.text
        sql(dono, "update indicacoes set criada_em = :q where id = :i", q=_quando(30), i=r.json()["id"])
        return r.json()["id"]

    por_email = indicar(email="bruno@beta.com.br")
    por_fone = indicar(telefone="5511987654321")
    por_nome = indicar(email="x@y.com.br", empresa="Padaria São João")
    antiga = indicar(email="cliente@antigo.com.br")  # a empresa já comprava antes da indicação
    sem_nota = indicar(email="ninguem@nada.com.br")

    beta = criar_empresa(client, h, "Beta", valor_mensal="1200.00")
    criar_contato(client, h, nome="Bruno", email="bruno@beta.com.br", empresa_id=beta["id"])
    gama = criar_empresa(client, h, "Gama")
    criar_contato(client, h, nome="Gil", telefone="(11) 98765-4321", empresa_id=gama["id"])
    padaria = criar_empresa(client, h, "PADARIA SAO JOAO", valor_mensal="400.00")
    antigo = criar_empresa(client, h, "Antigo", valor_mensal="800.00")
    criar_contato(client, h, nome="Ant", email="cliente@antigo.com.br", empresa_id=antigo["id"])
    sem = criar_empresa(client, h, "Sem Nota")
    criar_contato(client, h, nome="Nin", email="ninguem@nada.com.br", empresa_id=sem["id"])
    for e in (beta, gama, padaria):
        _nota(dono, cid, e["id"], 5, f"{e['id']}:1")
    _nota(dono, cid, antigo["id"], 60, f"{antigo['id']}:0")
    _nota(dono, cid, antigo["id"], 5, f"{antigo['id']}:1")

    assert notas.atualizar_conta(cid) >= 0
    lista = {i["id"]: i for i in client.get(f"{API}/crescimento/indicacoes", headers=h).json()["itens"]}
    assert (lista[por_email]["situacao"], lista[por_email]["valor_mensal"]) == ("cliente", 1200.0)
    assert lista[por_fone]["situacao"] == "cliente"
    assert (lista[por_nome]["situacao"], lista[por_nome]["valor_mensal"]) == ("cliente", 400.0)
    assert lista[antiga]["situacao"] == "nova" and lista[sem_nota]["situacao"] == "nova"
    (evento,), = sql(dono, "select detalhe from auditoria where detalhe->>'indicacao_id' = :i and detalhe ? 'pela'",
                     i=str(por_email))
    assert evento["pela"] == "nota_fiscal" and evento["empresa_id"] == beta["id"]
    # rodar de novo não muda nada
    notas.atualizar_conta(cid)
    assert len(sql(dono, "select 1 from auditoria where detalhe->>'pela' = 'nota_fiscal'")) == 3


def test_custo_por_tema(client, dono, relogio_estavel):
    h, cid, f = _conta(client)
    hoje = relogio.hoje()
    a = criar_empresa(client, h, "Alfa Ltda", valor_mensal="1000.00")
    b = criar_empresa(client, h, "Beta Ltda")
    c = criar_empresa(client, h, "Gama Ltda", valor_mensal="5000.00")
    for e, nota in ((a, 2), (a, 3), (b, 4), (c, 10)):
        inserir_resposta(dono, cid, f, criar_contato(client, h, empresa_id=e["id"]), nota, hoje - timedelta(days=3),
                         comentario="A entrega atrasou")
    temas = client.get(f"{API}/relatorios/temas", headers=h).json()["temas"]
    t = next(x for x in temas if x["mencoes"] == 4)
    assert t["em_risco"] == {"valor": 1000.0, "empresas": 2, "sem_valor": 1}  # Gama deu 10: fora
    assert all(x["em_risco"]["empresas"] == 0 for x in temas if x["mencoes"] == 0)
