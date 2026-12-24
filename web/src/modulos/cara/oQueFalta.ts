// Hoje, sem toque para dar: está tudo em dia ou falta alguma coisa para o Toqqi trabalhar. E o que não está andando, em voz
// baixa, embaixo da turma.
import type { CarteiraRitmo, Permissao } from '@/api'
import { faltaContar } from './contar'
import { diasAtras, noDia } from './frases'

export interface Passo {
  rotulo: string
  para: string
}
export interface Falta {
  titulo: string
  fala: string
  passo?: Passo
  /** Um segundo caminho, menor. */
  outro?: Passo
}
export interface Quem {
  pode: (p: Permissao) => boolean
  admin: boolean
}
const LIGAR: Passo = { rotulo: 'Ligar a pesquisa', para: '/comecar?passo=2' }

/** O que falta para o Toqqi ter o que dizer (null: nada). */
export function oQueFalta(c: CarteiraRitmo | null, pausado: boolean, { pode, admin }: Quem): Falta | null {
  if (c && !c.total) {
    const outro = pode('painel.ver') ? { rotulo: 'Ver com dados de exemplo', para: '/painel?exemplo=1' } : undefined
    const passo = admin ? { rotulo: 'Começar', para: '/comecar' } : pode('importacao.usar') ? { rotulo: 'Trazer uma planilha', para: '/contatos/importar' } : undefined
    return { titulo: 'Ainda não conheço os seus clientes.', fala: passo ? 'Preciso das suas vendas ou da sua lista. Leva poucos minutos.' : 'Quem administra a conta traz as vendas ou a lista.', passo, outro }
  }
  if (pausado) {
    return { titulo: 'Os toques estão em pausa.', fala: 'Enquanto isso, eu não digo quem precisa de um.', passo: pode('decisoes.aceitar') ? { rotulo: 'Voltar a receber', para: '/configuracoes/decisoes' } : undefined }
  }
  // sem notas fiscais, só as respostas dizem quem precisa de um toque
  if (c?.motivo !== 'sem_notas' || !c.pesquisa || c.pesquisa.respondida) return null
  const { estado, mandada } = c.pesquisa
  if (mandada || estado === 'ligado') {
    return { titulo: mandada ? 'Já perguntei. Agora é com eles.' : 'A pesquisa está no ar.', fala: 'Quando alguém responder, eu digo aqui quem precisa de um toque.' }
  }
  const passo = estado === 'desligado' ? (admin ? LIGAR : undefined) : estado === 'manual' ? (pode('envios.disparar') ? { rotulo: 'Mandar a pesquisa', para: '/envios' } : undefined) : { rotulo: 'Ver o que falta', para: '/pesquisa' }
  return { titulo: 'Falta perguntar aos seus clientes.', fala: `É assim que eu descubro quem está insatisfeito, antes que vá embora.${passo ? '' : ' Quem administra a conta liga a pesquisa.'}`, passo }
}

export interface Aviso {
  texto: string
  passo?: Passo
}
/** A notícia que ainda falta contar a alguém. */
export function aContar(c: CarteiraRitmo | null): Aviso | null {
  return c?.conversa ? { texto: faltaContar(c.conversa), passo: { rotulo: 'Continuar', para: `/contar/${c.conversa.id}` } } : null
}
/** O que não está andando, enquanto o resto anda. */
export function avisos(c: CarteiraRitmo | null, { admin }: Quem): Aviso[] {
  if (!c?.total) return []
  const lista: Aviso[] = []
  if (c.motivo === 'notas_paradas' && c.notas_ate) {
    const quando = noDia(c.hoje, diasAtras(c.hoje, c.notas_ate)).replace(/^(em|n[ao]) /, '')
    lista.push({ texto: `A última nota fiscal que li é de ${quando}.`, passo: admin ? { rotulo: 'Conferir a integração', para: '/integracoes' } : undefined })
  }
  if (c.motivo === 'queda_geral') lista.push({ texto: 'Quase todos aparecem comprando menos ao mesmo tempo. Costuma ser a época do ano, então não aponto ninguém.' })
  if (c.pesquisa?.estado === 'desligado') lista.push({ texto: 'A pesquisa está desligada.', passo: admin ? { ...LIGAR, rotulo: 'Ligar' } : undefined })
  if (c.pesquisa?.estado === 'parado') lista.push({ texto: 'As pesquisas estão paradas.', passo: { rotulo: 'Ver o que falta', para: '/pesquisa' } })
  return lista
}
