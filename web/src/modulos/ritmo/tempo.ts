// A linha do cliente (docs/ritmo-visual.md): onde cada compra, toque e resposta fica na tela. Uma lei só: à esquerda, o que
// já aconteceu; à direita, o que vai acontecer; no meio, hoje. No celular, em cima e embaixo. Sem componente, para testar.
import type { ClienteRitmo } from '@/api'

/** Uma posição na tela: uma parte em % da largura (cqw) e uma em px. */
export type Posicao = [cqw: number, px: number]
export type EscalaDoTempo = (dia: number) => Posicao

/** O começo (ou, com `d`, o centro) de uma coisa de `d` px na posição. */
export const css = ([a, b]: Posicao, d = 0): string => `calc(${a.toFixed(3)}cqw + ${(b - d / 2).toFixed(1)}px)`

/**
 * O tempo na tela, em dias atrás (o futuro é negativo): `alcance` dias vão de `de` px até a costura, que fica em `costura`%
 * da largura; o futuro segue depois dela na mesma escala. `vao` é o respiro de cada lado da costura.
 */
export function tempo(costura: number, alcance: number, de: number, vao: number): EscalaDoTempo {
  return (dia) => {
    const t = dia / alcance
    return dia >= 0 ? [costura * (1 - t), de * t - vao * (1 - t)] : [costura * (1 - t), vao + t * (de + vao)]
  }
}

/** A boca de uma nota de 0 a 10, com `w` px de largura: triste embaixo de 6,5, contente em cima. */
export function boca(nota: number, w: number): string {
  const k = ((nota - 6.5) / 3.5) * w * 0.28
  return `M${-w / 2} ${(-k / 2).toFixed(1)}Q0 ${(k * 1.5).toFixed(1)} ${w / 2} ${(-k / 2).toFixed(1)}`
}

/** A nota na régua de 0 a 10 (a satisfação, de 1 a 5, vira de 0 a 10). */
export const notaDeZeroADez = (nota: number, tipo: string | null | undefined) => (tipo === 'csat' ? ((nota - 1) / 4) * 10 : nota)

/** De quem compra quase todo dia só cabem alguns anéis: um a cada `minimo` dias, no costume dele. */
const aCada = (passo: number, minimo: number) => passo * Math.max(1, Math.ceil(minimo / passo))

/** Os dias em que o cliente costumava comprar e não comprou: agora (quem parou) e nos silêncios do meio (dois avisos). */
export function faltas(c: Pick<ClienteRitmo, 'compras' | 'passo' | 'situacao'>, minimo = 1): { dia: number; agora: boolean }[] {
  const { passo, compras } = c
  if (!passo || !compras.length) return []
  const lista: { dia: number; agora: boolean }[] = []
  const pulo = aCada(passo, minimo)
  if (c.situacao === 'parou') for (let d = compras[0]![0] - pulo; d > 0; d -= pulo) lista.push({ dia: d, agora: true })
  compras.forEach(([dia], i) => {
    const antes = compras[i + 1]?.[0]
    if (antes === undefined || antes - dia <= 2.5 * passo) return
    for (const k of [1, 2]) if (antes - pulo * k > dia + passo * 0.6) lista.push({ dia: antes - pulo * k, agora: false })
  })
  return lista
}

/** Uma compra bem menor que o costume, de quem está comprando menos agora. */
export const veioMenor = (c: Pick<ClienteRitmo, 'situacao' | 'por_compra'>, dia: number, valor: number) =>
  c.situacao === 'caiu' && dia <= 45 && !!c.por_compra && valor < c.por_compra * 0.65

/** Os próximos dias em que ele deve comprar (negativos), se o costume continuar. */
export function proximas(c: Pick<ClienteRitmo, 'proxima' | 'passo'>, quantas = 4, minimo = 1): number[] {
  return c.proxima && c.passo ? Array.from({ length: quantas }, (_, k) => -(c.proxima! + k * aCada(c.passo!, minimo))) : []
}

/** O tamanho da bolinha: a área é o valor. `maior` é a compra de costume do maior cliente da tela, com `cheia` px. */
export function tamanho(valor: number, maior: number, cheia: number, minimo = 4): number {
  return Math.min(cheia * 1.5, Math.max(minimo, cheia * Math.sqrt(Math.max(0, valor) / Math.max(maior, 1))))
}

export type TipoMarca = 'compra' | 'menor' | 'falta' | 'silencio' | 'proxima' | 'toque' | 'resposta'
export interface Marca {
  chave: string
  tipo: TipoMarca
  dia: number
  d: number
  /** De 0 a 1. */
  op: number
  /** Só nas respostas: o desenho da boca. */
  boca?: string
  dica?: string
}

export interface OpcoesMarcas {
  /** Até quantos dias atrás entram na linha (o resto existe, apagado, para aparecer na hora de abrir o cliente). */
  alcance: number
  /** A compra de costume do maior cliente (null: cada um na própria medida). */
  maior: number | null
  cheia: number
  minimo?: number
  /** Quantos px tem um dia: a bolinha não passa do espaço entre duas compras, e os anéis não se amontoam. */
  pxPorDia: number
  /** Mostra o que faltou, o que veio menor e o que ele disse. */
  detalhes: boolean
  futuro: boolean
  bocas?: number
}

/** Tudo o que aparece na linha de um cliente, do mais antigo ao mais novo dentro de cada tipo. */
export function marcas(c: ClienteRitmo, o: OpcoesMarcas): Marca[] {
  const normal = c.por_compra ?? 0
  const cabe = Math.max(5, (c.passo ?? 7) * o.pxPorDia * 1.02)
  const medida = (v: number) => Math.min(cabe, tamanho(v, o.maior ?? normal, o.cheia, o.minimo))
  const minimo = Math.ceil((medida(normal) + 2) / o.pxPorDia)
  const dentro = (dia: number) => (dia <= o.alcance ? 1 : 0)
  const lista: Marca[] = []
  for (const [dia, valor] of c.compras) {
    if (o.detalhes && veioMenor(c, dia, valor)) lista.push({ chave: `m${dia}`, tipo: 'menor', dia, d: medida(normal) + 5, op: dentro(dia) })
    lista.push({ chave: `c${dia}`, tipo: 'compra', dia, d: medida(valor), op: dentro(dia) })
  }
  if (o.detalhes) for (const f of faltas(c, minimo)) lista.push({ chave: `f${f.dia}`, tipo: f.agora ? 'falta' : 'silencio', dia: f.dia, d: medida(normal) + 3, op: dentro(f.dia) })
  if (o.futuro) proximas(c, 4, minimo).forEach((dia, k) => lista.push({ chave: `p${k}`, tipo: 'proxima', dia, d: Math.max(6, medida(normal) + 1), op: 1 - k * 0.24 }))
  c.toques.forEach((dia, k) => lista.push({ chave: `t${dia}.${k}`, tipo: 'toque', dia, d: o.detalhes ? (dia ? 20 : 26) : 11, op: dentro(dia) }))
  // o que já tem hora: em cima da costura (hoje) ou no dia dele
  if (c.marcado !== null) lista.push({ chave: 'marcado', tipo: 'toque', dia: -c.marcado, d: o.detalhes ? 26 : 11, op: 1 })
  const soDisse = !c.compras.length
  if (o.bocas || soDisse) {
    const w = o.bocas ?? 14
    c.respostas.forEach(([dia, nota, tipo], k) => lista.push({ chave: `r${dia}.${k}`, tipo: 'resposta', dia, d: w, op: dentro(dia), boca: boca(notaDeZeroADez(nota, tipo), w * 0.82) }))
  }
  return lista
}

/** A maior compra de costume entre os clientes da tela (a que ocupa a bolinha cheia). */
export function maiorCompra(clientes: Pick<ClienteRitmo, 'por_compra'>[]): number {
  return Math.max(1, ...clientes.map((c) => c.por_compra ?? 0))
}
