// A história de um cliente em frases: o que ele disse, os toques e as idas e vindas.
import type { HistoriaCliente, ItemHistoria } from '@/api'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { CANAL, diaPorExtenso } from './frases'
import { notaDeZeroADez } from './tempo'

export interface Evento {
  chave: string
  dia: number
  texto: string
  quem: string
  /** De 0 a 10, quando ele respondeu com nota. */
  nota: number | null
  toque: boolean
}

function doToque(h: Extract<ItemHistoria, { tipo: 'toque' }>): string {
  const quem = h.quem ? primeiroNome(h.quem) : null
  const deu = h.canal === 'email' ? `Um e-mail foi para ${h.com ? primeiroNome(h.com) : 'o cliente'}.` : `${quem ?? 'Alguém'} deu um toque${h.com ? ` em ${primeiroNome(h.com)}` : ''}, por ${CANAL[h.canal]}.`
  const base = h.resolucao ?? deu
  if (!h.voltou) return base
  return `${base.replace(/\.?$/, '.')} Voltou a comprar${h.voltou_em ? ` em ${h.voltou_em} ${h.voltou_em === 1 ? 'dia' : 'dias'}` : ' no mesmo dia'}.`
}

export function eventos(h: HistoriaCliente): Evento[] {
  return h.historia.map((x) => {
    const quando = diaPorExtenso(h.hoje, x.dia)
    const base = { chave: `${x.tipo}${x.id}`, dia: x.dia, nota: null, toque: false }
    if (x.tipo === 'resposta') {
      const nota = x.nota === null ? null : notaDeZeroADez(x.nota, x.tipo_nota)
      return { ...base, nota, texto: x.texto ? `“${x.texto}”` : x.nota === null ? 'Respondeu a pesquisa.' : `Deu nota ${x.nota} e não escreveu nada.`, quem: `${x.quem ?? 'Sem nome'}, ${quando}${x.nota === null ? '' : `, nota\u00a0${x.nota}`}` }
    }
    if (x.tipo === 'toque') return { ...base, toque: true, texto: doToque(x), quem: x.dia > 1 ? `Toque de ${quando}` : `Toque ${quando}` }
    if (x.tipo === 'resolvido') return { ...base, toque: true, texto: x.texto, quem: x.dia > 1 ? `Resolvido em ${quando}` : `Resolvido ${quando}` }
    return { ...base, texto: x.tipo === 'perdida' ? `Deixou de ser cliente${x.texto ? `: ${x.texto.toLowerCase()}` : ''}.` : 'Voltou a ser cliente.', quem: quando[0]!.toUpperCase() + quando.slice(1) }
  })
}
