"""Quem já pode ouvir a notícia (docs/api-conversas.md §3): lê de uma vez como cada cliente está e separa em três
grupos.

- **esperar ("ainda não"):** quem reclamou há pouco e ainda não foi resolvido, parou de comprar, está pedindo menos,
  tem um problema em aberto ou espera saber que o problema dele foi resolvido. Primeiro o toque, depois a notícia.
- **ligar ("ligue você"):** quem mais pesa nas compras (até oito, os que somam 60%).
- **avisar ("pode avisar"):** os outros, por e-mail (o Toqqi manda) ou pelo WhatsApp (a pessoa manda, um por um).

Quem não compra há mais de quatro meses fica de fora (só nas contas com notas fiscais, e menos quando quem atende muda).

Notícia que não pode esperar (a entrega atrasa, quem atende mudou): quem esperaria recebe uma ligação, com o motivo à
vista. Tudo é leitura em lote: mil clientes custam as mesmas consultas que dez.
"""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.texto import telefone_canonico
from toqqi.modelos import Acao, Contato, Decisao, Descadastro, Empresa, Resposta
from toqqi.modulos.decisoes import compras
from toqqi.modulos.decisoes.regras import NOTICIA, celular
from toqqi.modulos.envios.configuracao import provedor_ok
from toqqi.modulos.ritmo import leitura

URGENTES = ("atraso", "vendedor")
PESO, MAX_PESAM = 0.6, 8
DIAS_SEMANA = 7  # "quem comprou nesta semana"
DIAS_CLIENTE_DE_AGORA = compras.DIAS_PAROU_MAX  # quatro meses sem comprar: a notícia já não é para ele


@dataclass
class Alguem:
    """Um cliente da conversa: como está, em que grupo fica e por onde falar com ele."""
    empresa_id: int
    nome: str
    por_mes: float | None
    situacao: str
    passo: int | None
    nota: list | None
    ultima_compra: int | None  # dias atrás
    responsavel: tuple[int, str] | None
    grupo: str = "avisar"
    motivo: str | None = None
    dias: int | None = None
    contato: Contato | None = None
    canal: str | None = None
    canais: tuple[str, ...] = ()

    def json(self) -> dict:
        return {"id": self.empresa_id, "nome": self.nome, "por_mes": self.por_mes, "situacao": self.situacao,
                "nota": self.nota, "grupo": self.grupo, "motivo": self.motivo, "dias": self.dias, "canal": self.canal,
                "canais": list(self.canais),
                "contato": {"id": self.contato.id, "nome": self.contato.nome} if self.contato else None,
                "responsavel": {"id": self.responsavel[0], "nome": self.responsavel[1]} if self.responsavel else None}


# ---- como cada um está ----------------------------------------------------------------------------------------------

def _frageis(s: Session, por: dict, falas: dict, agora: datetime) -> dict[int, tuple[str, int | None]]:
    """{empresa: (motivo, dias)} de quem espera um toque, ainda está triste ou tem um problema em aberto."""
    hoje = agora.astimezone(relogio.FUSO).date()
    motivos: dict[int, tuple[str, int | None]] = {}
    for e, tipo, dados in s.execute(select(Decisao.empresa_id, Decisao.tipo, Decisao.dados).where(
            Decisao.empresa_id.is_not(None), Decisao.tipo != NOTICIA,
            or_(and_(Decisao.situacao == "pendente", Decisao.expira_em > agora), Decisao.situacao == "aceita"))
            .order_by(Decisao.id)):
        if tipo == "retorno_concluido":
            motivos[e] = ("falta_contar", None)
        elif tipo == "queda_compras":
            motivos[e] = ("caiu" if (dados or {}).get("sinal") == "caiu" else "parou", (dados or {}).get("dias"))
        elif tipo == "retorno_detrator" and e in falas:
            motivos[e] = ("reclamou", falas[e][0][0])
    for e in s.scalars(select(Acao.empresa_id).where(
            Acao.empresa_id.is_not(None), Acao.situacao.in_(("a_fazer", "em_andamento")),
            Acao.grupo.in_(("detrator", "insatisfeito")))):
        motivos.setdefault(e, ("aberto", None))
    # a última nota foi baixa e, depois dela, nada mostra que passou: nem o plano concluído, nem compra depois do toque
    tristes = {e: f[0][0] for e, f in falas.items() if leitura.triste(f) and e not in motivos}
    if tristes:
        passou = set(s.scalars(select(Acao.empresa_id).where(
            Acao.empresa_id.in_(tristes), Acao.situacao == "concluida",
            Acao.concluida_em >= agora - timedelta(days=leitura.DIAS_TRISTE + 1))))
        for e, em in s.execute(select(Decisao.empresa_id, func.max(Decisao.executada_em)).where(
                Decisao.empresa_id.in_(tristes), Decisao.situacao == "executada", Decisao.tipo != NOTICIA)
                .group_by(Decisao.empresa_id)):
            tocado = leitura.dia(em)
            if (hoje - tocado).days <= tristes[e] and por.get(e) and por[e][-1][0] > tocado:
                passou.add(e)
        motivos |= {e: ("reclamou", dias) for e, dias in tristes.items() if e not in passou}
    return motivos


def retrato(s: Session, agora: datetime, *condicoes) -> list[Alguem]:
    """Os clientes ativos (com as `condicoes`), quem compra mais primeiro, já com o motivo de quem é melhor esperar."""
    hoje = agora.astimezone(relogio.FUSO).date()
    por = compras._por_dia(s, hoje - timedelta(days=leitura.DIAS_RITMO))
    em_dia = compras.quedas(s, hoje, por).motivo in (None, "sem_notas")
    falas, dados = leitura.respostas(s, hoje, leitura.DIAS), leitura.toques(s, hoje, leitura.DIAS)
    frageis = _frageis(s, por, falas, agora)
    lista = []
    for e in leitura.empresas(s, Empresa.ativa.is_(True), Empresa.perdida_em.is_(None), *condicoes):
        c = leitura.cliente_json(e, por.get(e.id, []), hoje, em_dia, leitura.DIAS_RITMO, falas.get(e.id, []),
                                 dados.get(e.id))
        a = Alguem(e.id, e.nome, c["por_mes"], c["situacao"], c["passo"], c["respostas"][0] if c["respostas"] else None,
                   c["compras"][0][0] if c["compras"] else None,
                   (e.responsavel_id, e.responsavel) if e.responsavel_id else None)
        if e.id in frageis:
            a.motivo, a.dias = frageis[e.id]
        elif c["situacao"] in ("parou", "caiu"):
            a.motivo, a.dias = c["situacao"], a.ultima_compra
        lista.append(a)
    lista.sort(key=lambda a: (-(a.por_mes or 0), a.nome.lower(), a.empresa_id))
    return lista


# ---- por onde falar -------------------------------------------------------------------------------------------------

class Contatos:
    """Os contatos ativos de cada cliente, primeiro quem respondeu por último, e por onde dá para falar com cada um."""

    def __init__(self, s: Session, ids: list[int], agora: datetime):
        self.por: dict[int, list[Contato]] = defaultdict(list)
        if not ids:
            return
        self.email_ok = provedor_ok()
        self._emails, self._telefones = set(), set()
        for e, t in s.execute(select(Descadastro.email, Descadastro.telefone)):
            self._emails |= {e.lower()} if e else set()
            self._telefones |= {t} if t else set()
        falou = dict(s.execute(select(Resposta.empresa_id, Resposta.contato_id).distinct(Resposta.empresa_id).where(
            Resposta.empresa_id.in_(ids), Resposta.contato_id.is_not(None), Resposta.arquivada.is_(False),
            Resposta.data_resposta >= agora - timedelta(days=180))
            .order_by(Resposta.empresa_id, Resposta.data_resposta.desc(), Resposta.id.desc())).all())
        for c in s.scalars(select(Contato).where(Contato.empresa_id.in_(ids), Contato.ativo.is_(True))
                           .order_by(Contato.id)):
            self.por[c.empresa_id].append(c)
        for e, lista in self.por.items():
            lista.sort(key=lambda c, quem=falou.get(e): c.id != quem)

    def canais(self, c: Contato) -> tuple[str, ...]:
        """E-mail, WhatsApp e telefone que servem para este contato; quem saiu da lista só recebe ligação."""
        saiu = (not c.recebe_pesquisas or (c.email or "").lower() in self._emails
                or (c.telefone and telefone_canonico(c.telefone) in self._telefones))
        return tuple(canal for canal, serve in (
            ("email", c.email and self.email_ok and not saiu), ("whatsapp", celular(c.telefone) and not saiu),
            ("ligacao", c.telefone)) if serve)

    def escolher(self, empresa_id: int, ordem: tuple[str, ...]) -> tuple[Contato | None, str | None]:
        """(quem ouve, por onde): o primeiro canal da `ordem` que algum contato tem."""
        for canal in ordem:
            for c in self.por.get(empresa_id, []):
                if canal in self.canais(c):
                    return c, canal
        return None, None


ORDEM = {"ligar": ("ligacao", "email"), "email": ("email", "whatsapp", "ligacao"),
         "whatsapp": ("whatsapp", "email", "ligacao")}


def ligar_contato(contatos: Contatos, a: Alguem, por_onde: str) -> bool:
    """Escolhe com quem falar e por onde, no grupo em que o cliente está. Quem não tem telefone sai de "ligue você"
    (não há como ligar), e quem só tem telefone entra. False: não há por onde falar."""
    if a.grupo == "esperar":
        a.contato, a.canal = contatos.escolher(a.empresa_id, ORDEM[por_onde])
    else:
        a.contato, a.canal = contatos.escolher(a.empresa_id, ORDEM["ligar" if a.grupo == "ligar" else por_onde])
        a.grupo = "ligar" if a.canal == "ligacao" else "avisar"
    a.canais = contatos.canais(a.contato) if a.contato else ()
    return a.contato is not None


def separar(s: Session, lista: list[Alguem], tipo: str, por_onde: str,
            agora: datetime) -> tuple[list[Alguem], list[Alguem]]:
    """(quem está na conversa, com grupo e canal; quem não tem telefone nem e-mail)."""
    contatos = Contatos(s, [a.empresa_id for a in lista], agora)
    soltos = [a for a in lista if a.motivo is None and a.por_mes]
    total, soma = sum(a.por_mes for a in soltos), 0.0
    pesam = set()
    for a in soltos[:MAX_PESAM]:  # já vêm do maior para o menor
        if soma >= PESO * total:
            break
        soma += a.por_mes
        pesam.add(a.empresa_id)
    dentro, sem_contato = [], []
    for a in lista:
        if a.motivo is not None:
            a.grupo = "ligar" if tipo in URGENTES else "esperar"
        elif a.empresa_id in pesam:
            a.grupo, a.motivo = "ligar", "pesa"
        (dentro if ligar_contato(contatos, a, por_onde) else sem_contato).append(a)
        if a.grupo == "avisar" and a.motivo == "pesa":
            a.motivo = None
    return dentro, sem_contato


def compraram(lista: list[Alguem], dias: int) -> list[Alguem]:
    """Quem comprou nos últimos `dias`."""
    return [a for a in lista if a.ultima_compra is not None and a.ultima_compra <= dias]


def hoje_de(agora: datetime) -> date:
    return agora.astimezone(relogio.FUSO).date()
