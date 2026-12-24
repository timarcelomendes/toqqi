"""Execução das decisões aceitas e medição do resultado (docs/api-decisoes.md §5 e §6).

Aceita (caso a caso, pela tela, ou pelo aceite permanente, pela tarefa), a decisão é executada pelo canal:
- **E-mail:** sai pela fila de envios (tipo `decisao`, com o visual dos e-mails da conta e o link de descadastro),
  só dentro da janela de envios da conta; fora dela, a decisão fica 'aceita' com `executar_em` = a próxima abertura da
  janela, e a tarefa manda nessa hora. A decisão fica 'aceita' até o envio terminar: enviado → 'executada'; erro →
  'falhou' (com o motivo).
- **WhatsApp:** o Toqqi não manda pelo número da empresa: o responsável recebe por e-mail (e no canal do Teams, se
  tiver) a mensagem pronta com o botão que abre a conversa no WhatsApp dele (wa.me), e a tela mostra o mesmo link para
  quem aceitou. A decisão fica 'executada' na hora.
- **Ligação:** o responsável recebe o roteiro e o telefone; 'executada' na hora.
Em todos, a ação do detrator passa de "a fazer" para "em andamento" (o contato começou). No retorno do plano
concluído (`retorno_concluido`), o plano fica com o retorno registrado (o texto e a hora, como o "Avisar o cliente" da
tela do plano): no e-mail, quando o envio entra na fila (e volta atrás se o envio falhar); no WhatsApp, na hora.

Limites duros, conferidos de novo na hora de executar: contato que saiu da lista não recebe mensagem (e-mail nem
WhatsApp); no máximo 1 mensagem do Toqqi por contato a cada 14 dias; e-mail só com o provedor configurado.

Resultado (§6), na tarefa: a decisão executada fecha quando a empresa volta a comprar (uma nota fiscal até 60 dias
depois) ou quando os 60 dias acabam. Guarda {voltou, voltou_em, nota_depois (a primeira nota do contato ou da empresa
depois, até 90 dias), acao_concluida, perdida, sem_compras (a conta não tem notas de ERP)}. Recuperado = voltou e não
está perdida; o valor recuperado é o valor em jogo.
"""
import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from urllib.parse import quote

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from toqqi.core import email, relogio, teams
from toqqi.core.config import config
from toqqi.core.db import em_conta, modo_sistema
from toqqi.core.ia import cortar
from toqqi.modelos import Acao, Contato, Decisao, Empresa, NotaFiscal, Responsavel, Resposta
from toqqi.modulos.decisoes import configuracao
from toqqi.modulos.decisoes.compras import voltou_ao_normal
from toqqi.modulos.decisoes.geracao import CONCLUIDO, QUEDA, contato_recente
from toqqi.modulos.decisoes.regras import JANELA_NOTA_DEPOIS, JANELA_RESULTADO, NOTICIA, PROPRIOS, celular
from toqqi.modulos.envios.configuracao import na_janela, provedor_ok
from toqqi.modulos.envios.configuracao import obter as obter_envios
from toqqi.modulos.envios.descadastro import esta_descadastrado
from toqqi.modulos.envios.processamento import novo_envio

log = logging.getLogger("toqqi.decisoes")

LOTE = 200
MSG_SAIU = "O contato saiu da lista e não recebe mensagens da sua empresa."
MSG_RECENTE = "O contato já recebeu uma mensagem do Toqqi nos últimos 14 dias."
MSG_SEM_EMAIL = "O contato não tem e-mail."
MSG_SEM_CELULAR = "O contato não tem celular para o WhatsApp."
MSG_SEM_TELEFONE = "O contato não tem telefone."
MSG_PROVEDOR = "O envio de e-mails não está configurado."
MSG_SEM_CONTATO = "O contato foi excluído."
MSG_JA_AVISADO = "O cliente já foi avisado sobre este plano de ação."


@dataclass
class Aviso:
    """O aviso ao responsável (mensagem pronta ou roteiro), enviado depois do commit."""
    conta_id: int
    para: str | None
    teams: str | None
    assunto: str
    paragrafos: list[str]
    botao: tuple[str, str] | None


@dataclass
class Execucao:
    envios: list[tuple[int, int]]
    avisos: list[Aviso]

    def __add__(self, outra: "Execucao") -> "Execucao":
        return Execucao(self.envios + outra.envios, self.avisos + outra.avisos)


NADA = Execucao([], [])


def link_whatsapp(telefone: str | None, texto: str | None) -> str | None:
    cel = celular(telefone)
    if cel is None or not texto:
        return None
    return f"https://wa.me/{cel}?text={quote(texto, safe='')}"


def proxima_janela(cfg, agora: datetime) -> datetime:
    """A próxima abertura da janela de envios (o mesmo dia, se ainda não abriu; os fins de semana ficam de fora com
    "só dias úteis")."""
    local = agora.astimezone(relogio.FUSO)
    for i in range(0, 8):
        dia = local.date() + timedelta(days=i)
        if cfg.so_dias_uteis and dia.weekday() >= 5:
            continue
        inicio = datetime.combine(dia, cfg.janela_inicio, tzinfo=relogio.FUSO)
        if i == 0 and local >= inicio:
            if local.time() < cfg.janela_fim:
                return local
            continue
        return inicio
    return local + timedelta(days=1)


def _url(caminho: str) -> str:
    return f"{config().FRONTEND_URL.rstrip('/')}{caminho}"


def _falhar(d: Decisao, motivo: str) -> Execucao:
    d.situacao, d.erro, d.executar_em = "falhou", motivo[:500], None
    d.atualizada_em = relogio.agora()
    return NADA


def concluir(d: Decisao, agora: datetime) -> None:
    d.situacao, d.erro, d.executar_em = "executada", None, None
    d.executada_em = agora
    d.conferir_em = agora + JANELA_RESULTADO
    d.atualizada_em = agora


def _andamento(s: Session, d: Decisao, agora: datetime) -> None:
    """A ação do detrator começa: "a fazer" → "em andamento"."""
    a = s.get(Acao, d.acao_id, with_for_update=True) if d.acao_id else None
    if a is not None and a.situacao == "a_fazer":
        a.situacao = "em_andamento"
        a.iniciada_em = a.iniciada_em or agora
        a.atualizada_em = agora


def _efeito_na_acao(s: Session, d: Decisao, agora: datetime) -> None:
    """Detrator: o plano começa. Plano concluído: o retorno fica registrado no plano."""
    if d.tipo != CONCLUIDO:
        _andamento(s, d, agora)
        return
    a = s.get(Acao, d.acao_id, with_for_update=True) if d.acao_id else None
    if a is not None and a.retorno_em is None:
        a.retorno_texto, a.retorno_em = d.texto, agora


def _ja_avisado(s: Session, d: Decisao) -> bool:
    if d.tipo != CONCLUIDO or d.acao_id is None:
        return False
    return s.scalar(select(Acao.retorno_em).where(Acao.id == d.acao_id)) is not None


def _telefone_br(telefone: str | None) -> str:
    d = "".join(ch for ch in telefone or "" if ch.isdigit())
    if d.startswith("55") and len(d) in (12, 13):
        d = d[2:]
    if len(d) == 11:
        return f"({d[:2]}) {d[2:7]}-{d[7:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return telefone or ""


def _aviso(s: Session, d: Decisao, contato: Contato, quem_aceitou_email: str | None) -> Aviso | None:
    """Mensagem pronta (WhatsApp) ou roteiro (ligação) para o responsável, por e-mail e Teams. None sem responsável,
    sem e-mail nem Teams, ou quando quem aceitou é o próprio responsável (a tela já mostra o link)."""
    r = s.get(Responsavel, d.responsavel_id) if d.responsavel_id else None
    if r is None:
        return None
    para = r.email if r.email and provedor_ok() else None
    if para and quem_aceitou_email and para.lower() == quem_aceitou_email.lower():
        para = None
    if not para and not r.teams_webhook:
        return None
    empresa = s.scalar(select(Empresa.nome).where(Empresa.id == d.empresa_id)) if d.empresa_id else None
    alvo = contato.nome + (f" ({empresa})" if empresa else "")
    quem = d.decidida_por_nome or "O gestor"
    paragrafos = [f"{quem} aceitou a decisão do Toqqi: {d.titulo}.", f"Por quê: {d.porque}"]
    if d.canal == "whatsapp":
        link = link_whatsapp(contato.telefone, d.texto)
        paragrafos += [f"Mensagem: {d.texto}", "Toque no botão para abrir a conversa no seu WhatsApp com a mensagem "
                       "pronta. Se quiser, ajuste antes de enviar."]
        assunto, botao = f"Mensagem pronta para {alvo}", ("Enviar pelo WhatsApp", link) if link else None
    else:
        paragrafos += [f"Telefone: {_telefone_br(contato.telefone)}", *(d.texto or "").split("\n")]
        caminho = f"/planos-de-acao/{d.acao_id}" if d.acao_id else "/decisoes"
        assunto, botao = f"Ligar para {alvo}", ("Abrir o plano de ação", _url(caminho))
    return Aviso(d.conta_id, para, r.teams_webhook or None, cortar(assunto, 150), [p for p in paragrafos if p], botao)


def adiar(quando: str, agora: datetime) -> datetime | None:
    """A hora de executar quem aceitou para depois: amanhã ou na próxima segunda, às 9h. None = agora."""
    hoje = agora.astimezone(relogio.FUSO).date()
    dias = {"amanha": 1, "segunda": 7 - hoje.weekday()}.get(quando)
    return None if dias is None else datetime.combine(hoje + timedelta(days=dias), time(9), tzinfo=relogio.FUSO)


def impedimento(s: Session, d: Decisao, contato: Contato | None, agora: datetime) -> str | None:
    """O que impede a decisão de sair agora pelo canal dela, ou None."""
    if contato is None:
        return MSG_SEM_CONTATO
    if _ja_avisado(s, d):
        return MSG_JA_AVISADO
    if d.canal in ("whatsapp", "email"):
        if not contato.recebe_pesquisas or esta_descadastrado(s, contato.email, contato.telefone):
            return MSG_SAIU
        # a notícia de uma conversa e a resposta a quem chamou pelo ímã não esperam os 14 dias
        esperam = d.tipo != NOTICIA and not (d.dados or {}).get("ima")
        if esperam and contato_recente(s, contato.id, agora, exceto=d.id,
                                       acao_id=d.acao_id if d.tipo == CONCLUIDO else None):
            return MSG_RECENTE
    if d.canal == "email":
        return MSG_SEM_EMAIL if not contato.email else MSG_PROVEDOR if not provedor_ok() else None
    if d.canal == "whatsapp":
        return MSG_SEM_CELULAR if celular(contato.telefone) is None else None
    return None if contato.telefone else MSG_SEM_TELEFONE


def executar(s: Session, d: Decisao, agora: datetime, quem_aceitou_email: str | None = None) -> Execucao:
    """Executa uma decisão que acabou de ser aceita (ou chegou a hora de executar). Na transação de quem chamou;
    os envios e os avisos saem depois do commit (`despachar`)."""
    contato = s.get(Contato, d.contato_id) if d.contato_id else None
    if motivo := impedimento(s, d, contato, agora):
        return _falhar(d, motivo)
    if d.canal == "email":
        cfg = obter_envios(s, criar=False)
        d.situacao = "aceita"
        if not na_janela(cfg, agora):
            d.executar_em = proxima_janela(cfg, agora)  # a tarefa manda quando a janela abrir
            d.atualizada_em = agora
            return NADA
        d.executar_em = None
        e = novo_envio(s, contato, "decisao", "automatico" if d.aceite == "permanente" else "manual",
                       decisao_id=d.id, usuario_id=d.decidida_por)
        _efeito_na_acao(s, d, agora)
        d.atualizada_em = agora
        return Execucao([(e.conta_id, e.id)], [])
    aviso = _aviso(s, d, contato, quem_aceitou_email)
    concluir(d, agora)
    _efeito_na_acao(s, d, agora)
    return Execucao([], [aviso] if aviso else [])


def envio_terminou(s: Session, decisao_id: int, erro: str | None) -> None:
    """O e-mail da decisão saiu (ou não): chamado pela fila de envios ao gravar o resultado."""
    d = s.get(Decisao, decisao_id, with_for_update=True)
    if d is None or d.situacao != "aceita":
        return
    if erro:
        d.situacao, d.erro = "falhou", erro[:500]
        d.atualizada_em = relogio.agora()
        if d.tipo == CONCLUIDO and d.acao_id is not None:  # o retorno não saiu: o plano volta a poder avisar
            a = s.get(Acao, d.acao_id, with_for_update=True)
            if a is not None and a.retorno_texto == d.texto:
                a.retorno_texto, a.retorno_em = None, None
    else:
        concluir(d, relogio.agora())


def despachar(execucao: Execucao) -> None:
    """Depois do commit: processa os envios e manda os avisos aos responsáveis. Não levanta exceção."""
    from toqqi.modulos.envios.processamento import processar_lista

    processar_lista(execucao.envios)
    for a in execucao.avisos:
        if a.para:
            email.enviar(a.para, a.assunto, a.paragrafos, a.botao, conta_id=a.conta_id, tipo="decisao")
        if a.teams:
            try:
                teams.enviar(a.teams, teams.mensagem(a.assunto, a.paragrafos, a.botao))
            except teams.FalhaTeams as f:
                log.warning("Decisão não entregue no Teams (conta %s): %s", a.conta_id, f)
            except Exception:  # noqa: BLE001 - o aviso nunca derruba quem aceitou
                log.exception("Erro inesperado no aviso da decisão pelo Teams (conta %s).", a.conta_id)


# ---- agendadas (aceitas fora da janela) --------------------------------------------------------------

def executar_uma(conta_id: int, decisao_id: int, quem_aceitou_email: str | None = None,
                 mesmo_pausado: bool = False) -> bool:
    """Executa uma decisão aceita cuja hora chegou (e que ninguém desfez). Pausada, a conta segura as que esperam, menos
    as notícias, que não são decisões do Toqqi."""
    with em_conta(conta_id) as s:
        d = s.get(Decisao, decisao_id, with_for_update=True)
        if d is None or d.situacao != "aceita" or d.executar_em is None or d.executar_em > relogio.agora():
            return False
        if not mesmo_pausado and d.tipo != NOTICIA and configuracao.obter(s, criar=False).pausado:
            return False
        execucao = executar(s, d, relogio.agora(), quem_aceitou_email)
    despachar(execucao)
    return True


async def executar_depois(conta_id: int, decisao_id: int, segundos: int, quem_aceitou_email: str) -> None:
    """O toque de agora, passados os segundos em que dava para desfazer. Se o processo cair no meio, a tarefa
    `decisoes` executa na próxima rodada."""
    await asyncio.sleep(segundos + 0.2)
    try:
        await run_in_threadpool(executar_uma, conta_id, decisao_id, quem_aceitou_email, True)
    except Exception:  # noqa: BLE001 - a tarefa tenta de novo
        log.exception("Decisões: falha ao executar a decisão %s da conta %s depois da folga", decisao_id, conta_id)


def executar_agendadas() -> int:
    """Tarefa: as decisões aceitas fora da janela de envios cuja hora chegou. Devolve quantas saíram."""
    agora = relogio.agora()
    with modo_sistema() as s:
        pares = s.execute(select(Decisao.conta_id, Decisao.id).where(
            Decisao.situacao == "aceita", Decisao.executar_em.is_not(None), Decisao.executar_em <= agora)
            .order_by(Decisao.executar_em).limit(LOTE)).all()
    total = 0
    for conta_id, decisao_id in pares:
        try:
            total += executar_uma(conta_id, decisao_id)
        except Exception:  # noqa: BLE001 - uma decisão não derruba as outras
            log.exception("Decisões: falha ao executar a decisão %s da conta %s", decisao_id, conta_id)
    return total


# ---- expirar --------------------------------------------------------------------------------------------

def expirar() -> int:
    """Tarefa: as pendentes que passaram do prazo viram 'expiradas' (não decididas). Devolve quantas."""
    agora = relogio.agora()
    with modo_sistema() as s:
        contas = list(s.scalars(select(Decisao.conta_id).where(
            Decisao.situacao == "pendente", Decisao.expira_em <= agora).distinct()))
    total = 0
    for conta_id in contas:
        with em_conta(conta_id) as s:
            for d in s.scalars(select(Decisao).where(Decisao.situacao == "pendente", Decisao.expira_em <= agora)
                               .with_for_update(skip_locked=True)):
                d.situacao, d.atualizada_em = "expirada", agora
                if d.ia_reservada_em is None and d.ia_situacao == "pendente":
                    d.ia_situacao = None
                total += 1
    return total


# ---- resultado (§6) ---------------------------------------------------------------------------------------

def medir(s: Session, d: Decisao, agora: datetime, tem_notas: bool) -> dict | None:
    """O resultado da decisão executada, ou None enquanto não fecha."""
    base = d.executada_em
    voltou_em = None
    if d.empresa_id is not None and tem_notas:
        voltou_em = s.scalar(select(func.min(NotaFiscal.emitida_em)).where(
            NotaFiscal.empresa_id == d.empresa_id, NotaFiscal.emitida_em > base,
            NotaFiscal.emitida_em <= base + JANELA_RESULTADO))
        if voltou_em is not None and d.tipo == QUEDA and (d.dados or {}).get("sinal") == "caiu":
            # quem só diminuiu continua comprando: "voltou" é chegar perto do normal de novo
            voltou_em = voltou_ao_normal(s, d.empresa_id, base, base + JANELA_RESULTADO, d.dados.get("normal") or 0)
    if voltou_em is None and (d.conferir_em is None or agora < d.conferir_em):
        return None
    alvo = []
    if d.contato_id is not None:
        alvo.append(Resposta.contato_id == d.contato_id)
    if d.empresa_id is not None:
        alvo.append(Resposta.empresa_id == d.empresa_id)
    nota_depois = s.scalar(select(Resposta.nota).where(
        or_(*alvo), Resposta.arquivada.is_(False), Resposta.nota.is_not(None), Resposta.id != d.resposta_id,
        Resposta.data_resposta > base, Resposta.data_resposta <= base + JANELA_NOTA_DEPOIS)
        .order_by(Resposta.data_resposta, Resposta.id).limit(1)) if alvo else None
    acao = s.get(Acao, d.acao_id) if d.acao_id else None
    empresa = s.get(Empresa, d.empresa_id) if d.empresa_id else None
    return {"voltou": voltou_em is not None, "voltou_em": voltou_em.isoformat() if voltou_em else None,
            "nota_depois": nota_depois, "acao_concluida": acao is not None and acao.situacao == "concluida",
            "perdida": empresa is not None and empresa.perdida_em is not None, "sem_compras": not tem_notas}


def medir_resultados() -> int:
    """Tarefa: fecha o resultado das decisões executadas (compra de volta antes dos 60 dias, ou os 60 dias)."""
    agora = relogio.agora()
    with modo_sistema() as s:
        contas = list(s.scalars(select(Decisao.conta_id).where(
            Decisao.situacao == "executada", Decisao.tipo.not_in(PROPRIOS), Decisao.resultado.is_(None)).distinct()))
    total = 0
    for conta_id in contas:
        try:
            with em_conta(conta_id) as s:
                tem_notas = bool(s.scalar(select(
                    select(NotaFiscal.id).where(NotaFiscal.conta_id == conta_id).exists())))
                for d in s.scalars(select(Decisao).where(Decisao.situacao == "executada", Decisao.tipo.not_in(PROPRIOS),
                                                         Decisao.resultado.is_(None))
                                   .order_by(Decisao.executada_em).limit(LOTE).with_for_update(skip_locked=True)):
                    resultado = medir(s, d, agora, tem_notas)
                    if resultado is not None:
                        d.resultado, d.atualizada_em = resultado, agora
                        total += 1
        except Exception:  # noqa: BLE001 - uma conta não derruba as outras
            log.exception("Decisões: falha ao medir os resultados da conta %s", conta_id)
    return total
