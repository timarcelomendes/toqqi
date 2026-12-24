"""Se alguém sair (docs/api-ritmo.md §8): quanto das compras de cada mês só conhece uma pessoa da equipe, antes de ela
sair.

A ponte de um cliente é quem cuida dele. Quando outra pessoa também já falou com ele (um toque que saiu no último ano),
ele tem duas pontes. É uma leitura da carteira, nunca uma nota para a pessoa: por isso não há ordem de desempenho nem
comparação entre elas, só o que fica descoberto. O remédio é apresentar outra pessoa, um cliente por vez: é um toque
como os outros (`POST /ritmo/clientes/{id}/toque`), assinado por quem se apresenta."""
from collections import defaultdict
from datetime import timedelta

from sqlalchemy import or_, select

from toqqi.core import relogio
from toqqi.core.db import em_conta
from toqqi.core.deps import Contexto
from toqqi.modelos import Decisao, Empresa, Responsavel
from toqqi.modulos.conversas.grupos import Contatos
from toqqi.modulos.decisoes import compras
from toqqi.modulos.decisoes.regras import INTERVALO_CONTATO, NOTICIA
from toqqi.modulos.ritmo import leitura

DIAS_PONTE = 365
MAX_CLIENTES = 40  # de cada pessoa, os que mais compram


def _soma(clientes: list[dict]) -> dict:
    return {"clientes": len(clientes), "por_mes": round(sum(c["por_mes"] or 0 for c in clientes), 2)}


def ver(ctx: Contexto) -> dict:
    agora, hoje = relogio.agora(), relogio.hoje()
    with em_conta(ctx.conta_id) as s:
        gente_ = s.execute(select(Responsavel.id, Responsavel.nome, Responsavel.email).order_by(Responsavel.nome)).all()
        equipe = {i: nome for i, nome, _ in gente_}
        por = compras._por_dia(s, hoje - timedelta(days=leitura.DIAS_RITMO))
        em_dia = compras.quedas(s, hoje, por).motivo in (None, "sem_notas")
        falas = leitura.respostas(s, hoje, leitura.DIAS)
        falou: dict[int, dict[int, int]] = defaultdict(dict)  # {cliente: {pessoa: dias atrás}}
        for e, r, em in s.execute(select(Decisao.empresa_id, Decisao.responsavel_id, Decisao.executada_em).where(
                Decisao.empresa_id.is_not(None), Decisao.responsavel_id.is_not(None), Decisao.tipo != NOTICIA,
                Decisao.situacao == "executada", Decisao.executada_em >= agora - timedelta(days=DIAS_PONTE))
                .order_by(Decisao.executada_em.desc())):
            falou[e].setdefault(r, (hoje - leitura.dia(em)).days)
        esperam = set(s.scalars(select(Decisao.empresa_id).where(
            Decisao.empresa_id.is_not(None), Decisao.tipo != NOTICIA,
            or_(Decisao.situacao == "aceita", (Decisao.situacao == "pendente") & (Decisao.expira_em > agora)))))
        recentes = set(s.scalars(select(Decisao.contato_id).where(
            Decisao.contato_id.is_not(None), Decisao.canal.in_(("whatsapp", "email")), Decisao.tipo != NOTICIA,
            or_(Decisao.situacao == "aceita", (Decisao.situacao == "executada")
                & (Decisao.executada_em >= agora - INTERVALO_CONTATO)))))
        empresas = leitura.empresas(s, Empresa.ativa.is_(True), Empresa.perdida_em.is_(None))
        contatos = Contatos(s, [e.id for e in empresas], agora)
        de: dict[int | None, list[dict]] = defaultdict(list)
        for e in empresas:
            c = leitura.cliente_json(e, por.get(e.id, []), hoje, em_dia, 0, falas.get(e.id, []), None)
            outros = [(dias, i) for i, dias in falou[e.id].items() if i != e.responsavel_id and i in equipe]
            quem, canal = contatos.escolher(e.id, ("email", "whatsapp", "ligacao"))
            canais = contatos.canais(quem) if quem is not None else ()
            if quem is not None and quem.id in recentes:  # já recebeu mensagem nestes 14 dias: só por telefone
                canais = tuple(x for x in canais if x == "ligacao")
            de[e.responsavel_id].append({
                "id": e.id, "nome": e.nome, "por_mes": c["por_mes"], "situacao": c["situacao"],
                "nota": c["respostas"][0] if c["respostas"] else None,
                "ponte": {"id": min(outros)[1], "nome": equipe[min(outros)[1]]} if outros else None,
                "contato": {"id": quem.id, "nome": quem.nome, "telefone": quem.telefone} if quem else None,
                "canais": list(canais), "espera": e.id in esperam})
        for lista in de.values():
            lista.sort(key=lambda c: (-(c["por_mes"] or 0), c["nome"].lower(), c["id"]))
        gente = []
        for i, nome in equipe.items():
            if not (lista := de.get(i)):
                continue
            so = [c for c in lista if c["ponte"] is None]
            gente.append({"id": i, "nome": nome, "total": _soma(lista), "so": _soma(so),
                          "clientes": so[:MAX_CLIENTES], "com_ponte": [c for c in lista if c["ponte"]][:MAX_CLIENTES]})
        gente.sort(key=lambda p: (-p["so"]["por_mes"], -p["so"]["clientes"], p["nome"].lower()))
        return {"hoje": hoje, "conta": ctx.conta["nome"] if ctx.conta else "",
                "equipe": [{"id": i, "nome": nome, "tem_email": bool(em)} for i, nome, em in gente_], "pessoas": gente,
                "sem_ninguem": _soma(de.get(None, [])), "tem_compras": compras.ultima_nota(s) is not None}
