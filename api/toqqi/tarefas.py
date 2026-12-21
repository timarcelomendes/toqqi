"""Tarefas periódicas: `python -m toqqi.tarefas
[assinaturas|riscos|robo|lembretes|pendentes|webhooks|conectores|ia|decisoes|picos|resumo|mensal|erros|limpeza|tudo]`
(padrão: tudo).

Também disponíveis em POST /api/v1/interno/tarefas (cabeçalho X-Tarefas-Token). Em produção, o Cron Job
`toqqi-tarefas` do Render roda este comando a cada 15 minutos; cada tarefa decide por conta se é hora de agir.
`tudo` roda na ordem: assinaturas, riscos, pendentes, robô, lembretes, webhooks, conectores, ia, decisoes, picos,
resumo, mensal, erros, limpeza (assinaturas e riscos primeiro, para a liberação dos envios e a pausa das contas Grátis
suspeitas já valerem; a IA antes dos picos, para eles já usarem as análises novas; a limpeza por último, depois de tudo
o que manda e-mails).

Plano Grátis (docs/api-plano-gratis.md): a tarefa `riscos` grava a nota de risco de cada conta (`plataforma.risco.
gravar`: {contas, mudaram, pausadas}); no Grátis, 60 pontos ou mais pausam os envios até a equipe liberar.

A tarefa `ia` analisa as respostas pendentes e, depois, no mesmo tempo da rodada, sugere os passos das ações
pendentes (etapa 5d): {analisadas, falharam, limite, passos: {prontas, falharam, limite}}.

A tarefa `limpeza` (etapa 5e) apaga o que passou do prazo de guarda: os e-mails enviados com mais de 90 dias, em
lotes ({emails_apagados}). Etapa 5f: também os registros de acesso com mais de 184 dias ({acessos_apagados},
`core.acessos`) e, a partir das 9h, uma vez por dia, a exclusão automática das contas Grátis paradas ({encerradas}: o
resumo da rodada, ou null quando ela pulou; `assinatura.exclusao`, com o parâmetro `teste.exclusao_automatica`
(etapa 5g, Plataforma › Parâmetros; padrão: `EXCLUSAO_AUTOMATICA`) = ligada para agir; simular só conta). Etapa 5h:
também os erros com a última ocorrência há mais de 30 dias ({erros_apagados}, `core.erros`). Feedback: as imagens dos
feedbacks concluídos ou encerrados sem atividade há mais de 180 dias ({feedback_imagens_apagadas}).

Etapa 5h (aviso de erros):
- Cada tarefa roda no seu try/except: a exceção de uma vai para o log e para Plataforma › Erros (origem `tarefa`,
  local = o nome da tarefa, `core.erros`) e as outras seguem; no resumo, a que falhou fica {erro: "TipoDoErro"}. Pela
  linha de comando, a saída é 1 quando alguma falhou (o resumo sai mesmo assim).
- A tarefa `erros` manda aos superadmins o e-mail diário dos erros abertos nas últimas 24 h, a partir das 8h, uma vez por
  dia (`plataforma.erros.aviso_diario`): {erros, emails}, ou null quando pulou.

0036 (docs/api-decisoes.md): a tarefa `decisoes`, depois da `ia` (as decisões já usam os temas novos), expira as
decisões vencidas, gera as novas, escreve as mensagens pela IA, aceita as de aceite permanente, executa as aceitas fora
da janela de envios cuja hora chegou, mede os resultados e manda o e-mail "Para você decidir":
{expiradas, criadas, textos: {prontas, falharam, limite}, permanentes, agendadas, resultados, emails}.

Pela linha de comando, o log da aplicação sai como na API (`core.logs.configurar`: INFO, "INFO:     toqqi - ...").
"""
import json
import logging
import sys
import time as relogio_real
from collections.abc import Callable

from toqqi.core import acessos, erros, logs
from toqqi.modulos.acoes import passos
from toqqi.modulos.assinatura import conferencia as assinaturas
from toqqi.modulos.assinatura import exclusao
from toqqi.modulos.auditoria import emails as emails_enviados
from toqqi.modulos.envios import automacao
from toqqi.modulos.feedback import servico as feedback
from toqqi.modulos.ia import servico as ia
from toqqi.modulos.conectores import servico as conectores
from toqqi.modulos.decisoes import servico as decisoes
from toqqi.modulos.integracoes import webhooks
from toqqi.modulos.plataforma import erros as aviso_erros
from toqqi.modulos.plataforma import risco
from toqqi.modulos.relatorios import emails, mensal

TAREFAS = ("assinaturas", "riscos", "robo", "lembretes", "pendentes", "webhooks", "conectores", "ia", "decisoes",
           "picos", "resumo", "mensal", "erros", "limpeza", "tudo")

log = logging.getLogger("toqqi.tarefas")


def _ia() -> dict:
    inicio = relogio_real.monotonic()
    return {**ia.executar(), "passos": passos.executar(inicio)}


def _conectores() -> dict:
    """Tarefa `conectores`: a nota de volta ao CRM (RD, Pipedrive, HubSpot), a sincronização diária do Bling, que roda
    em segundo plano ({bling: {iniciadas}}), a dos outros conectores ({diaria: {feitas, falharam, adiadas}}), o
    histórico das notas do Omie que ficou no meio ({omie_notas: {contas, novas}}), as pesquisas adiadas das notas
    fiscais e o valor mensal pelas notas ({notas: {enviadas, descartadas, empresas_atualizadas}}) e o valor das notas
    do Bling que chegaram sem ele, lido no detalhe de cada uma ({notas_valores: {lidas, completadas, removidas}}, 0035)."""
    from toqqi.modulos.conectores import diaria, notas, servico_bling, servico_omie

    return {**conectores.devolver_notas(), "bling": servico_bling.sincronizar_diaria(),
            "diaria": diaria.sincronizar_diaria(),  # Omie, RD, Pipedrive e HubSpot, uma vez por dia (20/12/2026)
            "omie_notas": servico_omie.continuar_notas_todas(),  # o histórico de 12 meses que ficou no meio (21/12)
            "notas": {**notas.enviar_adiadas(), **notas.recalcular_diario()},
            "notas_valores": servico_bling.completar_valores_todas()}


def limpeza() -> dict:
    """Tarefa `limpeza`: apaga o que passou do prazo de guarda (e-mails enviados com mais de 90 dias, registros de
    acesso com mais de 184, erros sem ocorrência há mais de 30, imagens dos feedbacks concluídos ou encerrados há mais
    de 180, instalações pela loja do Bling não usadas em 24 h) e roda a exclusão automática das contas Grátis paradas
    (uma vez por dia, a partir das 9h)."""
    from toqqi.modulos.conectores import servico_bling

    return {"emails_apagados": emails_enviados.limpar(), "acessos_apagados": acessos.limpar(),
            "encerradas": exclusao.executar(), "erros_apagados": erros.limpar_antigos(),
            "feedback_imagens_apagadas": feedback.limpar_imagens_antigas(),
            "bling_instalacoes_apagadas": servico_bling.limpar_instalacoes()}


def _passos() -> list[tuple[str, Callable[[], object]]]:
    """As tarefas na ordem do `tudo` (os nomes de `TAREFAS`, menos `tudo`)."""
    return [
        ("assinaturas", lambda: assinaturas.executar()),
        ("riscos", lambda: risco.gravar()),  # Plano Grátis: a nota alta pausa os envios
        ("pendentes", lambda: automacao.pendentes()),
        ("robo", lambda: automacao.robo()),
        ("lembretes", lambda: automacao.lembretes()),
        ("webhooks", lambda: webhooks.entregar_devidas()),
        ("conectores", _conectores),  # a nota de volta ao CRM e os clientes novos do Bling
        ("ia", _ia),
        ("decisoes", lambda: decisoes.executar_tarefa()),  # 0036: o Toqqi decide, o gestor dá o aceite
        ("picos", lambda: emails.picos()),
        ("resumo", lambda: emails.resumo()),
        ("mensal", lambda: mensal.executar()),  # o relatório do mês em PDF, no dia 1
        ("erros", lambda: aviso_erros.aviso_diario()),
        ("limpeza", lambda: limpeza()),
    ]


def falhou(resultado: object) -> bool:
    """O resumo de uma tarefa que falhou ({erro: "TipoDoErro"})."""
    return isinstance(resultado, dict) and set(resultado) == {"erro"}


def executar(qual: str = "tudo") -> dict:
    """Roda as tarefas pedidas (na ordem acima) e devolve o resumo de cada uma. A exceção de uma tarefa vai para o
    log e para Plataforma › Erros, e as outras seguem (regras no cabeçalho)."""
    assert qual in TAREFAS
    resultado: dict = {}
    for nome, passo in _passos():
        if qual not in (nome, "tudo"):
            continue
        try:
            resultado[nome] = passo()
        except Exception as e:  # noqa: BLE001 - uma tarefa com erro não para as outras
            log.exception("Tarefa %s interrompida por um erro.", nome)
            erros.registrar_excecao(e, "tarefa", nome)
            resultado[nome] = {"erro": type(e).__name__}
    return resultado


def main(argv: list[str]) -> int:
    logs.configurar()  # sem ele, os INFO das tarefas (ex.: a exclusão automática) não apareceriam no terminal
    qual = argv[0] if argv else "tudo"
    if qual not in TAREFAS or len(argv) > 1:
        print(f"Uso: python -m toqqi.tarefas [{'|'.join(TAREFAS)}]", file=sys.stderr)
        return 2
    try:
        resultado = executar(qual)
    except Exception:  # noqa: BLE001 - sai pelo log (erros do banco sem dados de clientes), não pelo traceback cru
        log.exception("Tarefa %s interrompida por um erro.", qual)
        return 1
    print(json.dumps(resultado, ensure_ascii=False))
    return 1 if any(falhou(r) for r in resultado.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
