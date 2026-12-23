// A foto da turma: as carinhas juntas, as maiores (quem compra mais) no meio, sem encostar.
export interface Redondo {
  raio: number
}
export type NaFoto<T> = T & { x: number; y: number }

const VAO = 7
const VOLTAS = 90

/** `achata`: menor que 1, a foto fica mais larga do que alta. As posições são do canto de cada carinha. */
export function fotoDaTurma<T extends Redondo>(itens: T[], achata = 0.6): { largura: number; altura: number; caras: NaFoto<T>[] } {
  const postos: NaFoto<T>[] = []
  for (const it of [...itens].sort((a, b) => b.raio - a.raio)) {
    let melhor: { x: number; y: number; longe: number } | null = postos.length ? null : { x: 0, y: 0, longe: 0 }
    for (const a of postos) {
      const r = a.raio + it.raio + VAO
      for (let v = 0; v < VOLTAS; v++) {
        const g = (v / VOLTAS) * 2 * Math.PI
        const x = a.x + r * Math.cos(g)
        const y = a.y + r * Math.sin(g)
        const longe = Math.hypot(x * achata, y)
        if (melhor && longe >= melhor.longe - 0.01) continue
        if (postos.every((p) => Math.hypot(p.x - x, p.y - y) >= p.raio + it.raio + VAO - 0.01)) melhor = { x, y, longe }
      }
    }
    postos.push({ ...it, x: melhor!.x, y: melhor!.y })
  }
  if (!postos.length) return { largura: 0, altura: 0, caras: [] }
  const esquerda = Math.min(...postos.map((p) => p.x - p.raio))
  const topo = Math.min(...postos.map((p) => p.y - p.raio))
  return {
    largura: Math.max(...postos.map((p) => p.x + p.raio)) - esquerda,
    altura: Math.max(...postos.map((p) => p.y + p.raio)) - topo,
    caras: postos.map((p) => ({ ...p, x: p.x - p.raio - esquerda, y: p.y - p.raio - topo })),
  }
}

/** O raio de cada um pela área: quem compra mais aparece maior. Sem valores, todos iguais. */
export function raioDe(valores: (number | null)[], menor = 23, maior = 56): (v: number | null) => number {
  const v = valores.filter((x): x is number => x !== null)
  const min = Math.min(...v)
  const max = Math.max(...v)
  if (!v.length || max <= min) return () => (menor + maior) / 2.6
  return (x) => menor + (maior - menor) * Math.sqrt(Math.max(0, (x ?? min) - min) / (max - min))
}
