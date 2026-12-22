// 0036: o Toqqi decide, o gestor dá o aceite. Textos e regras das telas de decisões, sem componente (testáveis).
import type { CanalDecisao, Decisao, MotivoRecusa, ResultadoDecisao } from '@/api'
import { formatarData, formatarDiaMes, FUSO } from '@/utils/datas'

/** Os mesmos da API (a lista vem pronta só na configuração, que quem recebeu a decisão delegada não abre). */
export const MOTIVOS_RECUSA: { valor: MotivoRecusa; rotulo: string }[] = [
  { valor: 'ja_resolvido', rotulo: 'Já foi resolvido' },
  { valor: 'eu_mesmo', rotulo: 'Eu mesmo vou cuidar' },
  { valor: 'nao_prioridade', rotulo: 'Não é prioridade agora' },
  { valor: 'texto', rotulo: 'A mensagem não está boa' },
  { valor: 'cliente_sensivel', rotulo: 'Cliente sensível, pede cuidado especial' },
  { valor: 'outro', rotulo: 'Outro motivo' },
]

export const ROTULOS_CANAL: Record<CanalDecisao, string> = {
  whatsapp: 'WhatsApp',
  email: 'E-mail',
  ligacao: 'Ligação',
}

export const MAX_TEXTO = 1500
export const MIN_TEXTO = 10

const fmtHora = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, hour: '2-digit', minute: '2-digit' })
const fmtIso = new Intl.DateTimeFormat('en-CA', { timeZone: FUSO, year: 'numeric', month: '2-digit', day: '2-digit' })

function dia(d: Date): string {
  return fmtIso.format(d)
}

/** "hoje às 18:30", "amanhã às 10:00" ou "23/12 às 10:00" (horário de Brasília). */
export function quando(valor: string, agora: Date = new Date()): string {
  const d = new Date(valor)
  const hora = fmtHora.format(d)
  if (dia(d) === dia(agora)) return `hoje às ${hora}`
  if (dia(d) === dia(new Date(agora.getTime() + 86_400_000))) return `amanhã às ${hora}`
  return `${formatarDiaMes(d)} às ${hora}`
}

export function primeiroNome(nome: string | null | undefined): string {
  return (nome ?? '').trim().split(/\s+/)[0] ?? ''
}

/** O que acontece ao aceitar, numa frase (o cartão mostra antes dos botões). */
export function aoAceitar(d: Pick<Decisao, 'canal' | 'responsavel' | 'contato'> & { tipo?: Decisao['tipo'] }): string {
  const resp = d.responsavel
  const nome = resp ? primeiroNome(resp.nome) : ''
  const avisado = !!resp && (resp.tem_email || resp.tem_teams)
  const contato = d.contato ? primeiroNome(d.contato.nome) : 'o cliente'
  const acao = d.tipo === 'retorno_concluido' ? 'e o plano de ação fica com o cliente avisado.' : 'e o plano de ação começa.'
  if (d.canal === 'email') return `O Toqqi manda o e-mail para ${contato} no horário de envios da conta, ${acao}`
  if (d.canal === 'whatsapp') {
    if (avisado) return `${nome} recebe a mensagem pronta e manda do próprio WhatsApp, ${acao}`
    return `A mensagem fica pronta aqui para você mandar pelo WhatsApp${resp ? ` (${nome} não tem e-mail no cadastro)` : ''}, ${acao}`
  }
  if (avisado) return `${nome} recebe o roteiro e o telefone para ligar, ${acao}`
  return `O roteiro fica aqui para quem for ligar, ${acao}`
}

/** A linha de situação de uma decisão tomada. */
export function situacaoTexto(d: Decisao, agora: Date = new Date()): string {
  const por = d.decidida_por ? ` por ${d.decidida_por}` : ''
  const em = d.decidida_em ? ` em ${formatarDiaMes(d.decidida_em)}` : ''
  switch (d.situacao) {
    case 'pendente':
      return `Vale até ${quando(d.expira_em, agora)}`
    case 'aceita':
      return d.executar_em
        ? d.canal !== 'email'
          ? `Aceita${por}. ${d.canal === 'whatsapp' ? 'A mensagem' : 'O roteiro'} sai ${quando(d.executar_em, agora)}.`
          : `Aceita${por}. O e-mail sai ${quando(d.executar_em, agora)}, quando abre o horário de envios.`
        : `Aceita${por}. Enviando…`
    case 'executada':
      return `Aceita${por}${em}${d.ajustada ? ', com ajustes' : ''}.`
    case 'recusada':
      return `Recusada${por}${em}: ${d.motivo_rotulo ?? 'sem motivo'}${d.motivo_detalhe ? ` (${d.motivo_detalhe})` : ''}.`
    case 'expirada':
      return 'Expirou sem decisão.'
    case 'falhou':
      return `Não saiu: ${d.erro ?? 'erro desconhecido'}`
  }
  return ''
}

/** O resultado em uma frase (ou null enquanto não há o que dizer). */
export function resultadoTexto(d: Pick<Decisao, 'situacao' | 'resultado' | 'executada_em'>): string | null {
  if (d.situacao !== 'executada') return null
  const r: ResultadoDecisao | null = d.resultado
  if (!r) return 'Medindo o resultado: o Toqqi confere as compras por até 60 dias.'
  const partes: string[] = []
  if (r.voltou) partes.push(`Voltou a comprar em ${formatarData(r.voltou_em)}`)
  else if (r.sem_compras) partes.push('Sem notas fiscais para medir a compra (conecte o seu ERP)')
  else partes.push('Não voltou a comprar em 60 dias')
  if (r.nota_depois !== null && r.nota_depois !== undefined) partes.push(`nota seguinte ${r.nota_depois}`)
  if (r.perdida) partes.push('a empresa foi marcada como perdida')
  return `${partes.join(', ')}.`
}

export function recuperada(d: Pick<Decisao, 'resultado'>): boolean {
  return !!d.resultado?.voltou && !d.resultado.perdida
}

/** Conferência do ajuste antes de aceitar. Devolve {campo: mensagem}. */
export function validarAjuste(canal: CanalDecisao, texto: string): Record<string, string> {
  const erros: Record<string, string> = {}
  const t = texto.trim()
  if (canal !== 'ligacao' && t.length < MIN_TEXTO) erros.texto = 'Escreva a mensagem (pelo menos uma frase).'
  if (t.length > MAX_TEXTO) erros.texto = `Use no máximo ${MAX_TEXTO} caracteres.`
  return erros
}

/** "Faltam 4 para o Toqqi poder oferecer o aceite permanente." */
export function faltamParaPermanente(aceitas: number, minimo: number): number {
  return Math.max(0, minimo - aceitas)
}
