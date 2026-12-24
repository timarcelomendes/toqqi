// A conversa com um cliente, do mais novo ao mais antigo: o que ele disse (à esquerda, com a carinha da nota), o que
// fizemos (à direita) e as idas e vindas.
import type { HistoriaCliente, ItemHistoria } from '@/api'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { maiuscula, noDia, pelo } from './frases'
import { daNota } from './humor'

export interface Fala {
  chave: string
  lado: 'dele' | 'nosso' | 'meio'
  texto: string
  leg: string
  /** Quando ele respondeu com nota. */
  humor: number | null
}

const ponto = (s: string) => (/[.!?…”]$/.test(s) ? s : `${s}.`)

function doToque(x: Extract<ItemHistoria, { tipo: 'toque' }>, hoje: string): Pick<Fala, 'texto' | 'leg'> {
  const quem = x.quem ? primeiroNome(x.quem) : null
  const com = x.com ? primeiroNome(x.com) : 'o cliente'
  const quando = noDia(hoje, x.dia)
  const volta = x.voltou ? ` Voltou a comprar${x.voltou_em ? ` ${x.voltou_em} ${x.voltou_em === 1 ? 'dia' : 'dias'} depois` : ' no mesmo dia'}.` : ''
  if (x.resolucao) return { texto: x.resolucao, leg: `${quem ? `${quem}, ${quando}` : maiuscula(quando)}.${volta}` }
  const deu = x.canal === 'email' ? `Mandamos um e-mail para ${com}.` : `${quem ?? 'Alguém'} falou com ${com}, ${pelo(x.canal)}.`
  return { texto: deu, leg: `${maiuscula(quando)}.${volta}` }
}

/** `pulaResposta`: a que já aparece em cima, como o motivo do toque. */
export function conversa(h: HistoriaCliente, pulaResposta: number | null = null): Fala[] {
  return h.historia.flatMap((x): Fala[] => {
    const chave = `${x.tipo}${x.id}`
    if (x.tipo === 'resposta') {
      if (x.id === pulaResposta) return []
      const ima = x.canal === 'ima'
      const semNada = ima ? 'Encostou no ímã e só escolheu a carinha.' : x.nota === null ? 'Respondeu a pesquisa.' : `Deu nota ${x.nota} e não escreveu nada.`
      const quem = [x.quem ? primeiroNome(x.quem) : '', ima ? 'pelo ímã' : ''].filter(Boolean).join(', ') || 'sem nome'
      return [{ chave, lado: 'dele', texto: x.texto ?? semNada, leg: `${maiuscula(quem)}, ${noDia(h.hoje, x.dia)}`, humor: x.nota === null ? null : daNota(x.nota, x.tipo_nota) }]
    }
    if (x.tipo === 'noticia') return [{ chave, lado: 'nosso', texto: x.frase, leg: `${x.quem && x.canal !== 'email' ? `${primeiroNome(x.quem)} contou` : 'Contamos'} ${noDia(h.hoje, x.dia)}, ${pelo(x.canal)}.`, humor: null }]
    if (x.tipo === 'toque') return [{ chave, lado: 'nosso', ...doToque(x, h.hoje), humor: null }]
    if (x.tipo === 'resolvido') return [{ chave, lado: 'nosso', texto: ponto(x.texto), leg: `${x.quem ? `${primeiroNome(x.quem)} resolveu` : 'Resolvido'} ${noDia(h.hoje, x.dia)}`, humor: null }]
    const texto = `${x.tipo === 'perdida' ? 'Deixou de ser cliente' : 'Voltou a ser cliente'} ${noDia(h.hoje, x.dia)}.`
    return [{ chave, lado: 'meio', texto, leg: x.texto && x.texto !== 'Outro' ? ponto(x.texto) : '', humor: null }]
  })
}
