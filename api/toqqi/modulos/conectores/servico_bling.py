"""Etapa 5j, conector do Bling (ERP). Diferente do RD e do Omie, o Bling usa OAuth do aplicativo do Toqqi:
1. "Conectar com o Bling" leva o administrador à tela de autorização do Bling; a volta (`/publico/conectores/bling/
   retorno`) troca o código pelos tokens, guarda cifrados com o id da empresa no Bling e devolve ao site;
2. a sincronização roda em segundo plano (o Bling aceita 3 pedidos por segundo e o e-mail só vem no detalhe de cada
   contato): cada cliente ativo vira empresa + contato (`bling:<id>`), até MAX_DETALHES novos por vez; quem já existe é
   pulado sem consultar o detalhe, então cada rodada continua de onde a outra parou. Ela começa sozinha ao conectar,
   roda de novo uma vez por dia pela tarefa `conectores` (`sincronizar_diaria`) e também pelo botão "Sincronizar agora";
3. com "Pesquisar quando uma nota for emitida", o aviso do aplicativo (`invoice.created`, assinado com o client secret)
   acha a conta pelo `companyId` e manda a pesquisa NPS ao contato da nota, uma vez por evento; com "dias depois da
   nota" (`dias_apos_nota`, pedido de 19/12/2026: no e-commerce a nota sai antes da entrega), a pesquisa fica guardada
   na nota e a tarefa `conectores` envia no dia;
4. cada nota recebida (e, na primeira sincronização, as dos últimos 12 meses) vai para `notas_fiscais` e alimenta o
   valor mensal automático das empresas (`notas.py`)."""
import json
import logging
import secrets
import threading
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from urllib.parse import urlencode

import httpx
import jwt
from sqlalchemy import delete, select
from sqlalchemy.exc import DBAPIError

from toqqi.core import relogio
from toqqi.core.auditoria import registrar
from toqqi.core.config import config
from toqqi.core.db import em_conta, modo_sistema
from toqqi.core.deps import Contexto
from toqqi.core.errors import AppError, erro_do_banco
from toqqi.core.segredos import cifrar, decifrar
from toqqi.core.texto import telefone_canonico
from toqqi.modelos import BlingInstalacao, Conector, Conta, Contato, Empresa, NotaFiscal
from toqqi.modulos.conectores import bling, notas
from toqqi.modulos.conectores.servico import _hash, _texto
from toqqi.modulos.crescimento.indicacoes import reconhecer_pelas_notas
from toqqi.modulos.empresas.desfecho import marcar
from toqqi.modulos.integracoes import pesquisas
from toqqi.modulos.integracoes.chave import ContextoIntegracao
from toqqi.modulos.integracoes.esquemas import EmpresaEventoIn, PesquisaIn
from toqqi.modulos.assinatura import gratis

PROVEDOR = "bling"
RECURSO = "O conector do Bling"
MAX_CONTATOS = 5000
MAX_DETALHES = 600
log = logging.getLogger("toqqi.conectores")
MAX_NOTAS = 5000  # histórico: notas lidas no máximo (NF-e + NFC-e dos últimos 12 meses)
LOTE_VALORES = 150  # detalhes de nota lidos por conta e rodada (0,35 s cada: menos de 1 minuto)
LOTE_VALORES_TOTAL = 300  # ... e por rodada, somando as contas
RECURSO_DA_CHAVE = {"nfe": "/nfe", "nfce": "/nfce"}
VALIDADE_STATE = timedelta(minutes=15)
VALIDADE_INSTALACAO = timedelta(hours=24)
INTERVALO_AUTOMATICO = timedelta(hours=24)  # a sincronização sozinha, uma vez por dia
TRAVADA = timedelta(hours=2)  # "sincronizando" mais velho que isso: o processo caiu no meio, pode começar de novo

Depois = Callable[..., None]  # agenda para depois da resposta (BackgroundTasks.add_task)


def _obter(s, travar: bool = False) -> Conector | None:
    q = select(Conector).where(Conector.provedor == PROVEDOR)
    return s.scalar(q.with_for_update() if travar else q)


def _tokens(c: Conector) -> dict | None:
    texto = decifrar(c.token_cifrado)
    try:
        return json.loads(texto) if texto else None
    except ValueError:
        return None


def _json(c: Conector | None) -> dict:
    base = {"disponivel": bling.disponivel(), "eventos": list(bling.EVENTOS_PESQUISA)}
    if c is None:
        return {**base, "conectado": False}
    o = c.opcoes or {}
    return {**base, "conectado": True, "pesquisar_ao_faturar": bool(o.get("pesquisar_ao_faturar")),
            "dias_apos_nota": int(o.get("dias_apos_nota") or 0), "notas_importadas": o.get("notas_importadas"),
            "sincronizando": _em_andamento(o), "sincronizado_em": c.sincronizado_em, "resumo": c.resumo,
            "erro": c.erro, "conectado_em": c.criado_em,
            # 21/12/2026: o Bling recusou os tokens (vencidos, app trocado, acesso revogado): só conectar de novo resolve
            "reconectar": bool(c.erro and "Conecte de novo" in c.erro)}


def ver(ctx: Contexto) -> dict:
    with em_conta(ctx.conta_id) as s:
        return _json(_obter(s))


# ---- conectar (OAuth) ------------------------------------------------------------------------

def autorizar(ctx: Contexto) -> dict:
    gratis.exigir_recurso_ctx(ctx, RECURSO)
    if not bling.disponivel():
        raise AppError(503, "conector_indisponivel", "O conector do Bling ainda não está disponível.")
    state = jwt.encode({"c": ctx.conta_id, "u": ctx.usuario_id, "p": PROVEDOR, "n": secrets.token_hex(8),
                        "exp": datetime.now(timezone.utc) + VALIDADE_STATE}, config().JWT_SECRET, algorithm="HS256")
    return {"url": bling.url_autorizar(state)}


def _volta(resultado: str, motivo: str | None = None) -> str:
    base = f"{config().FRONTEND_URL.rstrip('/')}/integracoes?aba=crm&conector=bling&resultado={resultado}"
    return f"{base}&{urlencode({'motivo': motivo[:160]})}" if motivo else base


def _volta_loja(**params: str) -> str:
    return str(httpx.URL(f"{config().FRONTEND_URL.rstrip('/')}/conectar/bling", params=params))


def _tirar_de_outras_contas(empresa_bling: str | None, conta_id: int) -> int:
    """A mesma empresa do Bling ligada a outra conta do Toqqi passa para esta: quem acabou de autorizar no Bling provou
    que controla a empresa, e os avisos de nota acham a conta pelo `companyId` (duas contas com a mesma empresa ficariam
    ambíguas). A conexão antiga é apagada, com registro na auditoria daquela conta. Devolve quantas foram tiradas."""
    if not empresa_bling:
        return 0
    with modo_sistema() as s:
        antigas = s.scalars(select(Conector).where(Conector.provedor == PROVEDOR, Conector.conta_id != conta_id,
                                                   Conector.opcoes["empresa_bling"].astext == empresa_bling)).all()
        contas = [c.conta_id for c in antigas]
        for c in antigas:
            s.delete(c)
    for outra in contas:
        with em_conta(outra) as s:
            registrar(s, "conector_desligado", "atencao",
                      {"provedor": PROVEDOR, "motivo": "A empresa do Bling foi conectada a outra conta do Toqqi."})
    return len(contas)


def _gravar_conector(conta_id: int, usuario_id: int | None, tokens: dict, empresa_bling: str | None,
                     origem: str) -> None:
    with em_conta(conta_id) as s:
        c = _obter(s) or Conector(conta_id=conta_id, provedor=PROVEDOR)
        c.token_cifrado = cifrar(json.dumps(tokens))
        c.segredo_hash = c.segredo_hash or _hash(secrets.token_urlsafe(32))
        c.opcoes = {"pesquisar_ao_faturar": (c.opcoes or {}).get("pesquisar_ao_faturar", True),
                    "dias_apos_nota": int((c.opcoes or {}).get("dias_apos_nota") or 0), "empresa_bling": empresa_bling}
        c.erro, c.atualizado_em = None, relogio.agora()
        s.add(c)
        s.flush()
        registrar(s, "conector_ligado", "info", {"provedor": PROVEDOR, "origem": origem}, usuario_id=usuario_id)


def retorno(codigo: str | None, state: str | None, depois: Depois | None = None, erro: str | None = None,
            erro_descricao: str | None = None) -> str:
    """Endereço do site para onde o navegador volta. Começou no Toqqi (com `state`): Integrações com
    `resultado=ok|movido|erro|negado|plano` (movido: a empresa do Bling estava em outra conta e passou para esta). Começou na loja do Bling (sem `state` do Toqqi): /conectar/bling com
    o código da instalação (`instalacao=`) ou `resultado=erro|negado`. Conectado, a primeira sincronização é agendada
    em `depois`."""
    try:
        dados = jwt.decode(state or "", config().JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        return _instalacao_da_loja(codigo)
    if dados.get("p") != PROVEDOR:
        return _instalacao_da_loja(codigo)
    if not codigo:
        # 21/12/2026: o Bling voltou sem código; "negado" só quando a pessoa cancelou (access_denied ou nada)
        log.warning("Bling (conta %s): voltou sem código: %s %s", dados.get("c"), (erro or "-")[:80],
                    (erro_descricao or "")[:200])
        if erro and erro != "access_denied":
            return _volta("erro", motivo=f"{erro}: {erro_descricao}" if erro_descricao else erro)
        return _volta("negado")
    with em_conta(int(dados["c"])) as s:
        if s.scalar(select(Conta.situacao)) == gratis.GRATIS:
            return _volta("plano")  # a conta passou para o Grátis no meio da autorização
    try:
        tokens = bling.trocar_codigo(codigo)
        empresa_bling = bling.empresa(tokens)
    except bling.ErroBling as e:
        log.warning("Bling (conta %s): a volta da autorização não deu: %s", dados.get("c"), e)
        return _volta("chaves" if e.motivo == "chaves" else "erro")
    movidas = _tirar_de_outras_contas(empresa_bling, int(dados["c"]))
    _gravar_conector(int(dados["c"]), dados.get("u"), tokens, empresa_bling, "toqqi")
    _agendar_primeira(int(dados["c"]), dados.get("u"), depois)
    return _volta("movido" if movidas else "ok")


def _instalacao_da_loja(codigo: str | None) -> str:
    if not codigo or not bling.disponivel():
        return _volta_loja(resultado="negado" if bling.disponivel() else "erro")
    try:
        tokens = bling.trocar_codigo(codigo)
        empresa_bling = bling.empresa(tokens)
    except bling.ErroBling:
        return _volta_loja(resultado="erro")
    instalacao = secrets.token_urlsafe(32)
    with modo_sistema() as s:
        s.add(BlingInstalacao(codigo_hash=_hash(instalacao), tokens_cifrado=cifrar(json.dumps(tokens)),
                              empresa_bling=empresa_bling, expira_em=relogio.agora() + VALIDADE_INSTALACAO))
    return _volta_loja(instalacao=instalacao)


def ligar_instalacao(ctx: Contexto, instalacao: str, depois: Depois | None = None) -> dict:
    """Liga à conta de quem entrou a instalação feita pela loja do Bling (administrador; fora do Plano Grátis) e agenda
    a primeira sincronização em `depois`."""
    gratis.exigir_recurso_ctx(ctx, RECURSO)
    with modo_sistema() as s:
        pendente = s.scalar(select(BlingInstalacao).where(BlingInstalacao.codigo_hash == _hash(instalacao.strip()),
                                                          BlingInstalacao.expira_em > relogio.agora()))
        if pendente is None:
            raise AppError(404, "instalacao_vencida", "Esta instalação venceu ou já foi usada. Instale o Toqqi de novo "
                           "pela Central de Extensões do Bling ou conecte por Integrações.")
        tokens, empresa_bling = _tokens_texto(pendente.tokens_cifrado), pendente.empresa_bling
    if tokens is None:
        raise AppError(404, "instalacao_vencida", "Esta instalação não pode mais ser lida. Instale o Toqqi de novo.")
    movidas = _tirar_de_outras_contas(empresa_bling, ctx.conta_id)
    _gravar_conector(ctx.conta_id, ctx.usuario_id, tokens, empresa_bling, "loja")
    with modo_sistema() as s:
        s.execute(delete(BlingInstalacao).where(BlingInstalacao.codigo_hash == _hash(instalacao.strip())))
    _agendar_primeira(ctx.conta_id, ctx.usuario_id, depois)
    return ver(ctx) | {"movido": bool(movidas)}


def _tokens_texto(cifrado: str) -> dict | None:
    try:
        texto = decifrar(cifrado)
        return json.loads(texto) if texto else None
    except ValueError:
        return None


def limpar_instalacoes() -> int:
    """Tarefa `limpeza`: apaga as instalações pela loja que venceram sem ser ligadas a uma conta."""
    with modo_sistema() as s:
        return s.execute(delete(BlingInstalacao).where(BlingInstalacao.expira_em <= relogio.agora())).rowcount or 0


def _tokens_validos(conta_id: int) -> dict:
    """Os tokens da conta, renovados (e salvos) se o access token venceu."""
    with em_conta(conta_id) as s:
        c = _obter(s)
        tokens = _tokens(c) if c else None
    if not tokens:
        raise bling.ErroBling("O Bling não está conectado.")
    if not bling.vencido(tokens):
        return tokens
    # O Bling troca o refresh token a cada renovação: duas renovações ao mesmo tempo (o aviso e a rodada diária, por
    # exemplo) gastariam o mesmo refresh token, e a segunda derrubaria a conexão. A linha do conector fica travada
    # enquanto renova, e quem chega depois lê os tokens que o primeiro já salvou.
    with em_conta(conta_id) as s:
        c = _obter(s, travar=True)
        atuais = _tokens(c) if c else None
        if not atuais:
            raise bling.ErroBling("O Bling não está conectado.")
        if not bling.vencido(atuais):
            return atuais
        novos = bling.renovar(atuais["refresh"])
        tokens = {**novos, "refresh": novos.get("refresh") or atuais["refresh"]}
        c.token_cifrado = cifrar(json.dumps(tokens))
    return tokens


def homologacao(ctx: Contexto) -> dict:
    """Plataforma (superadmin): roda o teste de homologação do Bling com o Bling conectado na conta de quem pediu."""
    if not bling.disponivel():
        raise AppError(503, "conector_indisponivel", "Configure BLING_CLIENT_ID e BLING_CLIENT_SECRET no Render antes.")
    try:
        tokens = _tokens_validos(ctx.conta_id)
    except bling.ErroBling:
        raise AppError(409, "bling_desconectado", "Conecte o Bling nesta conta (Integrações › Bling) e rode o teste "
                       "de novo: o teste usa a conexão da sua conta.")

    def renovar(atuais: dict) -> dict:
        novos = bling.renovar(atuais["refresh"])
        novos = {**novos, "refresh": novos.get("refresh") or atuais["refresh"]}
        with em_conta(ctx.conta_id) as s:
            c = _obter(s)
            if c:
                c.token_cifrado = cifrar(json.dumps(novos))
        return novos

    try:
        r = bling.homologacao(tokens, renovar)
    except bling.ErroBling as e:  # a renovação do token falhou
        r = {"ok": False, "passos": [], "erro": str(e), "total_ms": None}
    with em_conta(ctx.conta_id) as s:
        registrar(s, "bling_homologacao", "info", {"ok": r["ok"], "total_ms": r["total_ms"]}, usuario_id=ctx.usuario_id)
    return r


def alterar(ctx: Contexto, pesquisar: bool | None, dias: int | None = None) -> dict:
    """Liga/desliga a pesquisa na nota e o atraso (dias depois da nota; 0 = na hora). None = não muda."""
    gratis.exigir_recurso_ctx(ctx, RECURSO)
    with em_conta(ctx.conta_id) as s:
        c = _obter(s)
        if c is None:
            raise AppError(404, "nao_encontrado", "O Bling não está conectado.")
        novas = {}
        if pesquisar is not None:
            novas["pesquisar_ao_faturar"] = pesquisar
        if dias is not None:
            novas["dias_apos_nota"] = dias
        c.opcoes = {**(c.opcoes or {}), **novas}
        return _json(c)


def desconectar(ctx: Contexto) -> None:
    with em_conta(ctx.conta_id) as s:
        c = _obter(s)
        if c is not None:
            s.delete(c)
            registrar(s, "conector_desligado", "info", {"provedor": PROVEDOR}, usuario_id=ctx.usuario_id)


# ---- sincronizar (em segundo plano) -----------------------------------------------------------

def _momento(o: dict) -> datetime | None:
    try:
        return datetime.fromisoformat(o["sincronizacao_iniciada_em"])
    except (KeyError, TypeError, ValueError):
        return None


def _em_andamento(o: dict) -> bool:
    """Sincronizando de verdade: a marca sem a hora de início (anterior a ela) ou mais velha que TRAVADA não segura."""
    inicio = _momento(o)
    return bool(o.get("sincronizando")) and inicio is not None and relogio.agora() - inicio < TRAVADA


def _marcar_inicio(c: Conector) -> None:
    c.opcoes = {**(c.opcoes or {}), "sincronizando": True, "sincronizacao_iniciada_em": relogio.agora().isoformat()}


def iniciar_sincronizacao(ctx: Contexto) -> dict:
    gratis.exigir_recurso_ctx(ctx, RECURSO)
    with em_conta(ctx.conta_id) as s:
        c = _obter(s)
        if c is None:
            raise AppError(404, "nao_encontrado", "O Bling não está conectado.")
        if _em_andamento(c.opcoes or {}):
            raise AppError(409, "em_andamento", "A sincronização com o Bling já está em andamento.")
        _marcar_inicio(c)
        return _json(c)


def _iniciar_automatica(conta_id: int) -> bool:
    """Marca o começo de uma sincronização que ninguém pediu (ao conectar, ou a diária). False: Plano Grátis, sem Bling
    ou outra já em andamento."""
    with em_conta(conta_id) as s:
        if s.scalar(select(Conta.situacao)) == gratis.GRATIS:
            return False
        c = _obter(s)
        if c is None or _em_andamento(c.opcoes or {}):
            return False
        _marcar_inicio(c)
        return True


def _agendar_primeira(conta_id: int, usuario_id: int | None, depois: Depois | None) -> None:
    if depois is not None and _iniciar_automatica(conta_id):
        depois(sincronizar, conta_id, usuario_id)


def _em_segundo_plano(contas: list[int]) -> None:
    """Uma linha de execução para todas, uma conta depois da outra (o Bling limita os pedidos por segundo). Não é
    daemon: pela linha de comando, o processo espera ela acabar."""
    def rodar() -> None:
        for conta_id in contas:
            try:
                sincronizar(conta_id, None)
            except Exception:  # noqa: BLE001 - `sincronizar` já registrou o erro no conector; segue para a próxima
                pass
    threading.Thread(target=rodar, name="bling-sincronizacao-diaria", daemon=False).start()


def sincronizar_diaria() -> dict:
    """Tarefa `conectores`: começa, em segundo plano, a sincronização das contas com o Bling cuja última começou há mais
    de 24 h (ou nunca), fora do Plano Grátis. Traz os clientes cadastrados no Bling desde a última vez: quem já existe é
    pulado sem consultar o detalhe. A tarefa não espera (a rodada de uma conta grande leva minutos). Devolve
    {iniciadas}."""
    limite = relogio.agora() - INTERVALO_AUTOMATICO
    with modo_sistema() as s:
        linhas = s.execute(select(Conector.conta_id, Conector.opcoes).join(Conta, Conta.id == Conector.conta_id)
                           .where(Conector.provedor == PROVEDOR, Conta.situacao != gratis.GRATIS)
                           .order_by(Conector.conta_id)).all()
    devidas = [conta_id for conta_id, o in linhas if (_momento(o or {}) or datetime.min.replace(tzinfo=timezone.utc))
               <= limite]
    iniciadas = [conta_id for conta_id in devidas if _iniciar_automatica(conta_id)]
    if iniciadas:
        _em_segundo_plano(iniciadas)
    return {"iniciadas": len(iniciadas)}


def _fim(conta_id: int, resumo: dict | None, erro: str | None, usuario_id: int | None) -> None:
    with em_conta(conta_id) as s:
        c = _obter(s)
        if c is None:
            return
        c.opcoes = {**(c.opcoes or {}), "sincronizando": False}
        c.erro = erro
        if resumo is not None:
            c.sincronizado_em, c.resumo = relogio.agora(), resumo
            registrar(s, "conector_sincronizado", "info", {"provedor": PROVEDOR, **resumo}, usuario_id=usuario_id)


def sincronizar(conta_id: int, usuario_id: int | None) -> None:
    """Roda depois da resposta (BackgroundTasks). Nunca levanta: o resultado fica no conector."""
    r = {"empresas_novas": 0, "empresas_existentes": 0, "contatos_novos": 0, "contatos_existentes": 0,
         "sem_email_ou_telefone": 0, "inativos": 0, "limite_do_plano": False, "cortado": False}
    try:
        tokens = _tokens_validos(conta_id)
        lista = [x for x in bling.contatos(tokens, MAX_CONTATOS)]
        r["cortado"] = len(lista) >= MAX_CONTATOS
        detalhes = 0
        for item in lista:
            bid = str(item.get("id") or "")
            if not bid:
                continue
            if not bling.ativo(item):
                r["inativos"] += 1
                continue
            externo = f"bling:{bid}"
            with em_conta(conta_id) as s:
                if s.scalar(select(Contato.id).where(Contato.codigo_externo == externo).limit(1)):
                    r["contatos_existentes"] += 1
                    continue
            if detalhes >= MAX_DETALHES:
                r["cortado"] = True
                break
            detalhes += 1
            det = {**item, **bling.contato(tokens, bid)}
            if not _gravar(conta_id, usuario_id, det, externo, r):
                break
        try:
            importar_notas(conta_id)  # uma vez por conexão: o valor mensal pelas notas desde o primeiro dia
        except bling.ErroBling:
            pass  # sem as notas agora (escopo ou falha do Bling): os clientes já vieram; tenta na próxima sincronização
        _fim(conta_id, r, None, usuario_id)
    except bling.ErroBling as e:
        _fim(conta_id, None, str(e)[:300], usuario_id)
    except Exception:  # noqa: BLE001 - o conector não pode ficar "sincronizando" para sempre
        _fim(conta_id, None, "A sincronização com o Bling falhou. Tente de novo.", usuario_id)
        raise


def _gravar(conta_id: int, usuario_id: int | None, det: dict, externo: str, r: dict) -> bool:
    """Empresa + contato de um cliente do Bling. False = parou no limite do plano."""
    nome = _texto(det.get("fantasia") or det.get("nome"), 200)
    if not nome:
        return True
    doc = bling.documento(det)
    email = bling.email(det)
    fone = telefone_canonico(bling.telefone(det) or "") or None
    with em_conta(conta_id) as s:
        marcar(s, "api", usuario_id)
        existe = s.scalar(select(Empresa.id).where((Empresa.codigo_externo == externo) | (Empresa.nome == nome)).limit(1))
        if existe:
            r["empresas_existentes"] += 1
        else:
            try:
                with s.begin_nested():
                    s.add(Empresa(nome=nome, documento=doc, codigo_externo=externo))
                    s.flush()
                r["empresas_novas"] += 1
            except DBAPIError:
                pass
        if not email and not fone:
            r["sem_email_ou_telefone"] += 1
            return True
        dados = SimpleNamespace(codigo_externo=externo, email=email, telefone=fone, nome=nome[:120],
                                empresa=SimpleNamespace(codigo_externo=externo, documento=doc, nome=nome))
        try:
            with s.begin_nested():
                pesquisas._contato(s, dados)
            r["contatos_novos"] += 1
        except DBAPIError as e:
            erro = erro_do_banco(e)
            if erro is not None and erro.status == 402:
                r["limite_do_plano"] = True
                return False
    return True


# ---- aviso do aplicativo (nota emitida) --------------------------------------------------------

def receber_aviso(corpo: bytes, assinatura: str | None) -> list:
    """Nota emitida (NF-e ou NFC-e): grava a nota (valor mensal automático, `notas.py`) e manda a pesquisa ao cliente,
    na hora ou, com `dias_apos_nota`, guardada para a tarefa `conectores` enviar depois. Nunca levanta."""
    if not bling.assinatura_valida(corpo, assinatura):
        return []
    try:
        aviso = json.loads(corpo)
    except ValueError:
        return []
    if not isinstance(aviso, dict) or aviso.get("event") not in bling.EVENTOS_PESQUISA:
        return []
    empresa_bling, dados = str(aviso.get("companyId") or ""), aviso.get("data") or {}
    if not isinstance(dados, dict):
        return []
    with modo_sistema() as s:
        achado = s.execute(select(Conector.conta_id, Conector.opcoes, Conta.nome).join(Conta, Conta.id == Conector.conta_id)
                           .where(Conector.provedor == PROVEDOR,
                                  Conector.opcoes["empresa_bling"].astext == empresa_bling)).first()
    if achado is None or not empresa_bling:
        return []
    conta_id, opcoes, conta_nome = achado
    opcoes = opcoes or {}
    contato_id = bling.contato_do_aviso(dados)
    if not contato_id:
        return []
    recurso = bling.RECURSO_DO_EVENTO[aviso["event"]]
    nota_id, numero = dados.get("id"), dados.get("numero") or dados.get("id")
    valor, emitida = bling.valor_nota(dados), bling.data_nota(dados)
    try:
        tokens = _tokens_validos(conta_id)
        if nota_id and (valor is None or emitida is None):
            det = bling.nota(tokens, recurso, str(nota_id))
            valor, emitida = valor if valor is not None else bling.valor_nota(det), emitida or bling.data_nota(det)
    except bling.ErroBling:
        return []
    externo = f"bling:{contato_id}"
    chave = f"{recurso[1:]}:{nota_id}" if nota_id else f"evento:{aviso.get('eventId') or numero}"
    pesquisa, dias = None, int(opcoes.get("dias_apos_nota") or 0)
    if opcoes.get("pesquisar_ao_faturar"):
        try:
            det = bling.contato(tokens, contato_id)
        except bling.ErroBling:
            det = {}
        email, fone = bling.email(det), telefone_canonico(bling.telefone(det) or "") or None
        nome = _texto(det.get("fantasia") or det.get("nome"), 120)
        if email or fone:
            try:
                pesquisa = PesquisaIn(email=email, telefone=fone, nome=nome, tipo="nps", evento="nota_emitida",
                                      empresa=EmpresaEventoIn(nome=nome, codigo_externo=externo) if nome else None,
                                      referencia=_texto(f"Nota {numero}" if numero else None, 120),
                                      id_evento=_texto(f"bling:{aviso.get('eventId') or numero}", 100))
            except ValueError as e:
                _anotar_erro(conta_id, str(e))
    adiar = pesquisa is not None and dias > 0
    with em_conta(conta_id) as s:
        nova = notas.registrar(s, provedor=PROVEDOR, chave=chave, cliente_externo=externo, emitida_em=emitida,
                               valor=valor, numero=numero,
                               pesquisa=[pesquisa.model_dump(mode="json")] if adiar else None,
                               pesquisar_em=relogio.agora() + timedelta(days=dias) if adiar else None)
    envios = []
    if pesquisa is not None and not adiar:
        try:
            envios = pesquisas.disparar(ContextoIntegracao(conta_id=conta_id, conta_nome=conta_nome), pesquisa)[2]
        except (AppError, ValueError) as e:
            _anotar_erro(conta_id, getattr(e, "mensagem", None) or str(e))
    if nova and valor is not None:
        with em_conta(conta_id) as s:
            notas.recalcular(s, notas.empresas_do_cliente(s, externo))
    if nova:
        with em_conta(conta_id) as s:
            notas.ligar_empresas(s)
            reconhecer_pelas_notas(s)
    return envios


def _anotar_erro(conta_id: int, mensagem: str) -> None:
    with em_conta(conta_id) as s:
        c = _obter(s)
        if c:
            c.erro = f"Nota emitida sem pesquisa: {mensagem}"[:300]


# ---- histórico das notas (valor mensal automático desde o primeiro dia) -----------------------------

def importar_notas(conta_id: int) -> int:
    """As notas de saída dos últimos 12 meses (NF-e e NFC-e autorizadas), uma vez por conexão; depois só os avisos.
    Liga às empresas e recalcula o valor mensal. Devolve quantas notas novas entraram."""
    with em_conta(conta_id) as s:
        c = _obter(s)
        if c is None or (c.opcoes or {}).get("notas_importadas") is not None:
            return 0
    tokens = _tokens_validos(conta_id)
    hoje = relogio.hoje()
    novas = 0
    lidas = 0
    for recurso in ("/nfe", "/nfce"):
        lote = []
        for item in bling.notas(tokens, recurso, hoje - timedelta(days=365), hoje, MAX_NOTAS - lidas):
            lidas += 1
            cid = bling.contato_do_aviso(item)
            if not cid or not item.get("id") or not bling.situacao_valida(item):
                continue
            lote.append(item | {"_cid": cid})
            if len(lote) >= 100:
                novas += _gravar_notas(conta_id, recurso, lote)
                lote = []
        novas += _gravar_notas(conta_id, recurso, lote)
        if lidas >= MAX_NOTAS:
            break
    with em_conta(conta_id) as s:
        c = _obter(s)
        if c is not None:
            c.opcoes = {**(c.opcoes or {}), "notas_importadas": novas}
    completar_valores(conta_id)  # a lista não traz o valor: o primeiro lote já sai daqui (o resto, na tarefa)
    notas.atualizar_conta(conta_id)
    return novas


def completar_valores(conta_id: int, maximo: int | None = None) -> dict:
    """O valor das notas que chegaram sem ele (o histórico: a lista da API v3 não traz `valorNota`), lido no detalhe
    de cada uma, das mais novas para as mais antigas, até `maximo` por chamada. Cada nota lida ganha `detalhe_lido_em`
    (não é pedida de novo); a que o detalhe mostra cancelada, rejeitada ou denegada sai (não conta). Falha do Bling
    (token, fora do ar) para a rodada da conta; as que faltam ficam para a próxima. Recalcula o valor mensal se algo
    mudou. Devolve {lidas, completadas, removidas}."""
    r = {"lidas": 0, "completadas": 0, "removidas": 0}
    maximo = maximo or LOTE_VALORES
    with em_conta(conta_id) as s:
        if _obter(s) is None:
            return r
        pendentes = s.execute(select(NotaFiscal.id, NotaFiscal.chave)
                              .where(NotaFiscal.provedor == PROVEDOR, NotaFiscal.valor.is_(None),
                                     NotaFiscal.detalhe_lido_em.is_(None))
                              .order_by(NotaFiscal.emitida_em.desc().nulls_last(), NotaFiscal.id.desc())
                              .limit(maximo)).all()
    if not pendentes:
        return r
    try:
        tokens = _tokens_validos(conta_id)
    except bling.ErroBling as e:
        log.info("Bling (conta %s): valores das notas ficam para depois: %s", conta_id, e)
        return r
    for nota_id, chave in pendentes:
        tipo, _, bling_id = chave.partition(":")
        recurso = RECURSO_DA_CHAVE.get(tipo)
        det: dict = {}
        if recurso and bling_id:
            try:
                det = bling.nota(tokens, recurso, bling_id)
            except bling.ErroBling as e:
                log.info("Bling (conta %s): parou de completar os valores das notas: %s", conta_id, e)
                break
        r["lidas"] += 1
        with em_conta(conta_id) as s:
            n = s.get(NotaFiscal, nota_id)
            if n is None:
                continue
            if det.get("situacao") is not None and not bling.situacao_valida(det):
                s.delete(n)
                r["removidas"] += 1
                continue
            n.detalhe_lido_em = relogio.agora()
            valor = bling.valor_nota(det)
            if valor is not None:
                n.valor = valor
                n.emitida_em = n.emitida_em or bling.data_nota(det)
                r["completadas"] += 1
    if r["completadas"] or r["removidas"]:
        notas.atualizar_conta(conta_id)
    return r


def completar_valores_todas() -> dict:
    """Tarefa `conectores`: `completar_valores` nas contas com notas do Bling sem valor, até `LOTE_VALORES_TOTAL` na
    rodada. Devolve a soma de {lidas, completadas, removidas}."""
    with modo_sistema() as s:
        contas = list(s.scalars(select(NotaFiscal.conta_id)
                                .where(NotaFiscal.provedor == PROVEDOR, NotaFiscal.valor.is_(None),
                                       NotaFiscal.detalhe_lido_em.is_(None))
                                .distinct().order_by(NotaFiscal.conta_id)))
    total = {"lidas": 0, "completadas": 0, "removidas": 0}
    for conta_id in contas:
        resta = LOTE_VALORES_TOTAL - total["lidas"]
        if resta <= 0:
            break
        try:
            parcial = completar_valores(conta_id, min(LOTE_VALORES, resta))
        except Exception:  # uma conta com erro não derruba as outras
            log.exception("Bling (conta %s): erro ao completar os valores das notas.", conta_id)
            continue
        total = {k: total[k] + parcial[k] for k in total}
    return total


def _gravar_notas(conta_id: int, recurso: str, itens: list[dict]) -> int:
    if not itens:
        return 0
    with em_conta(conta_id) as s:
        return sum(notas.registrar(s, provedor=PROVEDOR, chave=f"{recurso[1:]}:{x['id']}",
                                   cliente_externo=f"bling:{x['_cid']}", emitida_em=bling.data_nota(x),
                                   valor=bling.valor_nota(x), numero=x.get("numero")) for x in itens)
