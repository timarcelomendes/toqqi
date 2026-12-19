"""Cliente sumindo (19/12/2026, claude/toqqi-oportunidades.md, prioridade 2): o ritmo de compra pelas notas fiscais do
ERP entra na saúde (critério Compras, 15 pontos, nota reescalada para 0–100), aparece também sem dados de pesquisa,
e o Início lista quem parou de comprar no ritmo de sempre, com a nota baixa recente primeiro."""
from datetime import date, datetime, time, timedelta

from util import API, conta_pronta, criar_contato, criar_empresa, form_padrao, inserir_resposta, sql

from toqqi.core import relogio
from toqqi.modulos.saude.regras import Sinais, calcular, ritmo

D = date(2026, 12, 19)


def _ritmo(n, primeira_dias, ultima_dias):
    return ritmo(Sinais(compras=(n, D - timedelta(days=primeira_dias), D - timedelta(days=ultima_dias))), D)


def test_ritmo():
    assert _ritmo(2, 60, 1) is None  # menos de 3 dias de compra: sem ritmo
    r = _ritmo(5, 100, 20)  # 80 dias, 4 intervalos de 20
    assert (r["situacao"], r["intervalo"], r["dias_sem_compra"]) == ("em_dia", 20, 20)
    assert _ritmo(5, 111, 31)["situacao"] == "sumindo"  # 31 > 1,5 × 20
    assert _ritmo(5, 141, 61)["situacao"] == "parou"  # 61 > 3 × 20 e >= 45 dias
    assert _ritmo(10, 12, 3)["intervalo"] == 7  # compra todo dia: o intervalo mínimo é 7
    assert _ritmo(10, 30, 22)["situacao"] == "sumindo"  # 22 > 3 × 7, mas menos de 45 dias: ainda não "parou"


def test_criterio_compras_e_nota_reescalada():
    base = dict(nps_j=(4, 2, 0), nps_anterior=(2, 1, 1), convidados=4, convidados_responderam=3, tem_decisor=True,
                decisor_j=("promotor", 9, date(2026, 8, 12)), respondeu_alguma_vez=True)
    sem = calcular(Sinais(**base), D)
    assert (sem["nota"], sem["compras"]) == (89, None)  # sem notas: igual a antes
    em_dia = calcular(Sinais(**base, compras=(5, D - timedelta(days=100), D - timedelta(days=10))), D)
    assert em_dia["nota"] == round((89 + 15) * 100 / 115)
    parou = calcular(Sinais(**base, compras=(5, D - timedelta(days=200), D - timedelta(days=120))), D)
    c = next(x for x in parou["criterios"] if x["criterio"] == "compras")
    assert (c["pontos"], c["maximo"], c["tom"]) == (0, 15, "negativo")
    assert c["texto"] == "Parou de comprar: 120 dias sem comprar (costuma comprar a cada 20 dias)"
    assert parou["porques"][0]["texto"] == c["texto"]
    assert parou["nota"] == round(89 * 100 / 115) and parou["faixa"] == "saudavel"
    # sem dados de pesquisa: a faixa continua "Sem dados", mas o ritmo vem junto
    r = calcular(Sinais(compras=(4, D - timedelta(days=150), D - timedelta(days=90))), D)
    assert r["faixa"] == "sem_dados" and r["compras"]["situacao"] == "parou"


def _nota(dono, conta_id, empresa_id, dias_atras, chave):
    quando = datetime.combine(relogio.hoje() - timedelta(days=dias_atras), time(10), tzinfo=relogio.FUSO)
    sql(dono, "insert into notas_fiscais (conta_id, provedor, chave, cliente_externo, empresa_id, valor, emitida_em) "
              "values (:c, 'bling', :k, 'bling:x', :e, 100, :q)", c=conta_id, k=chave, e=empresa_id, q=quando)


def test_inicio_lista_quem_sumiu(client, dono):
    a = conta_pronta(client, "ana@alfa.com.br", empresa="Alfa")
    h, cid = a["h"], a["conta"]["id"]
    f = form_padrao(client, h)["id"]
    hoje = relogio.hoje()
    grande = criar_empresa(client, h, nome="Grande Sumida", valor_mensal="9000.00")
    insatisfeita = criar_empresa(client, h, nome="Insatisfeita", valor_mensal="2100.00")
    em_dia = criar_empresa(client, h, nome="Em Dia", valor_mensal="500.00")
    for empresa, dias in ((grande, (150, 130, 110, 90)), (insatisfeita, (110, 90, 70, 50)), (em_dia, (60, 40, 20, 5))):
        for i, d in enumerate(dias):
            _nota(dono, cid, empresa["id"], d, f"{empresa['id']}:{i}")
    contato = criar_contato(client, h, empresa_id=insatisfeita["id"])
    inserir_resposta(dono, cid, f, contato, 4, hoje - timedelta(days=30), comentario="A entrega atrasou de novo")

    c = client.get(f"{API}/painel/saude", headers=h).json()["sumindo"]
    assert (c["empresas"], c["receita"], c["parou"]) == (2, 11100.0, 1)
    assert [i["empresa"]["nome"] for i in c["itens"]] == ["Insatisfeita", "Grande Sumida"]  # a nota baixa primeiro
    i = c["itens"][0]
    assert (i["situacao"], i["dias_sem_compra"], i["intervalo"]) == ("sumindo", 50, 20)
    assert (i["detrator"]["nota"], i["detrator"]["comentario"]) == (4, "A entrega atrasou de novo")
    assert c["itens"][1]["situacao"] == "parou" and c["itens"][1]["detrator"] is None

    d = client.get(f"{API}/empresas/{grande['id']}/saude", headers=h).json()["saude"]
    assert d["compras"]["situacao"] == "parou" and d["faixa"] == "sem_dados"
    d = client.get(f"{API}/empresas/{insatisfeita['id']}/saude", headers=h).json()["saude"]
    textos = [p["texto"] for p in d["porques"]]
    assert textos[0] == "NPS −100 nos últimos 6 meses (1 resposta)"  # o que mais pesa vem primeiro
    assert "Comprando menos: 50 dias sem comprar (costuma comprar a cada 20 dias)" in textos
