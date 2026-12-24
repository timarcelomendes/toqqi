"""A conversa difícil (docs/api-conversas.md): contar aos clientes uma notícia que ninguém gosta de dar (o preço sobe, a
entrega atrasa, quem atende mudou), cada um do jeito e na hora certos, e ver depois quem continuou comprando.

- `ensaiar`: antes de contar, sem gravar nada: os textos e os clientes em três grupos (`grupos`).
- `comecar`: grava a conversa e avisa por e-mail quem pode ser avisado. Quem é do WhatsApp ou do telefone vira uma
  fila, um por vez; quem ainda não pode ouvir fica esperando.
- `ver`: como está. Quem esperava e já pode ouvir entra na fila sozinho. Depois de contada, as compras mostram quem
  continuou.
- `cliente`: contei a este, deixo de fora ou trago de volta. `encerrar`: a conversa acabou, e o que ainda não saiu não
  sai mais.
Cada cliente avisado vira uma decisão do tipo `noticia`: a mensagem fica na história dele, com os limites de sempre
(quem saiu da lista não recebe mensagem; o e-mail só sai na janela de envios). No plano Grátis, cada e-mail gasta um dos
envios do mês, e a mensagem não pode pedir dado sensível.
"""
from datetime import date, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from toqqi.core import relogio
from toqqi.core.auditoria import registrar
from toqqi.core.db import em_conta, travar
from toqqi.core.deps import Contexto
from toqqi.core.errors import AppError, nao_encontrado
from toqqi.core.ia import cortar
from toqqi.modelos import Acao, Contato, Conta, Conversa, ConversaCliente, Decisao, Empresa, Responsavel
from toqqi.modulos.assinatura import gratis
from toqqi.modulos.conversas import grupos, textos
from toqqi.modulos.decisoes import compras, execucao, geracao
from toqqi.modulos.decisoes.regras import NOTICIA, celular, primeiro_nome
from toqqi.modulos.empresas import desfecho
from toqqi.modulos.envios.configuracao import exigir, na_janela
from toqqi.modulos.envios.configuracao import obter as obter_envios
from toqqi.modulos.ritmo import leitura

MAX_POR_DIA = 5
MAX_LISTA = 20
MAX_NOMES = 3
FORA_DA_LISTA = ("clientes", "dados", "texto", "roteiro", "conta", "hoje")
JANELA = timedelta(days=60)  # acompanha as compras até 60 dias depois de contar
VALIDADE = timedelta(days=60)  # depois disso, a conversa não pede mais nada
CEDO = 15  # dias em que ainda é cedo para dizer que alguém parou
MSG_REPETIDA = "Esta conversa já começou. Continue nela."
MSG_MUITAS = f"Você já começou {MAX_POR_DIA} conversas hoje. Amanhã dá para começar outra."
MSG_NINGUEM = "Não há clientes para esta conversa."
MSG_SENSIVEL = "No plano Grátis, a mensagem não pode falar de senha, número de cartão, dados bancários ou código."


def _invalido(campo: str, mensagem: str) -> AppError:
    return AppError(422, "dados_invalidos", "Confira os campos destacados.", {campo: mensagem})


# ---- a notícia ------------------------------------------------------------------------------------------------------

def _responsavel(s: Session, i: int | None, campo: str) -> Responsavel:
    r = s.get(Responsavel, i) if i else None
    if r is None:
        raise _invalido(campo, "Escolha uma pessoa da equipe.")
    return r


def _textos(s: Session, conta: Conta, dados, hoje: date) -> tuple[textos.Textos, dict]:
    """(as palavras, os números para guardar). Confere os campos de cada tipo."""
    porques = textos.PORQUES.get(dados.tipo, {})
    if dados.motivo is not None and dados.motivo not in porques:
        raise _invalido("motivo", "Escolha um dos motivos.")
    if dados.tipo == "preco":
        if dados.percentual is None:
            raise _invalido("percentual", "Diga quanto o preço sobe.")
        a_partir = dados.a_partir or hoje
        if not hoje <= a_partir <= hoje + timedelta(days=366):
            raise _invalido("a_partir", "Escolha um dia de hoje até daqui a um ano.")
        return textos.preco(dados.percentual, a_partir, dados.motivo, hoje), {
            "percentual": float(dados.percentual), "a_partir": a_partir.isoformat(), "motivo": dados.motivo}
    if dados.tipo == "atraso":
        dia, dias = dados.dia or hoje, dados.dias or 1
        if not hoje <= dia <= hoje + timedelta(days=60):
            raise _invalido("dia", "Escolha um dia dos próximos dois meses.")
        return textos.atraso(dia, dias, dados.motivo, hoje), {"dia": dia.isoformat(), "dias": dias,
                                                              "motivo": dados.motivo}
    if dados.tipo == "vendedor":
        sai, entra = _responsavel(s, dados.sai_id, "sai_id"), _responsavel(s, dados.entra_id, "entra_id")
        if sai.id == entra.id:
            raise _invalido("entra_id", "Escolha outra pessoa para cuidar destes clientes.")
        return textos.vendedor(primeiro_nome(sai.nome), primeiro_nome(entra.nome), conta.nome), {
            "sai": {"id": sai.id, "nome": sai.nome}, "entra": {"id": entra.id, "nome": entra.nome}}
    if not dados.escrito:
        raise _invalido("escrito", "Escreva a notícia, como você contaria a um cliente.")
    return textos.outra(dados.escrito, conta.nome), {}


def _quem(s: Session, dados, agora: datetime, tem_compras: bool) -> tuple[list, list, int]:
    """(quem está na conversa, quem não tem por onde ouvir, quantos ficaram de fora por não comprarem mais)."""
    lista = grupos.retrato(s, agora, *([Empresa.responsavel_id == dados.sai_id] if dados.tipo == "vendedor" else []))
    dentro, antigos = lista, 0
    if dados.para == "semana":
        dentro = grupos.compraram(lista, grupos.DIAS_SEMANA)
    elif tem_compras and dados.tipo != "vendedor":
        dentro = grupos.compraram(lista, grupos.DIAS_CLIENTE_DE_AGORA)
        antigos = len(lista) - len(dentro)
    return *grupos.separar(s, dentro, dados.tipo, dados.por_onde, agora), antigos


def _exigir(s: Session) -> None:
    exigir(s, obter_envios(s, criar=False), ("assinatura", "revisao"))


def ensaiar(ctx: Contexto, dados) -> dict:
    agora = relogio.agora()
    hoje = grupos.hoje_de(agora)
    with em_conta(ctx.conta_id) as s:
        conta = s.get(Conta, ctx.conta_id)
        t, _ = _textos(s, conta, dados, hoje)
        tem_compras = compras.ultima_nota(s) is not None
        dentro, sem_contato, antigos = _quem(s, dados, agora, tem_compras)
        cfg = obter_envios(s, criar=False)
        return {
            "hoje": hoje, "frase": t.frase, "texto": t.texto, "roteiro": t.roteiro, "assunto": t.assunto,
            "conta": conta.nome, "eu": primeiro_nome(ctx.usuario.get("nome")), "clientes": [a.json() for a in dentro],
            "sem_contato": {"total": len(sem_contato), "nomes": [a.nome for a in sem_contato[:MAX_NOMES]]},
            "antigos": antigos, "tem_compras": tem_compras,
            # os e-mails que saírem agora esperam a janela de envios da conta
            "saem_em": None if na_janela(cfg, agora) else execucao.proxima_janela(cfg, agora),
        }


# ---- começar --------------------------------------------------------------------------------------------------------

def _conferir_texto(conta: Conta, *partes: str | None) -> None:
    if not gratis.eh_gratis(conta):
        return
    from toqqi.modulos.plataforma.risco import texto_sensivel  # import tardio: o risco importa os envios

    if texto_sensivel(" ".join(x for x in partes if x)):
        raise _invalido("texto", MSG_SENSIVEL)


def _contar(s: Session, ctx: Contexto, conta: Conta, c: Conversa, cc: ConversaCliente, canal: str, texto: str | None,
            agora: datetime) -> execucao.Execucao:
    """A notícia deste cliente: a decisão `noticia` com a mensagem inteira. O e-mail sai pela fila de envios; pelo
    WhatsApp e por telefone, quem conta é a pessoa, e fica registrado."""
    contato = s.get(Contato, cc.contato_id) if cc.contato_id else None
    if contato is None:
        raise AppError(409, "sem_contato", "Este cliente ficou sem contato. Confira o cadastro dele.")
    r = s.get(Responsavel, cc.responsavel_id) if cc.responsavel_id else None
    quem = primeiro_nome(r.nome if r else None) or primeiro_nome(ctx.usuario.get("nome"))
    mensagem = (texto or textos.completo(c.roteiro if canal == "ligacao" else c.texto, canal,
                                         primeiro_nome(contato.nome), quem, conta.nome))[:1500]
    d = Decisao(
        conta_id=ctx.conta_id, camada="cliente", tipo=NOTICIA, conversa_id=c.id, empresa_id=cc.empresa_id,
        contato_id=contato.id, responsavel_id=cc.responsavel_id, titulo=cortar(c.frase, 200),
        porque=f"Notícia contada por {ctx.usuario.get('nome') or 'gestor'}.",
        dados={"conversa": c.id, "empresa": s.get(Empresa, cc.empresa_id).nome, "contato": contato.nome,
               "responsavel": r.nome if r else None},
        canal=canal, texto=mensagem, texto_original=mensagem, assunto=c.assunto if canal == "email" else None,
        expira_em=agora + JANELA, situacao="aceita", aceite="caso_a_caso", decidida_por=ctx.usuario_id,
        decidida_por_nome=ctx.usuario.get("nome"), decidida_em=agora, criada_em=agora, atualizada_em=agora)
    s.add(d)
    s.flush()
    cc.decisao_id, cc.canal, cc.fora = d.id, canal, False
    if canal == "email":
        return execucao.executar(s, d, agora)
    if motivo := execucao.impedimento(s, d, contato, agora):
        return execucao._falhar(d, motivo)
    execucao.concluir(d, agora)
    return execucao.NADA


def _passar_clientes(s: Session, ctx: Contexto, sai: Responsavel, entra: Responsavel) -> None:
    """Quem entra passa a cuidar dos clientes, dos planos de ação abertos e dos toques que esperavam quem saiu."""
    desfecho.marcar(s, "manual", ctx.usuario_id)
    s.execute(update(Empresa).where(Empresa.responsavel_id == sai.id).values(responsavel_id=entra.id))
    s.execute(update(Acao).where(Acao.responsavel_id == sai.id, Acao.situacao.in_(("a_fazer", "em_andamento")))
              .values(responsavel_id=entra.id))
    for d in s.scalars(select(Decisao).where(Decisao.responsavel_id == sai.id, Decisao.situacao == "pendente")
                       .with_for_update()):
        geracao.trocar_quem_fala(s, d, sai, entra)
    s.flush()


def comecar(ctx: Contexto, dados) -> tuple[dict, execucao.Execucao]:
    agora = relogio.agora()
    if dados.tipo == "vendedor" and "contatos.editar" not in ctx.permissoes:
        raise AppError(403, "sem_permissao", "Seu perfil não pode trocar quem cuida dos clientes.")
    with em_conta(ctx.conta_id) as s:
        travar(s, f"conversas:{ctx.conta_id}")
        _exigir(s)
        conta = s.get(Conta, ctx.conta_id)
        t, numeros = _textos(s, conta, dados, grupos.hoje_de(agora))
        c = Conversa(tipo=dados.tipo, frase=t.frase, dados={**numeros, "para": dados.para},
                     texto=dados.texto or t.texto, roteiro=dados.roteiro or t.roteiro,
                     assunto=dados.assunto or t.assunto, criada_por=ctx.usuario_id,
                     criada_por_nome=ctx.usuario.get("nome"), criada_em=agora)
        _conferir_texto(conta, c.texto, c.roteiro, c.assunto)
        recentes = list(s.scalars(select(Conversa).where(Conversa.criada_em >= agora - timedelta(days=1))))
        if any((x.tipo, x.frase, x.encerrada_em) == (c.tipo, c.frase, None)
               and agora - x.criada_em < timedelta(minutes=10) for x in recentes):
            raise AppError(409, "ja_comecou", MSG_REPETIDA)
        if len(recentes) >= MAX_POR_DIA:
            raise AppError(409, "muitas_conversas", MSG_MUITAS)
        lista, _, _ = _quem(s, dados, agora, compras.ultima_nota(s) is not None)
        if not lista:
            raise AppError(409, "sem_clientes", MSG_NINGUEM)
        entra = None
        if dados.tipo == "vendedor":
            entra = numeros["entra"]["id"]
            _passar_clientes(s, ctx, s.get(Responsavel, dados.sai_id), s.get(Responsavel, entra))
        s.add(c)
        s.flush()
        mudados = [a for a in lista if dados.grupos.get(a.empresa_id, a.grupo) != a.grupo]
        contatos = grupos.Contatos(s, [a.empresa_id for a in mudados], agora)
        for a in mudados:  # a pessoa mudou de grupo na tela
            a.grupo = dados.grupos[a.empresa_id]
            if a.grupo != "esperar" or a.motivo in (None, "pesa"):
                a.motivo = "pedido"
            grupos.ligar_contato(contatos, a, dados.por_onde)
        linhas = [ConversaCliente(conversa_id=c.id, empresa_id=a.empresa_id, contato_id=a.contato.id, grupo=a.grupo,
                                  responsavel_id=entra or (a.responsavel[0] if a.responsavel else None),
                                  motivo=a.motivo, canal=a.canal, valor_mes=a.por_mes) for a in lista]
        s.add_all(linhas)
        s.flush()
        _nomes = list(s.scalars(select(Empresa).where(Empresa.id.in_([a.empresa_id for a in lista]))))  # noqa: F841
        saida = execucao.NADA
        for a, cc in zip(lista, linhas, strict=True):
            if a.grupo != "avisar" or a.canal != "email":
                continue
            if gratis.reservar_email(s, conta):
                saida += _contar(s, ctx, conta, c, cc, "email", None, agora)
            elif outro := next((x for x in a.canais if x != "email"), None):  # os e-mails do Grátis acabaram
                cc.canal = outro
        s.flush()
        resultado = _json(s, ctx, c, agora)
        registrar(s, "conversa_iniciada", "sucesso", {"conversa": c.id, "tipo": c.tipo, "clientes": len(lista),
                                                      "avisados": resultado["soma"]["enviando"]},
                  usuario_id=ctx.usuario_id)
        return resultado, saida


# ---- como está ------------------------------------------------------------------------------------------------------

def _situacao(cc: ConversaCliente, d: Decisao | None, podem: set[int]) -> str:
    if d is not None:
        return {"executada": "contado", "falhou": "falhou"}.get(d.situacao, "enviando")
    if cc.fora:
        return "fora"
    return "espera" if cc.grupo == "esperar" and cc.empresa_id not in podem else "vez"


def _ja_podem(s: Session, ids: list[int], agora: datetime) -> tuple[set[int], dict[int, grupos.Alguem]]:
    """Dos que esperavam, quem já pode ouvir (nada mais o segura), e como está cada um."""
    if not ids:
        return set(), {}
    como = {a.empresa_id: a for a in grupos.retrato(s, agora, Empresa.id.in_(ids))}
    return {i for i, a in como.items() if a.motivo is None}, como


def _depois(d: Decisao, c: Conversa, dias: list, passo: int | None, hoje: date) -> str:
    """O que as compras contam depois da notícia: comprou, ainda é cedo ou parou."""
    base = leitura.dia(d.executada_em)
    if c.tipo == "preco":  # comprar antes de o preço subir ainda não é resposta
        base = max(base, date.fromisoformat(c.dados["a_partir"]) - timedelta(days=1))
    if any(base < dia <= base + JANELA for dia, _ in dias):
        return "comprou"
    return "cedo" if (hoje - base).days < max(CEDO, 2 * (passo or 0)) else "parou"


def _linhas(s: Session, conversa_id: int) -> list:
    return s.execute(select(ConversaCliente, Decisao, Empresa, Contato, Responsavel.nome)
                     .join(Empresa, Empresa.id == ConversaCliente.empresa_id)
                     .outerjoin(Decisao, Decisao.id == ConversaCliente.decisao_id)
                     .outerjoin(Contato, Contato.id == ConversaCliente.contato_id)
                     .outerjoin(Responsavel, Responsavel.id == ConversaCliente.responsavel_id)
                     .where(ConversaCliente.conversa_id == conversa_id)
                     .order_by(ConversaCliente.valor_mes.desc().nulls_last(), Empresa.nome, ConversaCliente.id)).all()


def _json(s: Session, ctx: Contexto, c: Conversa, agora: datetime) -> dict:
    hoje, conta = grupos.hoje_de(agora), s.get(Conta, ctx.conta_id)
    linhas = _linhas(s, c.id)
    ids = [cc.empresa_id for cc, *_ in linhas]
    podem, como = _ja_podem(s, [cc.empresa_id for cc, d, *_ in linhas if cc.grupo == "esperar" and d is None
                                and not cc.fora], agora)
    tem_compras = compras.ultima_nota(s) is not None
    por = compras._por_dia(s, hoje - timedelta(days=leitura.DIAS_RITMO), ids) if tem_compras and ids else {}
    falas = leitura.respostas(s, hoje, leitura.DIAS, ids) if ids else {}
    canais = grupos.Contatos(s, ids, agora)
    eu = primeiro_nome(ctx.usuario.get("nome"))
    clientes, soma = [], {"contado": 0, "enviando": 0, "vez": 0, "falhou": 0, "espera": 0, "fora": 0}
    depois, a_mais = {"comprou": 0, "cedo": 0, "parou": 0}, 0.0
    for cc, d, e, contato, responsavel in linhas:
        sit = _situacao(cc, d, podem)
        soma[sit] += 1
        dias = por.get(e.id, [])
        r = leitura.ritmo(dias, hoje)
        fez = _depois(d, c, dias, r["passo"], hoje) if sit == "contado" and tem_compras else None
        if fez:
            depois[fez] += 1
            if fez == "comprou" and c.tipo == "preco":
                a_mais += float(cc.valor_mes or 0) * c.dados["percentual"] / 100
        agora_esta = como.get(e.id)
        serve = canais.canais(contato) if contato is not None and contato.ativo else ()
        falta = sit in ("vez", "falhou", "espera")
        clientes.append({
            "id": e.id, "nome": e.nome, "por_mes": float(cc.valor_mes) if cc.valor_mes is not None else None,
            "compras": r["situacao"], "nota": falas[e.id][0] if e.id in falas else None, "situacao": sit,
            "grupo": cc.grupo, "motivo": agora_esta.motivo if agora_esta else cc.motivo,
            "dias": agora_esta.dias if agora_esta else None, "ja_pode": e.id in podem, "depois": fez,
            "canal": (cc.canal if cc.canal in serve else next(iter(serve), None)) if falta else cc.canal,
            "canais": list(serve),
            "contato": {"id": contato.id, "nome": contato.nome, "telefone": contato.telefone,
                        "celular": celular(contato.telefone)} if contato else None,
            "quem": primeiro_nome(responsavel) or eu, "erro": d.erro if sit == "falhou" else None,
            "contado_em": d.executada_em if d else None, "sai_em": d.executar_em if d else None})
    return {
        "id": c.id, "hoje": hoje, "tipo": c.tipo, "frase": c.frase, "dados": c.dados,
        # a tela monta a mensagem de cada um com a saudação (`textos.completo`)
        "texto": c.texto, "roteiro": c.roteiro, "conta": conta.nome,
        "criada_em": c.criada_em, "criada_por": c.criada_por_nome, "encerrada_em": c.encerrada_em,
        "aberta": c.encerrada_em is None and agora - c.criada_em < VALIDADE, "total": len(clientes), "soma": soma,
        "depois": {**depois, "a_mais": round(a_mais, 2) if c.tipo == "preco" else None} if tem_compras else None,
        "clientes": clientes,
    }


def _achar(s: Session, conversa_id: int, travada: bool = False) -> Conversa:
    c = s.get(Conversa, conversa_id, with_for_update=travada or None)
    if c is None:
        raise nao_encontrado("Conversa não encontrada.")
    return c


def ver(ctx: Contexto, conversa_id: int) -> dict:
    with em_conta(ctx.conta_id) as s:
        return _json(s, ctx, _achar(s, conversa_id), relogio.agora())


def listar(ctx: Contexto) -> dict:
    """As conversas mais novas, com quantos já sabem e quantos continuaram comprando."""
    agora = relogio.agora()
    with em_conta(ctx.conta_id) as s:
        achadas = list(s.scalars(select(Conversa).order_by(Conversa.criada_em.desc(), Conversa.id.desc())
                                 .limit(MAX_LISTA)))
        return {"hoje": grupos.hoje_de(agora),
                "conversas": [{k: v for k, v in _json(s, ctx, c, agora).items() if k not in FORA_DA_LISTA}
                              for c in achadas]}


# ---- um cliente por vez ---------------------------------------------------------------------------------------------

def _aberta(s: Session, conversa_id: int) -> Conversa:
    c = _achar(s, conversa_id, True)
    if c.encerrada_em is not None:
        raise AppError(409, "encerrada", "Esta conversa já terminou.")
    return c


def cliente(ctx: Contexto, conversa_id: int, empresa_id: int, dados) -> tuple[dict, execucao.Execucao]:
    agora = relogio.agora()
    with em_conta(ctx.conta_id) as s:
        c, conta = _aberta(s, conversa_id), s.get(Conta, ctx.conta_id)
        cc = s.scalar(select(ConversaCliente).where(ConversaCliente.conversa_id == c.id,
                                                    ConversaCliente.empresa_id == empresa_id).with_for_update())
        if cc is None:
            raise nao_encontrado("Este cliente não está na conversa.")
        d = s.get(Decisao, cc.decisao_id, with_for_update=True) if cc.decisao_id else None
        saida = execucao.NADA
        if dados.acao == "contei":
            if d is None or d.situacao == "falhou":  # o segundo clique não conta duas vezes
                canal = dados.canal or cc.canal or "ligacao"
                _exigir(s)
                _conferir_texto(conta, dados.texto)
                if canal == "email" and not gratis.reservar_email(s, conta):
                    raise AppError(409, "sem_envios", gratis.mensagem_envios(s, conta) or "Os e-mails acabaram.")
                saida = _contar(s, ctx, conta, c, cc, canal, dados.texto, agora)
        else:
            # o e-mail que espera a hora ainda não saiu, e no WhatsApp e no telefone foi a pessoa quem marcou: dá para
            # voltar atrás
            if d is not None and (d.situacao == "aceita" and d.executar_em is not None
                                  or d.situacao == "executada" and d.canal != "email"):
                cc.decisao_id = None
                s.flush()
                s.delete(d)
            elif d is not None and d.situacao != "falhou":
                raise AppError(409, "ja_sabe", "Este cliente já sabe da notícia.")
            cc.decisao_id, cc.fora = None, dados.acao == "fora"
        s.flush()
        return _json(s, ctx, c, agora), saida


def encerrar(ctx: Contexto, conversa_id: int) -> dict:
    """A conversa acabou: o e-mail que ainda esperava a hora não sai mais. O que foi contado continua contado."""
    agora = relogio.agora()
    with em_conta(ctx.conta_id) as s:
        c = _achar(s, conversa_id, True)
        if c.encerrada_em is None:
            c.encerrada_em = agora
            s.flush()
            s.execute(delete(Decisao).where(Decisao.conversa_id == c.id, Decisao.situacao == "aceita",
                                            Decisao.executar_em.is_not(None)))
            registrar(s, "conversa_encerrada", "info", {"conversa": c.id}, usuario_id=ctx.usuario_id)
            s.expire_all()
        return _json(s, ctx, _achar(s, conversa_id), agora)


def em_curso(s: Session, agora: datetime) -> dict | None:
    """Para a tela Hoje: a conversa aberta mais nova que ainda pede alguma coisa, com quantos faltam ouvir e, quando é
    um só, quem. Quem ainda não pode ouvir não conta."""
    for c in s.scalars(select(Conversa).where(Conversa.encerrada_em.is_(None), Conversa.criada_em > agora - VALIDADE)
                       .order_by(Conversa.criada_em.desc(), Conversa.id.desc()).limit(3)):
        abertos = s.execute(select(ConversaCliente.empresa_id, ConversaCliente.grupo, Empresa.nome)
                            .join(Empresa, Empresa.id == ConversaCliente.empresa_id)
                            .outerjoin(Decisao, Decisao.id == ConversaCliente.decisao_id)
                            .where(ConversaCliente.conversa_id == c.id, ConversaCliente.fora.is_(False),
                                   (Decisao.id.is_(None)) | (Decisao.situacao == "falhou"))).all()
        podem, _ = _ja_podem(s, [e for e, grupo, _ in abertos if grupo == "esperar"], agora)
        faltam = [nome for e, grupo, nome in abertos if grupo != "esperar" or e in podem]
        if faltam:
            return {"id": c.id, "tipo": c.tipo, "faltam": len(faltam), "nome": faltam[0] if len(faltam) == 1 else None}
    return None
