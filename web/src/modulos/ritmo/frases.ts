// O que as telas novas dizem, em frases curtas e com as palavras de quem usa. Datas em dias atrás (o futuro é negativo).
import type { ClienteRitmo, Decisao, HistoriaCliente, MotivoRecusa, ToquePronto } from '@/api'
import { FUSO } from '@/utils/datas'
import { moedaInteira } from '@/utils/formatos'
import { formatarTelefone } from '@/utils/validacao'
import { primeiroNome } from '@/modulos/decisoes/logica'

const MESES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
const NA_SEMANA = ['no domingo', 'na segunda', 'na terça', 'na quarta', 'na quinta', 'na sexta', 'no sábado']
const POR_EXTENSO = ['Nenhum', 'Um', 'Dois', 'Três', 'Quatro', 'Cinco', 'Seis', 'Sete', 'Oito', 'Nove', 'Dez', 'Onze', 'Doze']

export const plural = (n: number, um: string, varios: string) => (n === 1 ? um : varios)
export const porExtenso = (n: number) => POR_EXTENSO[n] ?? String(n)
/** "R$ 31.200", com o R$ sempre grudado no número. */
export const reais = (v: number) => moedaInteira(v).replace(/\s/g, '\u00a0')
export const mil = (v: number) => (v >= 10_000 ? `R$\u00a0${Math.round(v / 1000)}\u00a0mil` : reais(v))

/** O dia, contado a partir de hoje ("AAAA-MM-DD"), em UTC para não depender do fuso de quem lê. */
export function dataDe(hoje: string, dia: number): Date {
  return new Date(Date.parse(`${hoje.slice(0, 10)}T00:00:00Z`) - dia * 86_400_000)
}
/** O dia ("AAAA-MM-DD") de um momento, em Brasília. */
const doDia = new Intl.DateTimeFormat('en-CA', { timeZone: FUSO, year: 'numeric', month: '2-digit', day: '2-digit' })
const noFuso = (data: string) => (data.length > 10 ? doDia.format(new Date(data)) : data)
/** Quantos dias antes de hoje (negativo: depois). Aceita um dia ou um momento. */
export const diasAtras = (hoje: string, data: string) => Math.round((Date.parse(`${hoje.slice(0, 10)}T00:00:00Z`) - Date.parse(`${noFuso(data)}T00:00:00Z`)) / 86_400_000)

/** "hoje", "ontem", "amanhã" ou "18 de dezembro" (com o ano, quando não é o de hoje e passou de meio ano). */
export function diaPorExtenso(hoje: string, dia: number): string {
  if (dia === 0) return 'hoje'
  if (dia === 1) return 'ontem'
  if (dia === -1) return 'amanhã'
  const d = dataDe(hoje, dia)
  const outroAno = Math.abs(dia) > 180 && d.getUTCFullYear() !== Number(hoje.slice(0, 4)) ? ` de ${d.getUTCFullYear()}` : ''
  return `${d.getUTCDate() === 1 ? '1º' : d.getUTCDate()} de ${MESES[d.getUTCMonth()]}${outroAno}`
}

/** "hoje", "ontem" ou "em 18 de dezembro". */
export const noDia = (hoje: string, dia: number) => (Math.abs(dia) <= 1 ? diaPorExtenso(hoje, dia) : `em ${diaPorExtenso(hoje, dia)}`)

/** Daqui a `n` dias: "hoje", "amanhã", "na quinta" ou "em 9 dias". */
export function daquiA(hoje: string, n: number): string {
  if (n <= 0) return 'hoje'
  if (n === 1) return 'amanhã'
  return n < 7 ? NA_SEMANA[dataDe(hoje, -n).getUTCDay()]! : `em ${n} dias`
}

/** Os meses que cabem na linha, pelo dia 1º de cada um. */
export function mesesNaLinha(hoje: string, alcance: number, futuro: number): { nome: string; dia: number }[] {
  const lista = []
  const d = dataDe(hoje, 0)
  for (let m = -Math.ceil(alcance / 28); m <= Math.ceil(futuro / 28); m++) {
    const primeiro = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + m, 1))
    const dia = Math.round((d.getTime() - primeiro.getTime()) / 86_400_000)
    // perto da costura o nome passaria para o outro lado
    if (dia <= alcance - 2 && dia >= -futuro && (dia > 16 || dia < 0)) lista.push({ nome: MESES[primeiro.getUTCMonth()]!, dia })
  }
  return lista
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

/** "R$ 31.200 por mês" e "compra toda semana", uma linha cada. */
export function quemE(c: ClienteRitmo): string[] {
  return [c.por_mes ? `${reais(c.por_mes)} por mês` : '', c.passo ? `compra ${costume(c.passo)}` : (c.segmento ?? '')].filter(Boolean)
}

export const contatoDe = (d: Pick<Decisao, 'contato'>) => (d.contato ? primeiroNome(d.contato.nome) : 'o cliente')
export const nomeDe = (d: Pick<Decisao, 'empresa' | 'contato'>) => d.empresa?.nome ?? d.contato?.nome ?? 'Cliente'

type Dados = {
  nota?: number
  tipo_nota?: string
  comentario?: string | null
  data_resposta?: string
  sinal?: 'parou' | 'caiu'
  dias?: number
  ultima_em?: string
  intervalo?: number
  normal?: number
  atual?: number
  compras?: { atual: number; anterior: number } | null
}
const dadosDe = (d: Decisao | ToquePronto) => d.dados as Dados
/** Quanto a menos está comprando, em %, ou null. */
function queda(x: Dados): number | null {
  if (x.sinal === 'caiu' && x.normal) return Math.round(100 * (1 - (x.atual ?? 0) / x.normal))
  const c = x.compras
  return c?.anterior && c.atual < c.anterior * 0.8 ? Math.round(100 * (1 - c.atual / c.anterior)) : null
}

/** O sinal que ele deu, em poucas palavras (a fila). */
export function sinal(d: Decisao): string {
  const x = dadosDe(d)
  if (d.tipo === 'retorno_concluido') return 'reclamou, já resolvemos'
  if (d.tipo === 'queda_compras') return x.sinal === 'caiu' ? `compra ${queda(x)}% menos` : `parou há ${x.dias} dias`
  const menos = queda(x)
  return `deu nota ${x.nota ?? 'baixa'}${menos ? ` e compra ${menos}% menos` : ''}`
}

/** O que o Toqqi propõe, em poucas palavras (a fila). */
export function proposta(d: Decisao): string {
  const quem = d.responsavel ? primeiroNome(d.responsavel.nome) : ''
  const alvo = contatoDe(d)
  if (d.tipo === 'retorno_concluido') return `Contar a ${alvo} que está resolvido`
  if (d.tipo === 'queda_compras' && dadosDe(d).sinal === 'caiu') return quem ? `${quem} pergunta a ${alvo} o que mudou` : `Perguntar a ${alvo} o que mudou`
  if (d.tipo === 'queda_compras') return quem ? `${quem} procura ${alvo}` : `Procurar ${alvo}`
  return quem ? `${quem} fala com ${alvo}` : `Falar com ${alvo}`
}

export interface Fala {
  texto: string
  quem: string
  /** De 0 a 10, para a boca; null quando ninguém disse nada. */
  nota: number | null
}

/** O porquê do toque: as palavras do cliente ou o que as compras mostram. */
export function porque(d: Decisao, hoje: string): Fala {
  const x = dadosDe(d)
  if (d.tipo === 'queda_compras') {
    if (x.sinal === 'caiu') return { texto: `Nos últimos 30 dias comprou ${reais(x.atual ?? 0)}. O normal é ${reais(x.normal ?? 0)}.`, quem: 'Pelas notas fiscais', nota: null }
    return {
      texto: `Comprava ${costume(x.intervalo ?? null) || 'sempre'}. Está há ${x.dias} dias sem comprar.`,
      quem: x.ultima_em ? `Última compra ${noDia(hoje, diasAtras(hoje, x.ultima_em))}` : '',
      nota: null,
    }
  }
  const quando = x.data_resposta ? `, ${diaPorExtenso(hoje, diasAtras(hoje, x.data_resposta))}` : ''
  const nota = x.nota ?? null
  return {
    texto: x.comentario ? `“${x.comentario}”` : nota === null ? d.porque : `Deu nota ${nota} e não escreveu nada.`,
    quem: `${d.contato?.nome ?? 'Cliente'}${quando}${nota === null ? '' : `, nota\u00a0${nota}`}`,
    nota: nota === null ? null : x.tipo_nota === 'csat' ? ((nota - 1) / 4) * 10 : nota,
  }
}

/** Letra menor para falas compridas. */
export function letraDaFala(texto: string): { fonte: number; linha: number; linhas: number } {
  if (texto.length <= 110) return { fonte: 27, linha: 35, linhas: 5 }
  if (texto.length <= 220) return { fonte: 21, linha: 29, linhas: 7 }
  return { fonte: 17, linha: 25, linhas: 8 }
}

export const QUANDO = { agora: 'hoje', amanha: 'amanhã', segunda: 'na segunda' } as const
export const CANAL = { whatsapp: 'WhatsApp', email: 'e-mail', ligacao: 'telefone' } as const

/** Quem recebe o que fazer: `eu` quando é a própria pessoa que fala com o cliente (ou ninguém mais pode ser avisado). */
export interface QuemFala {
  nome: string
  eu: boolean
}

/** O que acontece ao dar o toque, antes de dar. */
export function oQueAcontece(d: Decisao | ToquePronto, canal: Decisao['canal'], quem: QuemFala): string {
  const alvo = contatoDe(d)
  if (canal === 'email') return `Eu mando o e-mail para ${alvo}, no horário de envios.`
  if (canal === 'whatsapp') return quem.eu ? 'A conversa abre no seu WhatsApp, com a mensagem pronta.' : `${quem.nome} recebe a mensagem pronta e manda do próprio WhatsApp.`
  return quem.eu ? `O telefone de ${alvo} aparece aqui para você ligar.` : `${quem.nome} recebe o roteiro e o telefone para ligar.`
}

/** O que aconteceu, depois de dar. */
export function recado(d: Decisao, quem: QuemFala, hoje: string): string {
  const alvo = contatoDe(d)
  if (d.situacao === 'falhou') return `Não saiu: ${d.erro ?? 'algo deu errado'}`
  if (d.situacao === 'recusada') return `Certo: ${nomeDe(d)} não precisa de toque.`
  const marcado = d.situacao === 'aceita' && d.executar_em ? diasAtras(hoje, d.executar_em) : 0
  if (marcado < 0) return `Marcado: ${quem.eu ? 'você fala' : `${quem.nome} fala`} com ${alvo} ${daquiA(hoje, -marcado)}.`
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

/** Como o toque de hoje aparece em "Já vistos hoje". */
export function comoFicou(d: Decisao, hoje: string, adiada: boolean): string {
  if (adiada) return 'Volto a lembrar amanhã'
  if (d.situacao === 'recusada') return `Não precisa: ${(MOTIVOS.find((m) => m.valor === d.motivo_recusa)?.curto ?? 'outro motivo').toLowerCase()}`
  if (d.situacao === 'falhou') return `Não saiu: ${d.erro ?? 'algo deu errado'}`
  const sai = d.situacao === 'aceita' && d.executar_em ? diasAtras(hoje, d.executar_em) : 0
  const quem = d.responsavel ? `${primeiroNome(d.responsavel.nome)}, ` : ''
  return `${quem}${daquiA(hoje, -sai)}, por ${CANAL[d.canal]}`
}

export const MOTIVOS: { valor: MotivoRecusa; curto: string }[] = [
  { valor: 'ja_resolvido', curto: 'Já foi resolvido' },
  { valor: 'eu_mesmo', curto: 'Eu mesmo cuido' },
  { valor: 'nao_prioridade', curto: 'Não é prioridade' },
  { valor: 'texto', curto: 'A mensagem não está boa' },
  { valor: 'cliente_sensivel', curto: 'Pede cuidado especial' },
  { valor: 'outro', curto: 'Outro motivo' },
]

export interface Titulo {
  /** À esquerda, o que passou; à direita, o que vem. */
  antes: string
  depois: string
  fato: string
  recado: string
}

export function tituloDeHoje(v: { fila: number; valor: number; dados: number; adiados: number; calmos: number; semNada: boolean }): Titulo {
  if (v.fila) {
    return {
      antes: `${porExtenso(v.fila)} ${plural(v.fila, 'cliente deu', 'clientes deram')} sinal`,
      depois: plural(v.fila, 'e pede um toque.', 'e pedem um toque.'),
      fato: v.valor ? `${plural(v.fila, 'Compra', 'Juntos, compram')} ${mil(v.valor)} por mês.` : 'Eu olho as respostas e as compras todo dia.',
      recado: plural(v.fila, 'A mensagem já está pronta.', 'As mensagens já estão prontas.'),
    }
  }
  if (v.semNada) return { antes: 'Ainda não conheço', depois: 'os seus clientes.', fato: 'Preciso das suas vendas ou da sua lista.', recado: 'Leva poucos minutos.' }
  const calmos = v.calmos ? `${v.calmos} ${plural(v.calmos, 'cliente no ritmo', 'clientes no ritmo')}.` : 'Eu olho as respostas e as compras todo dia.'
  if (!v.dados && !v.adiados) return { antes: 'Tudo em dia.', depois: 'Ninguém pede um toque.', fato: calmos, recado: 'Aviso por e-mail quando alguém der sinal.' }
  return {
    antes: v.dados ? `${porExtenso(v.dados)} ${plural(v.dados, 'toque dado.', 'toques dados.')}` : 'Tudo visto.',
    depois: 'Por hoje é isso.',
    fato: v.adiados ? `${porExtenso(v.adiados)} ${plural(v.adiados, 'ficou', 'ficaram')} para amanhã.` : 'Ninguém que deu sinal ficou para trás.',
    recado: 'Amanhã eu olho de novo.',
  }
}

export function tituloDoCliente(h: HistoriaCliente): Pick<Titulo, 'antes' | 'depois' | 'fato'> {
  const c = h.cliente
  const depois = (() => {
    if (!h.empresa.ativa || h.empresa.perdida_em) return 'não é mais cliente.'
    if (h.decisao) return 'espera um toque.'
    if (h.marcado?.executar_em) {
      const sai = -diasAtras(h.hoje, h.marcado.executar_em)
      return sai > 0 ? `tem toque ${daquiA(h.hoje, sai)}.` : 'já teve seu toque.'
    }
    if (c.toques[0] === 0) return 'já teve seu toque.'
    if (c.situacao === 'parou') return 'parou de comprar.'
    if (c.situacao === 'caiu') return 'compra menos.'
    if (c.situacao === 'sumiu') return 'não compra mais.'
    if (c.proxima) return `volta ${daquiA(h.hoje, c.proxima)}.`
    if (c.situacao === 'novo') return 'está começando.'
    const falou = c.respostas[0]?.[0]
    return falou === undefined ? 'ainda não disse nada.' : falou === 0 ? 'falou hoje.' : falou === 1 ? 'falou ontem.' : `falou há ${falou} dias.`
  })()
  const partes = [c.passo ? costume(c.passo) : '', c.por_mes ? `${reais(c.por_mes)} por mês` : ''].filter(Boolean)
  const desde = h.empresa.cliente_desde ? `Cliente desde ${h.empresa.cliente_desde.slice(0, 4)}.` : ''
  return { antes: c.nome, depois, fato: c.passo ? `Compra ${partes.join(', ')}.` : partes.length ? `${partes[0]}.` : desde }
}

/** O tamanho da letra do título para as duas metades caberem, cada uma no seu lado da costura. */
export function letraDoTitulo(antes: string, depois: string, costura: number): string {
  const cabe = (texto: string, cqw: number) => `calc((${cqw}cqw - 64px) / ${Math.max(1, texto.length * 0.53).toFixed(1)})`
  return `max(20px, min(clamp(24px, 3.47cqw, 58px), ${cabe(antes, costura)}, ${cabe(depois, 100 - costura)}))`
}

/** Uma frase para quem ouve a tela em vez de ver as bolinhas. */
export function descreverLinha(c: ClienteRitmo, hoje: string): string {
  const frases = []
  if (c.passo) frases.push(`Compra ${costume(c.passo)}`)
  if (c.compras.length) frases.push(`última compra ${noDia(hoje, c.compras[0]![0])}`)
  if (c.situacao === 'parou') frases.push('parou de comprar')
  if (c.situacao === 'caiu') frases.push('está comprando menos')
  if (c.proxima) frases.push(`deve comprar ${daquiA(hoje, c.proxima)}`)
  if (!c.compras.length && c.respostas.length) frases.push(`última nota ${c.respostas[0]![1]}, ${diaPorExtenso(hoje, c.respostas[0]![0])}`)
  return frases.length ? `${frases.join(', ')}.` : ''
}
