// O que as telas dizem, em frases curtas e com as palavras de quem usa. Datas em dias atrás (o futuro é negativo).
import type { CanalDecisao, CarteiraRitmo, ClienteNaLista, ClienteRitmo, Decisao, HistoriaCliente, MotivoRecusa } from '@/api'
import { FUSO } from '@/utils/datas'
import { moedaInteira } from '@/utils/formatos'
import { formatarTelefone } from '@/utils/validacao'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { aindaTriste } from './humor'

const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
const NA_SEMANA = ['no domingo', 'na segunda', 'na terça', 'na quarta', 'na quinta', 'na sexta', 'no sábado']
const POR_EXTENSO = ['nenhum', 'um', 'dois', 'três', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove', 'dez']
const NO_FEMININO: Record<number, string> = { 1: 'uma', 2: 'duas' }

export const plural = (n: number, um: string, varios: string) => (n === 1 ? um : varios)
export const porExtenso = (n: number, feminino = false) => (feminino ? NO_FEMININO[n] : undefined) ?? POR_EXTENSO[n] ?? n.toLocaleString('pt-BR')
export const maiuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)
/** "R$ 31.200", com o R$ sempre grudado no número. */
export const reais = (v: number) => moedaInteira(v).replace(/\s/g, '\u00a0')
export const mil = (v: number) => (v >= 10_000 ? `R$\u00a0${Math.round(v / 1000).toLocaleString('pt-BR')}\u00a0mil` : reais(v))

/** Cada pessoa pelo primeiro nome; pelo nome inteiro, quando há outra com o mesmo. */
export function nomesCurtos(pessoas: { id: number; nome: string }[]): Map<number, string> {
  const curtos = pessoas.map((p) => primeiroNome(p.nome))
  return new Map(pessoas.map((p, i) => [p.id, curtos.filter((c) => c === curtos[i]).length > 1 ? p.nome : curtos[i]!]))
}

// ---- os dias ----------------------------------------------------------------------------------------------------------

/** O dia, contado a partir de hoje ("AAAA-MM-DD"), em UTC para não depender do fuso de quem lê. */
export function dataDe(hoje: string, dia: number): Date {
  return new Date(Date.parse(`${hoje.slice(0, 10)}T00:00:00Z`) - dia * 86_400_000)
}
export const mesDe = (hoje: string, dia: number) => MESES[dataDe(hoje, dia).getUTCMonth()]!
/** O dia ("AAAA-MM-DD") de um momento, em Brasília. */
const doDia = new Intl.DateTimeFormat('en-CA', { timeZone: FUSO, year: 'numeric', month: '2-digit', day: '2-digit' })
const noFuso = (data: string) => (data.length > 10 ? doDia.format(new Date(data)) : data)
/** Quantos dias antes de hoje (negativo: depois). Aceita um dia ou um momento. */
export const diasAtras = (hoje: string, data: string) => Math.round((Date.parse(`${hoje.slice(0, 10)}T00:00:00Z`) - Date.parse(`${noFuso(data)}T00:00:00Z`)) / 86_400_000)

/** "18 de dezembro" (com o ano, quando não é o de hoje e passou de meio ano). */
export function noCalendario(hoje: string, dia: number): string {
  const d = dataDe(hoje, dia)
  const outroAno = Math.abs(dia) > 180 && d.getUTCFullYear() !== Number(hoje.slice(0, 4)) ? ` de ${d.getUTCFullYear()}` : ''
  return `${d.getUTCDate() === 1 ? '1º' : d.getUTCDate()} de ${MESES[d.getUTCMonth()]}${outroAno}`
}
/** "hoje", "ontem", "no sábado" ou "em 12 de dezembro" (o futuro também: "amanhã", "na quinta"). */
export function noDia(hoje: string, dia: number): string {
  if (dia === 0) return 'hoje'
  if (Math.abs(dia) === 1) return dia > 0 ? 'ontem' : 'amanhã'
  return Math.abs(dia) < 7 ? NA_SEMANA[dataDe(hoje, dia).getUTCDay()]! : `em ${noCalendario(hoje, dia)}`
}
/** Daqui a `n` dias: "hoje", "amanhã", "na quinta" ou "em 9 dias". */
export const daquiA = (hoje: string, n: number) => (n <= 0 ? 'hoje' : n < 7 ? noDia(hoje, -n) : `em ${n} dias`)

const HORA = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, hour: 'numeric', minute: '2-digit' })
/** "8h" ou "8h30", em Brasília. */
export function horaDe(momento: string): string {
  const [h, m] = HORA.format(new Date(momento)).split(':')
  return `${Number(h)}h${m === '00' ? '' : m}`
}

export function saudacao(nome: string | null | undefined, agora: Date = new Date()): string {
  const hora = Number(new Intl.DateTimeFormat('en-GB', { timeZone: FUSO, hour: '2-digit', hourCycle: 'h23' }).format(agora))
  const quem = primeiroNome(nome)
  return `${hora < 5 || hora >= 18 ? 'Boa noite' : hora < 12 ? 'Bom dia' : 'Boa tarde'}${quem ? `, ${quem}` : ''}.`
}

/** "toda semana", "a cada 10 dias"; vazio sem costume conhecido. */
export function costume(passo: number | null): string {
  if (!passo) return ''
  if (passo === 1) return 'todo dia'
  if (passo === 7) return 'toda semana'
  if (passo >= 13 && passo <= 15) return 'a cada duas semanas'
  if (passo >= 28 && passo <= 31) return 'todo mês'
  return `a cada ${passo} dias`
}

// ---- a cena: por que este cliente pede um toque -------------------------------------------------------------------------

export const contatoDe = (d: Pick<Decisao, 'contato'>) => (d.contato ? primeiroNome(d.contato.nome) : 'o cliente')
export const nomeDe = (d: Pick<Decisao, 'empresa' | 'contato'>) => d.empresa?.nome ?? d.contato?.nome ?? 'Cliente'

interface Dados {
  nota?: number
  comentario?: string | null
  data_resposta?: string
  sinal?: 'parou' | 'caiu'
  dias?: number
  intervalo?: number
  normal?: number
  atual?: number
  compras?: { atual: number; anterior: number } | null
  /** Foi o cliente quem chamou, pelo ímã (docs/api-imas.md), e o nome que ele escreveu. */
  ima?: boolean
  quem?: string | null
}
const dadosDe = (d: Pick<Decisao, 'dados'>) => d.dados as Dados
/** Compra pelo menos 20% menos do que antes. */
const pedeMenos = (x: Dados) => !!x.compras?.anterior && x.compras.atual < x.compras.anterior * 0.8

export interface Cena {
  /** Quanto ele compra. */
  sub: string
  fala: string
  /** Quem disse, e quando. */
  leg: string
}

export const quantoCompra = (porMes: number | null, antes = false) => (porMes ? `${antes ? 'comprava' : 'compra'} ${reais(porMes)} por mês` : '')

export function cenaDoToque(d: Decisao, porMes: number | null, hoje: string): Cena {
  const x = dadosDe(d)
  if (d.tipo === 'queda_compras') {
    const sub = quantoCompra(porMes ?? x.normal ?? null, true)
    if (x.sinal === 'caiu') {
      const parte = x.normal ? (x.atual ?? 0) / x.normal : 1
      const quanto = x.atual ? `comprou ${reais(x.atual)}` : 'não comprou nada'
      return { sub, fala: `Nos últimos 30 dias, ${quanto}.${x.atual ? (parte < 0.5 ? ' Menos da metade.' : ` ${Math.round(100 * (1 - parte))}% a menos.`) : ''}`, leg: '' }
    }
    return { sub, fala: `Está há ${x.dias} dias sem comprar.${x.intervalo ? ` Antes, comprava ${costume(x.intervalo).replace(/ dias$/, '')}.` : ''}`, leg: '' }
  }
  if (x.ima && d.tipo !== 'retorno_concluido') {
    const quando = x.data_resposta ? `, ${noDia(hoje, diasAtras(hoje, x.data_resposta))} às ${horaDe(x.data_resposta)}` : ''
    return {
      sub: quantoCompra(porMes),
      fala: x.comentario ? `“${x.comentario}”` : x.nota === 3 ? 'Encostou no ímã e escolheu a carinha de mais ou menos.' : 'Encostou no ímã e disse que algo deu errado.',
      leg: `${x.quem ? `${primeiroNome(x.quem)}, pelo ímã` : 'Pelo ímã'}${quando}`,
    }
  }
  const quando = x.data_resposta ? `, ${noDia(hoje, diasAtras(hoje, x.data_resposta))}` : ''
  const mais = d.tipo === 'retorno_concluido' ? '. Já resolvemos, falta contar.' : pedeMenos(x) ? '. E está pedindo menos.' : ''
  return {
    sub: quantoCompra(porMes),
    fala: x.comentario ? `“${x.comentario}”` : x.nota === undefined ? d.porque : `Deu nota ${x.nota} e não escreveu nada.`,
    leg: `${contatoDe(d)}${quando}${mais}`,
  }
}

/** Fala comprida: até onde cortar, na palavra (null: cabe inteira). */
export function cortar(texto: string, limite = 320): string | null {
  if (texto.length <= limite * 1.15) return null
  const curto = texto.slice(0, limite)
  return `${curto.slice(0, Math.max(curto.lastIndexOf(' '), limite - 40)).replace(/[\s,.;:]+$/, '')}…${texto.startsWith('“') ? '”' : ''}`
}

/** Um cliente que não pede toque: o que se sabe dele agora. */
export function cenaDoCliente(h: HistoriaCliente): Cena {
  const c = h.cliente
  const sub = quantoCompra(c.por_mes, c.situacao === 'parou' || c.situacao === 'sumiu') || (c.segmento ?? '')
  const diz = (fala: string, leg = ''): Cena => ({ sub, fala, leg })
  if (!h.empresa.ativa || h.empresa.perdida_em) {
    const desde = h.empresa.perdida_em ? `Desde ${noDia(h.hoje, diasAtras(h.hoje, h.empresa.perdida_em)).replace(/^(em|n[ao]) /, '')}.` : ''
    return diz('Não é mais cliente.', [desde, h.empresa.motivo_perda && h.empresa.motivo_perda !== 'Outro' ? `Motivo: ${h.empresa.motivo_perda.toLowerCase()}.` : ''].filter(Boolean).join(' '))
  }
  const quem = h.marcado ? contatoDe(h.marcado) : ''
  if (h.marcado?.executar_em) {
    const sai = -diasAtras(h.hoje, h.marcado.executar_em)
    if (sai > 0) return diz(`O toque está marcado para ${daquiA(h.hoje, sai).replace(/^n[ao] /, '')}.`)
    return diz(`O toque está dado. Agora é com ${quem}.`)
  }
  if (c.toques[0] === 0) return diz('O toque de hoje já foi dado.')
  if (c.situacao === 'parou' || c.situacao === 'sumiu') return diz(`Está há ${c.compras[0]?.[0] ?? 120} dias sem comprar.${c.passo ? ` Antes, comprava ${costume(c.passo).replace(/ dias$/, '')}.` : ''}`)
  if (c.situacao === 'caiu') return diz('Está comprando menos do que o normal.')
  const nota = c.respostas[0]
  if (aindaTriste(nota)) return diz(c.proxima ? `Ainda está triste, mas deve comprar de novo ${daquiA(h.hoje, c.proxima)}.` : 'Ainda está triste.')
  if (c.proxima) return diz(`Deve comprar de novo ${daquiA(h.hoje, c.proxima)}.`)
  if (c.situacao === 'novo') return diz('Está começando a comprar.')
  if (nota) return diz(`Falou com a gente ${noDia(h.hoje, nota[0])}.`)
  return diz('Ainda não disse nada.')
}

// ---- os seis meses -------------------------------------------------------------------------------------------------------

export interface SeisMeses {
  resumo: string
  de: string
  ate: string
  barras: { chave: string; altura: number; tipo: 'compra' | 'fraca' | 'vem'; dica: string }[]
}
const MAX_BARRAS = 34
const ALTURA = 72

/** Cada barra é uma compra (ou uma semana, para quem compra quase todo dia); a vazia é a que vem, ou as que faltaram. */
export function seisMeses(c: ClienteRitmo, hoje: string): SeisMeses | null {
  if (!c.compras.length) return null
  const porSemana = c.compras.length > MAX_BARRAS
  let itens = c.compras.map(([dia, valor]) => ({ dia, valor }))
  if (porSemana) {
    const semanas = new Map<number, number>()
    for (const { dia, valor } of itens) semanas.set(Math.floor(dia / 7), (semanas.get(Math.floor(dia / 7)) ?? 0) + valor)
    const ultima = Math.max(...semanas.keys())
    itens = Array.from({ length: ultima + 1 }, (_, i) => ({ dia: i * 7, valor: semanas.get(i) ?? 0 }))
  }
  const maior = Math.max(...itens.map((i) => i.valor), 1)
  const antigas = itens.filter((i) => i.dia > 30).map((i) => i.valor).sort((a, b) => a - b)
  const normal = antigas[Math.floor(antigas.length / 2)] ?? maior
  const altura = (v: number) => Math.max(v ? 10 : 4, (ALTURA * v) / maior)
  const dia = (n: number) => noDia(hoje, n).replace(/^(em|n[ao]) /, '')
  const barras: SeisMeses['barras'] = itens.reverse().map((i) => ({
    chave: `c${i.dia}`, altura: altura(i.valor), tipo: c.situacao === 'caiu' && i.dia <= 45 && i.valor < normal * 0.7 ? 'fraca' : 'compra',
    dica: porSemana ? `${reais(i.valor)}, na semana de ${dia(i.dia)}` : `${reais(i.valor)}, ${dia(i.dia)}`,
  }))
  const parado = c.compras[0]![0]
  const passo = porSemana ? 7 : c.passo
  const saiu = c.situacao === 'parou' || c.situacao === 'sumiu'
  const faltaram = saiu && c.passo ? Math.floor(parado / c.passo) : 0
  if (saiu && passo) for (let i = 1; i <= Math.min(4, Math.floor(parado / passo)); i++) barras.push({ chave: `v${i}`, altura: altura(normal), tipo: 'vem', dica: 'Faltou' })
  else if (c.proxima) barras.push({ chave: 'v', altura: altura(normal), tipo: 'vem', dica: `Deve comprar ${daquiA(hoje, c.proxima)}` })
  const resumo = (() => {
    const compra = c.passo ? costume(c.passo) : ''
    if (saiu) return compra ? `Comprava ${compra}. ${faltaram > 12 ? 'Faz tempo que não compra.' : `Já ${plural(faltaram, 'faltou', 'faltaram')} ${porExtenso(faltaram, true)} ${plural(faltaram, 'compra', 'compras')}.`}` : `Não compra há ${parado} dias.`
    if (c.situacao === 'caiu') {
      const agora = c.compras.filter(([d]) => d <= 30).reduce((t, [, v]) => t + v, 0)
      const parte = c.por_mes ? agora / c.por_mes : 1
      const menos = !agora ? 'não pediu nada' : parte >= 0.4 && parte <= 0.6 ? 'pediu metade' : parte < 0.9 ? `pediu ${Math.round(100 * (1 - parte))}% menos` : 'pediu menos'
      return `${compra ? `Compra ${compra}. ` : ''}Nos últimos 30 dias, ${menos}.`
    }
    if (c.situacao === 'voltou') return 'Voltou a comprar depois do toque.'
    if (!compra) return plural(c.compras.length, 'Fez uma compra.', `Fez ${porExtenso(c.compras.length, true)} compras.`)
    const semFalhar = c.compras.length > 5 && c.compras.every(([d], i) => !i || d - c.compras[i - 1]![0] <= c.passo! * 1.7)
    return `Compra ${compra}${semFalhar ? ', sem falhar' : ''}.`
  })()
  const ate = saiu ? `nenhuma desde ${mesDe(hoje, parado)}` : c.proxima ? `próxima ${daquiA(hoje, c.proxima)}` : `última ${noDia(hoje, parado)}`
  return { resumo, de: mesDe(hoje, itens[0]!.dia), ate, barras }
}

// ---- o toque dado ----------------------------------------------------------------------------------------------------------

export const CANAL: Record<CanalDecisao, string> = { whatsapp: 'WhatsApp', email: 'e-mail', ligacao: 'telefone' }
/** "pelo WhatsApp", "por e-mail". */
export const pelo = (canal: CanalDecisao) => `${canal === 'whatsapp' ? 'pelo' : 'por'} ${CANAL[canal]}`

/** Quem recebe o que fazer: `eu` quando é a própria pessoa que fala com o cliente (ou ninguém mais pode ser avisado). */
export interface QuemFala {
  nome: string
  eu: boolean
}

/** O que aconteceu, depois de dar. */
export function recado(d: Decisao, quem: QuemFala, hoje: string): string {
  const alvo = contatoDe(d)
  if (d.situacao === 'falhou') return `Não saiu. ${d.erro ?? 'Algo deu errado.'}`
  if (d.situacao === 'recusada') return `Certo, ${nomeDe(d)} não precisa.`
  const marcado = d.situacao === 'aceita' && d.executar_em ? diasAtras(hoje, d.executar_em) : 0
  if (marcado < 0) return d.canal === 'email' ? `Marcado: o e-mail para ${alvo} sai ${daquiA(hoje, -marcado)}.` : `Marcado: ${quem.eu ? 'você fala' : `${quem.nome} fala`} com ${alvo} ${daquiA(hoje, -marcado)}.`
  if (d.canal === 'email') return `O e-mail para ${alvo} já vai sair.`
  if (d.canal === 'whatsapp') return quem.eu ? `A conversa com ${alvo} está aberta no WhatsApp.` : `${quem.nome} já vai falar com ${alvo}.`
  return quem.eu ? `Agora é ligar para ${alvo}.` : `${quem.nome} já vai ligar para ${alvo}.`
}

export const paraLigar = (telefone: string) => `tel:+${telefone.replace(/\D/g, '')}`

/** O que abrir depois do toque, quando quem fala é quem deu: a conversa de novo ou o número para ligar. */
export function paraAbrir(d: Decisao, quem: QuemFala, hoje: string): { para: string; rotulo: string } | null {
  if (!quem.eu || !['aceita', 'executada'].includes(d.situacao) || (d.executar_em && diasAtras(hoje, d.executar_em) < 0)) return null
  if (d.canal === 'whatsapp') return d.link_whatsapp ? { para: d.link_whatsapp, rotulo: 'Abrir de novo' } : null
  return d.canal === 'ligacao' && d.contato?.telefone ? { para: paraLigar(d.contato.telefone), rotulo: formatarTelefone(d.contato.telefone) } : null
}

export const MOTIVOS: { valor: MotivoRecusa; rotulo: string }[] = [
  { valor: 'ja_resolvido', rotulo: 'Já resolvi' },
  { valor: 'eu_mesmo', rotulo: 'Eu mesmo cuido' },
  { valor: 'nao_prioridade', rotulo: 'Não é prioridade' },
  { valor: 'outro', rotulo: 'Outro motivo' },
]

// ---- todos os clientes -------------------------------------------------------------------------------------------------------

/** Embaixo de cada carinha, em Clientes. */
export function comoEsta(c: ClienteNaLista, hoje: string): string {
  if (!c.atual) return 'não é mais cliente'
  const nota = c.nota ? noDia(hoje, c.nota[0]) : ''
  if (c.pede?.tipo === 'retorno_concluido') return 'resolvemos, falta contar'
  if (c.pede?.tipo === 'queda_compras') return c.pede.sinal === 'caiu' ? 'está pedindo menos' : `parou há ${c.pede.dias} dias`
  if (c.pede) return nota ? `reclamou ${nota}` : 'pede um toque'
  if (c.marcado !== null) return c.marcado > 0 ? `toque ${daquiA(hoje, c.marcado)}` : 'toque dado hoje'
  if (c.situacao === 'parou') return 'parou de comprar'
  if (c.situacao === 'sumiu') return 'não compra faz tempo'
  if (aindaTriste(c.nota)) return 'ainda triste'
  if (c.situacao === 'caiu') return 'está pedindo menos'
  if (c.proxima) return `volta ${daquiA(hoje, c.proxima).replace(/^n[ao] /, '')}`
  if (c.situacao === 'novo') return 'está começando'
  return nota ? `falou ${nota}` : ''
}

/** Embaixo da foto da turma: como estão os que não pedem um toque hoje (`todos`: ninguém está na fila). Só diz que estão bem
 *  quando as compras contam isso. */
export function dosOutros(carteira: CarteiraRitmo, naFila: Set<number>, todos = false): string {
  const outros = carteira.total - naFila.size
  if (outros <= 0) return ''
  const s = carteira.situacoes
  const daFila = (carteira.clientes ?? []).filter((c) => naFila.has(c.id) && (c.situacao === 'parou' || c.situacao === 'caiu')).length
  const menos = Math.max(0, (s.parou ?? 0) + (s.caiu ?? 0) - daFila)
  const { total: tristes, nome } = carteira.tristes
  const n = outros.toLocaleString('pt-BR')
  const quem = outros === 1 ? (todos ? 'O cliente' : 'O outro') : todos ? `Os ${n} clientes` : `Os outros ${n}`
  const deles = todos ? `Dos ${n} clientes` : `Dos outros ${n}`
  if (!menos && !tristes) {
    if (carteira.motivo) return todos ? '' : outros === 1 ? 'E mais um cliente.' : `E mais ${n} clientes.`
    return outros === 1 ? `${quem} está bem.` : `${quem} estão bem.`
  }
  if (!menos && tristes === 1) return outros === 1 ? `${quem}, ${nome}, ainda está triste.` : `${deles}, só ${nome} ainda está triste.`
  const partes = [menos ? `${porExtenso(menos)} ${plural(menos, 'está comprando menos', 'estão comprando menos')}` : '', tristes ? `${porExtenso(tristes)} ainda ${plural(tristes, 'está triste', 'estão tristes')}` : ''].filter(Boolean)
  return outros === 1 ? `${quem} ${menos ? 'está comprando menos' : 'ainda está triste'}.` : `${deles}, ${partes.join(' e ')}.`
}
