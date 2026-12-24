// O humor de cada carinha: a última nota de quem respondeu há pouco ou o que as compras mostram.
import type { Decisao, SituacaoRitmo } from '@/api'

/** De -1 (triste) a 1 (feliz); dormindo é quem parou de comprar; pisca é o Toqqi, no fim do dia; cobre fecha os olhos, sorrindo
 * (a tela de entrar, enquanto a pessoa digita a senha). */
export type Humor = number | 'dormindo' | 'pisca' | 'cobre'
/** [dias atrás, nota, tipo da nota], como a API manda. */
export type Nota = [number, number, string]

/** Até quando a última nota ainda diz como ele está (a mesma régua da API, em `tristes`). */
const DIAS_DA_NOTA = 45
const DO_NPS = [-1, -0.95, -0.9, -0.85, -0.8, -0.65, -0.45, 0, 0.35, 0.8, 1]
const DO_CSAT = [-1, -0.8, 0, 0.6, 1]

export function daNota(nota: number, tipo: string | null): number {
  return tipo === 'csat' ? DO_CSAT[Math.min(4, Math.max(0, Math.round(nota) - 1))]! : DO_NPS[Math.min(10, Math.max(0, Math.round(nota)))]!
}

export function humorDoCliente(situacao: SituacaoRitmo, nota: Nota | null | undefined): Humor {
  if (situacao === 'parou' || situacao === 'sumiu') return 'dormindo'
  if (nota && nota[0] <= DIAS_DA_NOTA) return daNota(nota[1], nota[2])
  if (situacao === 'caiu') return 0
  return nota && daNota(nota[1], nota[2]) >= 0 ? 1 : 0.5
}
/** Ainda triste: a última nota foi baixa, há pouco. */
export const aindaTriste = (nota: Nota | null | undefined) => !!nota && nota[0] <= DIAS_DA_NOTA && daNota(nota[1], nota[2]) < 0

export function humorDaDecisao(d: Pick<Decisao, 'tipo' | 'dados'>): Humor {
  const x = d.dados as { sinal?: string; nota?: number; tipo_nota?: string; ima?: boolean }
  if (d.tipo === 'queda_compras') return x.sinal === 'parou' ? 'dormindo' : 0
  if (x.ima && x.nota === 3) return 0 // encostou no ímã: mais ou menos
  return x.nota === undefined ? -0.65 : Math.min(-0.65, daNota(x.nota, x.tipo_nota ?? 'nps'))
}

/** A boca, num rosto de 100 por 100. */
export function boca(m: number): string {
  const a = Math.abs(m)
  const largura = m > 0 ? 6 + 3 * m : 6 + a
  const y = m > 0 ? 61 - 4 * m : 61 + 3 * a
  const curva = m > 0 ? 11 * m : 7 * m
  return `M${(50 - largura).toFixed(1)} ${y.toFixed(1)}Q50 ${(y + curva).toFixed(1)} ${(50 + largura).toFixed(1)} ${y.toFixed(1)}`
}
