"""Conta de demonstração (docs/api-demonstracao.md): uma empresa inventada, a Distribuidora Aurora, com seis meses de
vida, para a equipe Toqqi testar e mostrar o produto. Só superadmin entra, sem senha (`entrar`), numa sessão separada.

- Uma conta só (`contas.demonstracao`, índice único). Os dados são refeitos na primeira entrada de cada dia, para as
  datas nunca envelhecerem (as decisões vencem e as notas paradas há 7 dias calam a leitura das compras), ou quando
  alguém pede (`recomecar`). Refazer apaga a conta e cria outra, na mesma transação: ou troca tudo, ou nada muda.
- Nada sai de verdade: `core.email` não chama o provedor em nome desta conta, os endereços usam o domínio reservado
  `.example` e os telefones começam com 90000, que não é faixa de celular em uso.
- As decisões que esperam o aceite não são inventadas aqui: saem do mesmo `gerar` que roda para os clientes, lendo as
  respostas e as notas que este arquivo grava.
"""
import hashlib
import random
import secrets
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.auditoria import registrar
from toqqi.core.db import em_conta, modo_sistema, travar
from toqqi.core.deps import Contexto
from toqqi.core.permissoes import semear_padrao
from toqqi.core.security import gerar_hash
from toqqi.modelos import (
    Acao,
    Conta,
    Contato,
    Conversa,
    ConversaCliente,
    Convite,
    Decisao,
    Empresa,
    Envio,
    Formulario,
    Indicacao,
    NotaFiscal,
    Responsavel,
    Resposta,
    Segmento,
    Usuario,
)
from toqqi.modulos.acesso import servico as acesso
from toqqi.modulos.acesso import termos
from toqqi.modulos.acoes import automatica
from toqqi.modulos.conversas import textos
from toqqi.modulos.decisoes import geracao
from toqqi.modulos.envios import configuracao as config_envios
from toqqi.modulos.formularios.semear import semear_conta
from toqqi.modulos.formularios.validacao import grupo_da_nota
from toqqi.modulos.imas import servico as imas
from toqqi.modulos.plataforma.servico import apagar_conta
from toqqi.modulos.respostas.registro import atualizar_ultima_nota, temas_da_resposta

NOME = "Distribuidora Aurora"
EMAIL = "demonstracao@aurora.example"
SESSAO_MINUTOS = 480
TRAVA = "conta_demonstracao"

EQUIPE = ("Carla Mendonça", "Felipe Araújo", "Ana Beatriz Rocha")
SEGMENTOS = ("Supermercados", "Restaurantes", "Padarias", "Farmácias")
PERGUNTA = "De 0 a 10, quanto você recomendaria a {empresa}?"

# (empresa, segmento, vendedor, compra por mês, dias entre compras, contato principal, segundo contato)
CLIENTES = (
    ("Embalagens Meia Ponte", 0, 0, 31200, 7, "Marcos Teles", "Renata Alves"),
    ("Mercado Central", 0, 2, 12400, 6, "Joana Prates", "Davi Lopes"),
    ("Rede Compre Bem", 0, 1, 18900, 5, "Sílvia Moura", "Caio Nunes"),
    ("Supermercado Vale Verde", 0, 0, 14600, 7, "Bruno Dias", "Lívia Ramos"),
    ("Mercado Bom Preço", 0, 2, 3300, 8, "Túlio Barros", "Helena Pinto"),
    ("Atacado Norte", 0, 1, 22300, 6, "Paula Lima", "Otávio Reis"),
    ("Pequi Marista", 1, 1, 6400, 10, "Lúcia Prado", "Igor Sales"),
    ("Empório Goiás", 1, 2, 6000, 7, "João Melo", "Nair Campos"),
    ("Buffet Águas Claras", 1, 0, 2200, 9, "Vera Cunha", "Hugo Leal"),
    ("Restaurante Ipê", 1, 1, 4800, 7, "Sandro Rios", "Mirela Costa"),
    ("Cantina da Praça", 1, 2, 2700, 9, "Elisa Fontes", "Raul Matos"),
    ("Churrascaria Boiadeiro", 1, 0, 9100, 6, "Neto Farias", "Cíntia Luz"),
    ("Padaria Sol", 2, 0, 2100, 7, "Lia Souza", "Artur Gama"),
    ("Padaria Trigo Bom", 2, 1, 3300, 7, "Edson Vaz", "Marta Freire"),
    ("Confeitaria Doce Lar", 2, 2, 1900, 10, "Bianca Reis", "Joel Prado"),
    ("Pães da Vila", 2, 0, 2600, 8, "Rute Amaral", "Danilo Sá"),
    ("Farmácia Vida", 3, 1, 4400, 8, "César Brito", "Olga Teixeira"),
    ("Drogaria Bem-Estar", 3, 2, 3700, 9, "Iara Pires", "Wilson Neves"),
    ("Farmácia São Lucas", 3, 0, 2900, 10, "Gilda Torres", "Max Vieira"),
    ("Drogaria Avenida", 3, 1, 4100, 8, "Tomás Kauer", "Zélia Porto"),
)
# Pararam há mais de quatro meses e não voltaram: (…, motivo da perda, dias desde a última compra)
PERDIDOS = (
    ("Mercadinho do Lago", 0, 1, 1700, 9, "Alan Guedes", "concorrente", 172),
    ("Pizzaria Forno Alto", 1, 0, 2400, 8, "Dora Leme", "atendimento", 176),
    ("Lanchonete Ponto Certo", 1, 2, 1300, 9, "Saulo Braga", "preco", 168),
    ("Padaria Estrela", 2, 1, 1600, 10, "Ivone Maia", "concorrente", 181),
    ("Farmácia Popular do Sul", 3, 0, 2000, 9, "Rui Castro", "atendimento", 174),
    ("Bar do Porto", 1, 1, 1500, 9, "Lauro Pena", "encerrou", 179),
)
PAROU, CAIU, EM_RISCO, RESOLVIDO = "Pequi Marista", "Empório Goiás", "Embalagens Meia Ponte", "Restaurante Ipê"
# A nota de cada mês, do mais antigo (cinco meses atrás) ao atual: (promotores, neutros, detratores) → NPS
MESES = ((8, 5, 4), (9, 4, 5), (8, 3, 4), (9, 3, 4), (10, 3, 4), (9, 4, 3))  # 24, 22, 27, 31, 35, 38
# Quem hoje reclama da entrega já elogiou e já tinha avisado: (mês, resposta do mês) → (contato, o que disse). As notas
# são as que o sorteio deu: um promotor no primeiro mês e um neutro dois meses atrás.
LEMBRANCAS = {(0, 0): (0, "A vendedora conhece o meu negócio e acerta no pedido."),
              (3, 9): (1, "Bom fornecedor, mas a entrega podia ser mais rápida.")}
COMBINADO = "Carla combinou entrega fixa às terças."
# Quem voltou a comprar depois de uma conversa: (empresa, meses atrás). Cada uma vale a compra mensal dela.
VOLTARAM = (("Padaria Sol", 5), ("Buffet Águas Claras", 4), ("Mercado Bom Preço", 3), ("Padaria Trigo Bom", 2),
            ("Cantina da Praça", 1), ("Farmácia Vida", 0))

# O que chegou pelo ímã de cada um (docs/api-imas.md): (empresa, carinha, dias atrás, o recado, quem escreveu). O de
# hoje, do Empório Goiás, é o que espera um toque.
IMAS = (("Churrascaria Boiadeiro", "feliz", 3, "Chegou antes das 7h, como combinado. Valeu!", "Neto"),
        ("Supermercado Vale Verde", "feliz", 11, "", None),
        ("Farmácia Vida", "feliz", 16, "A troca do lote foi rápida.", "Olga"),
        ("Drogaria Bem-Estar", "feliz", 24, "", None),
        ("Mercado Central", "feliz", 33, "O motorista é muito educado.", "Joana"),
        ("Pães da Vila", "feliz", 47, "", None))
RECADO = "Veio faltando uma caixa no pedido de ontem, e o cliente do salão está esperando."
# Clientes que já conhecem uma segunda pessoa da equipe (docs/api-ritmo.md §8): (empresa, quem se apresentou, dias)
PONTES = (("Farmácia São Lucas", 2, 64), ("Drogaria Avenida", 0, 58), ("Confeitaria Doce Lar", 0, 71))
# A última notícia difícil: o preço subiu 4%, contado há 75 dias, valendo há 62. Todos continuaram comprando.
AUMENTO, CONTOU, VALEU = Decimal(4), 75, 62

RUINS = (
    "A entrega atrasou de novo e ninguém avisou.",
    "Prometeram para terça e o pedido só chegou na sexta.",
    "O frete atrasa toda semana, e eu fico sem produto na prateleira.",
    "O caminhão demorou dois dias além do prazo.",
    "O preço subiu três vezes no semestre.",
    "Está mais caro que o concorrente e sem desconto por volume.",
    "Entrega fora do horário combinado: não tinha ninguém para receber.",
    "O vendedor some depois que fecha o pedido.",
    "Caixas amassadas pela segunda vez.",
    "O prazo prometido nunca é cumprido.",
)
MEDIAS = (
    "Bom fornecedor, mas a entrega podia ser mais rápida.",
    "Atende bem. O preço podia melhorar um pouco.",
    "",
    "Falta avisar quando um item acaba.",
)
BOAS = (
    "Atendimento excelente, sempre resolvem na hora.",
    "Produto de qualidade e a equipe é muito atenciosa.",
    "",
    "A vendedora conhece o meu negócio e acerta no pedido.",
    "Nunca me deixaram na mão.",
    "",
    "Preço justo e boas condições de pagamento.",
)
RESOLUCOES = (
    "Trocamos a transportadora da região e o cliente passou a receber aviso a cada pedido despachado.",
    "Combinamos entrega fixa às terças, antes das 10h.",
    "Revisamos a tabela e fechamos desconto por volume.",
    "Trocamos as caixas danificadas e reforçamos a embalagem.",
)


def _meses(hoje: date) -> list[date]:
    meses = [hoje.replace(day=1)]
    while len(meses) < 6:
        meses.insert(0, (meses[0] - timedelta(days=1)).replace(day=1))
    return meses


class _Aurora:
    """Grava a empresa inventada na conta da transação. Sempre a mesma (sorteio com semente), com as datas de hoje."""

    def __init__(self, s: Session, conta: Conta, usuario: Usuario):
        self.s, self.conta, self.usuario = s, conta, usuario
        self.agora, self.hoje = relogio.agora(), relogio.hoje()
        self.sorte = random.Random(4)
        self.empresas: dict[str, Empresa] = {}
        self.contatos: dict[str, list[Contato]] = {}
        self.numero = 0

    def quando(self, dia: date) -> datetime:
        """Um horário comercial do dia, nunca depois de agora."""
        t = datetime.combine(dia, time(self.sorte.randint(8, 17), self.sorte.randint(0, 59)), tzinfo=relogio.FUSO)
        return min(t, self.agora - timedelta(minutes=self.sorte.randint(20, 90)))

    def ha(self, dias: int) -> datetime:
        return self.quando(self.hoje - timedelta(days=dias))

    def gravar(self) -> None:
        self.cadastros()
        self.compras()
        self.pesquisas()
        self.historico()
        self.imas()
        self.conversa()
        self.crescimento()
        cfg = config_envios.obter(self.s)
        cfg.envios_ativos, cfg.envio_automatico, cfg.responder_para = True, True, None
        self.s.flush()

    # ---- quem compra ----

    def cadastros(self) -> None:
        self.equipe = [Responsavel(nome=n, funcao="Vendas", email=f"{n.split()[0].lower()}@aurora.example")
                       for n in EQUIPE]
        segmentos = [Segmento(nome=n) for n in SEGMENTOS]
        self.s.add_all([*self.equipe, *segmentos])
        self.s.flush()
        linhas = [(*c[:5], (c[5], c[6]), None, None) for c in CLIENTES]
        linhas += [(*p[:5], (p[5],), p[6], p[7]) for p in PERDIDOS]
        for nome, seg, resp, valor, _, pessoas, motivo, parado in linhas:
            perdida = self.hoje - timedelta(days=parado - 45) if parado else None
            e = Empresa(nome=nome, segmento_id=segmentos[seg].id, responsavel_id=self.equipe[resp].id,
                        valor_mensal=Decimal(valor), cliente_desde=self.hoje - timedelta(days=400 + valor % 700),
                        ativa=perdida is None, perdida_em=perdida, motivo_perda=motivo, criada_em=self.ha(240))
            self.s.add(e)
            self.s.flush()
            self.empresas[nome] = e
            self.contatos[nome] = []
            for pessoa in pessoas:
                self.numero += 1
                c = Contato(codigo=f"{900000000 + self.numero}", nome=pessoa, empresa_id=e.id, ativo=perdida is None,
                            email=f"contato{self.numero}@cliente.example", telefone=f"5562900000{self.numero:03d}",
                            criado_em=self.ha(230))
                self.contatos[nome].append(c)
                self.s.add(c)
        self.s.flush()

    def compras(self) -> None:
        """Uma nota a cada tantos dias, nos últimos 210. Quem voltou tem um mês sem comprar antes da volta."""
        pausas = {nome: self._volta(atras) for nome, atras in VOLTARAM}
        dados = [(c[0], c[3], c[4], 0) for c in CLIENTES] + [(p[0], p[3], p[4], p[7]) for p in PERDIDOS]
        for nome, valor, passo, desde in dados:
            # as duas histórias do mês compraram pela última vez antes de responder: ainda não voltaram
            inicio = {PAROU: 32, EM_RISCO: 2, RESOLVIDO: 6}.get(nome, desde or self.sorte.randint(1, min(passo, 5)))
            por_nota = valor * passo / 30
            dias = list(range(inicio, 211, passo))
            if nome in pausas:
                volta = (self.hoje - pausas[nome][1]).days
                dias = [d for d in dias if not volta <= d < volta + 40] + [volta]
            for d in dias:
                fator = self.sorte.uniform(0.9, 1.1)
                if d < 30 and nome in (EM_RISCO, CAIU):
                    fator *= 0.45
                self.nota(nome, por_nota * fator, self.ha(d))
        self.s.flush()

    def nota(self, nome: str, valor: float, em: datetime) -> None:
        self.numero += 1
        self.s.add(NotaFiscal(provedor="bling", chave=f"nfe:{self.numero}", numero=str(10000 + self.numero),
                              cliente_externo=f"bling:{self.empresas[nome].id}", empresa_id=self.empresas[nome].id,
                              valor=Decimal(f"{valor:.2f}"), emitida_em=em))

    # ---- o que eles dizem ----

    def pesquisas(self) -> None:
        """Os convites dos últimos 90 dias e as respostas de seis meses, com a nota de cada mês em `MESES`."""
        self.formulario = self.s.scalar(select(Formulario).where(Formulario.padrao_nps.is_(True)))
        self.formulario.perguntas = [{**p, "titulo": PERGUNTA} if p["tipo"] == "nps" else p
                                     for p in self.formulario.perguntas]
        todos = [(n, c) for n, *_ in CLIENTES for c in self.contatos[n]]
        self.sorte.shuffle(todos)
        # quem tem história própria fica fora do sorteio
        proprios = {EM_RISCO, RESOLVIDO, PAROU, CAIU}
        soltos = [x for x in todos if x[0] not in proprios]
        # Quem reclama é quem depois voltou a comprar: assim o painel e o Resultado contam a mesma história
        reclamam = [x for x in soltos if x[0] in {nome for nome, _ in VOLTARAM}]
        outros = [x for x in soltos if x not in reclamam]
        falam, calados = [*reclamam, *outros[:9]], outros[9:]
        recentes = self.hoje - timedelta(days=89)
        for i, (mes, (bons, neutros, ruins)) in enumerate(zip(_meses(self.hoje), MESES, strict=True)):
            fim = self.hoje if i == 5 else (mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
            notas = ([self.sorte.choice((9, 10)) for _ in range(bons)]
                     + [self.sorte.choice((7, 8)) for _ in range(neutros)]
                     + [self.sorte.choice((2, 3, 4, 5)) for _ in range(ruins)])
            for dias in (1, 4):  # as duas histórias (`marcos` e a resolvida) entram na conta do mês delas
                if mes <= self.hoje - timedelta(days=dias) <= fim:
                    notas.remove(next(n for n in notas if n < 7))
            for j, nota in enumerate(notas):
                dia = mes + timedelta(days=(j * 7 + 2) % ((fim - mes).days + 1))
                grupo = reclamam if nota < 7 else falam if dia >= recentes else [*falam, *calados]
                nome, contato = grupo[(i * 5 + j) % len(grupo)]
                quem, frase = LEMBRANCAS.get((i, j), (None, None))
                if quem is not None:
                    nome, contato = EM_RISCO, self.contatos[EM_RISCO][quem]
                r = self.resposta(nome, contato, nota, self.quando(dia), frase)
                if quem == 1:
                    self.toque_antigo(r, dia + timedelta(days=6))
        # quem reclamou por último ainda está sendo atendido
        a = self.s.scalar(select(Acao).order_by(Acao.criada_em.desc()).limit(1))
        a.situacao, a.iniciada_em = "em_andamento", a.criada_em + (self.agora - a.criada_em) / 2
        a.concluida_em = a.resolucao = a.retorno_texto = a.retorno_em = None
        for k, (nome, contato) in enumerate([*calados, *(x for x in todos if x[0] in (PAROU, CAIU))]):
            self.convite(contato, self.ha(8 + (k * 5) % 75), None)
        marcos = self.contatos[EM_RISCO][0]
        r = self.resposta(EM_RISCO, marcos, 4, self.ha(1),
                          "É a terceira vez que a entrega atrasa. Assim fica difícil manter o pedido.", plano=False)
        self._plano(r)
        r = self.resposta(RESOLVIDO, self.contatos[RESOLVIDO][0], 5, self.ha(4), RUINS[7], plano=False)
        a = self._plano(r)
        a.situacao, a.iniciada_em, a.concluida_em = "concluida", self.ha(3), self.ha(1)
        a.resolucao = "O pedido agora tem um dono só: a Ana acompanha da compra até a entrega."
        for contatos in self.contatos.values():
            for c in contatos:
                atualizar_ultima_nota(self.s, c.id)

    def convite(self, contato: Contato, em: datetime, respondido: datetime | None) -> Convite:
        c = Convite(token_hash=hashlib.sha256(secrets.token_bytes(16)).hexdigest(), formulario_id=self.formulario.id,
                    contato_id=contato.id, empresa_id=contato.empresa_id, canal="email", criado_em=em,
                    respondido_em=respondido)
        self.s.add(c)
        self.s.flush()
        self.s.add(Envio(contato_id=contato.id, convite_id=c.id, canal="email", tipo="convite", origem="automatico",
                         situacao="enviado", para=contato.email, criado_em=em, tentativa_em=em, enviado_em=em))
        contato.ultimo_envio = max(contato.ultimo_envio or em, em)
        contato.proximo_envio = (contato.ultimo_envio + timedelta(days=90)).date()
        return c

    def resposta(self, nome: str, contato: Contato, nota: int, em: datetime, comentario: str | None = None,
                 plano: bool = True) -> Resposta:
        self.numero += 1
        if comentario is None:
            frases = RUINS if nota <= 6 else MEDIAS if nota <= 8 else BOAS
            comentario = frases[self.numero % len(frases)]
        convite = self.convite(contato, em - timedelta(hours=self.sorte.randint(2, 40)), em)
        p = self.formulario.perguntas
        r = Resposta(formulario_id=self.formulario.id, convite_id=convite.id, contato_id=contato.id,
                     empresa_id=contato.empresa_id, canal="email", origem="pesquisa", nota=nota, tipo_nota="nps",
                     grupo=grupo_da_nota("nps", nota), comentario=comentario, comentario_cliente=comentario,
                     respostas={p[0]["id"]: nota, **({p[1]["id"]: comentario} if comentario else {})},
                     temas=temas_da_resposta(comentario), criada_em=em, formulario_versao=self.formulario.versao)
        self.s.add(r)
        self.s.flush()
        if plano and nota <= 6:
            a = self._plano(r)
            fim = min(em + timedelta(days=4), self.agora - timedelta(hours=2))
            a.situacao, a.iniciada_em, a.concluida_em = "concluida", em + (fim - em) / 4, fim
            a.resolucao = RESOLUCOES[self.numero % len(RESOLUCOES)]
            a.retorno_texto, a.retorno_em = a.resolucao, a.concluida_em  # já contou ao cliente
        return r

    def _plano(self, r: Resposta) -> Acao:
        a = automatica.montar_acao(self.s, r).acao
        a.criada_em = a.atualizada_em = r.criada_em
        a.prazo = r.criada_em.astimezone(relogio.FUSO).date() + timedelta(days=5)
        self.s.add(a)
        self.s.flush()
        return a

    def toque_antigo(self, r: Resposta, dia: date) -> None:
        """Um toque que o gestor deu por conta própria, dois meses atrás: a entrega melhorou por um tempo."""
        a = self._plano(r)
        a.situacao, a.iniciada_em, a.concluida_em = "concluida", self.quando(dia), self.quando(dia)
        a.resolucao = COMBINADO
        self.decisao(EM_RISCO, dia, "executada", tipo="toque", acao_id=a.id)

    # ---- o que já deu certo ----

    def _volta(self, meses_atras: int) -> tuple[date, date]:
        """(o dia da conversa, o dia em que voltou a comprar), com a volta dentro do mês pedido."""
        volta = min(_meses(self.hoje)[5 - meses_atras] + timedelta(days=5), self.hoje)
        return volta - timedelta(days=12), volta

    def historico(self) -> None:
        for nome, atras in VOLTARAM:
            conversa, volta = self._volta(atras)
            self.decisao(nome, conversa, "executada", {"voltou": True, "voltou_em": self.quando(volta).isoformat()})
        for i, (nome, *_, parado) in enumerate(PERDIDOS):
            dia = self.hoje - timedelta(days=parado - 20)
            if i < 2:
                self.decisao(nome, dia, "executada", {"voltou": False, "voltou_em": None})
            else:
                self.decisao(nome, dia, "recusada" if i == 2 else "expirada")
        self.decisao("Drogaria Avenida", self.hoje - timedelta(days=100), "expirada")
        self.decisao("Pães da Vila", self.hoje - timedelta(days=9), "executada")  # ainda em medição
        self.s.flush()

    def decisao(self, nome: str, dia: date, situacao: str, resultado: dict | None = None,
                tipo: str = "retorno_detrator", acao_id: int | None = None, quem: Responsavel | None = None) -> None:
        e, c = self.empresas[nome], self.contatos[nome][0]
        vendedor = quem or next(r for r in self.equipe if r.id == e.responsavel_id)
        em = self.quando(dia)
        aceita = situacao == "executada"
        dados = {"empresa": nome, "contato": c.nome, "responsavel": vendedor.nome,
                 **({} if tipo == "toque" else {"nota": 4, "tipo_nota": "nps"})}
        texto, _ = geracao.modelo_mensagem("whatsapp", True, tipo)
        texto = geracao.montar_texto(texto, geracao.valores(NOME, c, vendedor, e))
        self.s.add(Decisao(
            camada="cliente", tipo=tipo, acao_id=acao_id, empresa_id=e.id, contato_id=c.id, responsavel_id=vendedor.id,
            titulo=geracao._titulo("whatsapp", vendedor, c, e, tipo),
            porque=f"Toque pedido por {self.usuario.nome}." if tipo == "toque" else
            f'O cliente deu nota 4 (NPS): "{RUINS[0]}"',
            dados=dados, valor_em_jogo=e.valor_mensal, canal="whatsapp", texto=texto, texto_original=texto,
            expira_em=em if situacao == "expirada" else em + timedelta(days=3), situacao=situacao,
            aceite="caso_a_caso" if aceita else None, decidida_por=None if situacao == "expirada" else self.usuario.id,
            decidida_por_nome=None if situacao == "expirada" else self.usuario.nome,
            decidida_em=None if situacao == "expirada" else em, executada_em=em if aceita else None,
            motivo_recusa="nao_prioridade" if situacao == "recusada" else None,
            resultado={"voltou": False, "voltou_em": None, "perdida": False, "sem_compras": False, "nota_depois": None,
                       "acao_concluida": True, **resultado} if resultado else None,
            criada_em=em - timedelta(hours=3), atualizada_em=em, avisada_em=em - timedelta(hours=3)))

    # ---- o ímã, as pontes e a notícia que já foi contada ----

    def imas(self) -> None:
        """Cada cliente tem o ímã dele; o recado de hoje, triste, vira o toque que espera."""
        f = imas.formulario_do_toque(self.s, self.conta.id)
        for nome, *_ in CLIENTES:
            self.empresas[nome].codigo_toque = imas._novo_codigo()
        recados = [(n, cara, self.ha(dias), texto, quem) for n, cara, dias, texto, quem in IMAS]
        recados.append((CAIU, "triste", self.agora - timedelta(minutes=38), RECADO, "João"))
        for nome, cara, em, texto, quem in recados:
            nota = imas.NOTAS[cara]
            r = Resposta(formulario_id=f.id, contato_id=self.contatos[nome][0].id, empresa_id=self.empresas[nome].id,
                         canal=imas.CANAL, origem="pesquisa", nota=nota, tipo_nota="csat",
                         grupo=grupo_da_nota("csat", nota), comentario=texto, comentario_cliente=texto,
                         respostas={imas.CARINHA: nota, **({imas.RECADO: texto} if texto else {}),
                                    **({imas.NOME: quem} if quem else {})},
                         temas=temas_da_resposta(texto), criada_em=em, formulario_versao=f.versao)
            self.s.add(r)
            self.s.flush()
            if cara == "triste":
                self._plano(r)
        for nome, quem, dias in PONTES:
            self.decisao(nome, self.hoje - timedelta(days=dias), "executada", tipo="toque", quem=self.equipe[quem])

    def conversa(self) -> None:
        contou, valeu = self.hoje - timedelta(days=CONTOU), self.hoje - timedelta(days=VALEU)
        t = textos.preco(AUMENTO, valeu, "frete", contou)
        c = Conversa(tipo="preco", frase=t.frase, texto=t.texto, roteiro=t.roteiro, assunto=t.assunto,
                     dados={"percentual": float(AUMENTO), "a_partir": valeu.isoformat(), "motivo": "frete",
                            "para": "todos"},
                     criada_por=self.usuario.id, criada_por_nome=self.usuario.nome, criada_em=self.quando(contou),
                     encerrada_em=self.quando(contou + timedelta(days=6)))
        self.s.add(c)
        self.s.flush()
        for nome, _, resp, valor, *_ in CLIENTES:
            e, contato, quem = self.empresas[nome], self.contatos[nome][0], self.equipe[resp]
            canal, em = ("ligacao" if valor >= 12000 else "email"), self.quando(contou + timedelta(days=valor % 3))
            corpo = textos.completo(t.roteiro if canal == "ligacao" else t.texto, canal,
                                    geracao.primeiro_nome(contato.nome), geracao.primeiro_nome(quem.nome), NOME)
            d = Decisao(camada="cliente", tipo="noticia", conversa_id=c.id, empresa_id=e.id, contato_id=contato.id,
                        responsavel_id=quem.id, titulo=t.frase, porque=f"Notícia contada por {self.usuario.nome}.",
                        dados={"conversa": c.id, "empresa": nome, "contato": contato.nome, "responsavel": quem.nome},
                        canal=canal, texto=corpo, texto_original=corpo,
                        assunto=t.assunto if canal == "email" else None, expira_em=em + timedelta(days=60),
                        situacao="executada", aceite="caso_a_caso", decidida_por=self.usuario.id,
                        decidida_por_nome=self.usuario.nome, decidida_em=em, executada_em=em, criada_em=em,
                        atualizada_em=em)
            self.s.add(d)
            self.s.flush()
            self.s.add(ConversaCliente(conversa_id=c.id, empresa_id=e.id, contato_id=contato.id, decisao_id=d.id,
                                       responsavel_id=quem.id, grupo="ligar" if canal == "ligacao" else "avisar",
                                       motivo="pesa" if canal == "ligacao" else None, canal=canal, valor_mes=valor))
        self.s.flush()

    def crescimento(self) -> None:
        quem = self.contatos["Rede Compre Bem"][0]
        for nome, empresa, situacao, valor, dias in (
                ("Fábio Queiroz", "Mercado Aliança", "cliente", 3200, 62),
                ("Rosa Mattos", "Bistrô Jardim", "cliente", 1800, 34),
                ("Vítor Sena", "Padaria Bela Vista", "em_contato", None, 9),
                ("Luana Dorneles", "Empório Serra", "nova", None, 2)):
            self.numero += 1
            self.s.add(Indicacao(origem="manual", indicador_contato_id=quem.id, indicador_empresa_id=quem.empresa_id,
                                 nome=nome, empresa=empresa, email=f"indicado{self.numero}@cliente.example",
                                 situacao=situacao, valor_mensal=valor, criada_em=self.ha(dias),
                                 atualizada_em=self.ha(dias)))


# ---- criar, recomeçar e entrar -----------------------------------------------------------------------------------

def _refazer(s: Session, nome_usuario: str) -> int:
    """Apaga a demonstração que houver e grava outra. `s` em modo sistema; devolve o id da conta."""
    antiga = s.scalar(select(Conta.id).where(Conta.demonstracao.is_(True)))
    if antiga is not None:
        apagar_conta(s, antiga)
        s.expire_all()
    conta = Conta(nome=NOME, situacao="cortesia", plano="empresa", demonstracao=True, sessao_minutos=SESSAO_MINUTOS,
                  cidade="Goiânia", uf="GO", criada_em=relogio.agora())
    s.add(conta)
    s.flush()
    # daqui em diante, a transação grava nesta conta: o `conta_id` padrão das tabelas é o dela
    s.execute(text("select set_config('app.conta_id', :c, true)"), {"c": str(conta.id)})
    usuario = Usuario(conta_id=conta.id, nome=nome_usuario, email=EMAIL, perfil="admin", situacao="ativo",
                      senha_hash=gerar_hash(secrets.token_urlsafe(32)), email_confirmado=True,
                      recebe_resumo_semanal=False, recebe_relatorio_mensal=False, recebe_alertas=False,
                      recebe_decisoes=False)
    s.add(usuario)
    s.flush()
    semear_padrao(s, conta.id)
    semear_conta(s, conta.id)
    return conta.id


def criar(nome_usuario: str, so_se_faltar: bool = False) -> int:
    with modo_sistema() as s:
        travar(s, TRAVA)
        if so_se_faltar and (pronta := _de_hoje(s)) is not None:  # dois cliques: o segundo usa a do primeiro
            return pronta
        conta_id = _refazer(s, nome_usuario)
        # as leituras de quem grava confiam na RLS: sem o modo sistema, a transação só enxerga a conta nova
        s.execute(text("select set_config('app.sistema', 'off', true)"))
        conta = s.get(Conta, conta_id, populate_existing=True)
        usuario = s.scalar(select(Usuario).where(Usuario.conta_id == conta_id))
        _Aurora(s, conta, usuario).gravar()
        termos.gravar(s, usuario, "cadastro", None, None, conta_id=conta_id)
    geracao.gerar_conta(conta_id)
    with em_conta(conta_id) as s:  # a mensagem pronta já serve: não gasta IA para reescrever a cada recomeço
        s.execute(update(Decisao).where(Decisao.ia_situacao == "pendente").values(ia_situacao=None))
    return conta_id


def _de_hoje(s: Session) -> int | None:
    """A conta de demonstração, se já foi feita hoje."""
    c = s.scalar(select(Conta).where(Conta.demonstracao.is_(True)))
    return c.id if c is not None and c.criada_em.astimezone(relogio.FUSO).date() == relogio.hoje() else None


def recomecar(ctx: Contexto) -> None:
    criar(ctx.usuario.get("nome") or "Demonstração")
    with modo_sistema() as s:
        registrar(s, "demonstracao_recomecada", "info", {"por": ctx.email})


def entrar(ctx: Contexto, ip: str | None, agente: str | None) -> dict:
    """A sessão do administrador da demonstração, como a do login. Faz a conta se ainda não existe ou se é de outro
    dia."""
    conta_id = criar(ctx.usuario.get("nome") or "Demonstração", so_se_faltar=True)
    with modo_sistema() as s:
        usuario = s.scalar(select(Usuario).where(Usuario.conta_id == conta_id, Usuario.email == EMAIL))
    return acesso._abrir_sessao(usuario, False, ip, agente, {}, "demonstracao")
