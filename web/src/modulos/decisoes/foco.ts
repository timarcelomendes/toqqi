// 0038: a decisão em foco (Início), sem componente: a frase com os trechos que se trocam, a mensagem que acompanha cada
// troca, o que acontece ao aceitar e o gráfico das compras.
import type { AceitarDecisao, CanalDecisao, Decisao, GraficoCompras, QuandoDecisao } from '@/api'
import { FUSO, formatarDiaMes } from '@/utils/datas'
import { moedaCurta } from '@/utils/formatos'
import { primeiroNome } from './logica'

export type Variante = 'original' | 'curta' | 'formal'
export const ROTULOS_VARIANTE: Record<Variante, string> = { original: 'Original', curta: 'Mais curta', formal: 'Mais formal' }

export interface Escolha {
  responsavelId: number | null
  quando: QuandoDecisao
  canal: CanalDecisao
  texto: string
  assunto: string
}

/** Hoje; amanhã, se amanhã é dia útil; e segunda, quando não é hoje nem amanhã. */
export function opcoesQuando(agora: Date = new Date()): { valor: QuandoDecisao; rotulo: string }[] {
  const dia = new Intl.DateTimeFormat('en-US', { timeZone: FUSO, weekday: 'short' }).format(agora)
  const lista: { valor: QuandoDecisao; rotulo: string }[] = [{ valor: 'agora', rotulo: 'hoje' }]
  if (dia !== 'Fri' && dia !== 'Sat') lista.push({ valor: 'amanha', rotulo: 'amanhã' })
  if (dia !== 'Sun') lista.push({ valor: 'segunda', rotulo: 'na segunda' })
  return lista
}

const escapar = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

/** A mesma mensagem com o nome de quem vai falar ("Aqui é Rita" → "Aqui é Felipe"). */
export function trocarNome(texto: string, de: string | null | undefined, para: string | null | undefined): string {
  const a = primeiroNome(de)
  const b = primeiroNome(para)
  if (!a || !b || a === b) return texto
  return texto.replace(new RegExp(`(?<![\\p{L}\\p{N}])${escapar(a)}(?![\\p{L}\\p{N}])`, 'gu'), () => b)
}

export function variantesDe(d: Decisao, canal: CanalDecisao): Variante[] {
  const m = d.mensagens?.[canal]
  return m ? (['original', 'curta', 'formal'] as Variante[]).filter((v) => m[v]) : []
}

export function textoPronto(d: Decisao, canal: CanalDecisao, variante: Variante = 'original'): string {
  const m = d.mensagens?.[canal]
  return m?.[variante] ?? m?.original ?? (canal === d.canal ? (d.texto ?? '') : '')
}

/** Só o que mudou vai para a API: sem nada trocado, o corpo é vazio (aceita como o Toqqi decidiu). */
export function corpoDoAceite(d: Decisao, e: Escolha): AceitarDecisao {
  const c: AceitarDecisao = {}
  if (e.canal !== d.canal) c.canal = e.canal
  if (e.responsavelId !== null && e.responsavelId !== (d.responsavel?.id ?? null)) c.responsavel_id = e.responsavelId
  if (e.quando !== 'agora') c.quando = e.quando
  // a tela mostrou um texto: é ele que vale, também quando mudou só por causa do canal ou de quem fala
  if (e.texto.trim() !== (d.texto ?? '').trim() || c.canal) c.texto = e.texto.trim()
  if (e.canal === 'email' && e.assunto.trim() && e.assunto.trim() !== (d.assunto ?? '')) c.assunto = e.assunto.trim()
  return c
}

/** O que acontece ao aceitar, com as escolhas da frase. */
export function aoAceitarFoco(d: Decisao, canal: CanalDecisao, quando: QuandoDecisao, quem: { nome: string; tem_email: boolean; tem_teams?: boolean } | null): string {
  const nome = quem ? primeiroNome(quem.nome) : ''
  const avisado = !!quem && (quem.tem_email || !!quem.tem_teams)
  const contato = d.contato ? primeiroNome(d.contato.nome) : 'o cliente'
  let frase: string
  if (canal === 'email') frase = `eu mando o e-mail para ${contato}, no horário de envios da conta`
  else if (avisado) frase = canal === 'whatsapp' ? `${nome} recebe a mensagem pronta e manda do próprio WhatsApp` : `${nome} recebe o roteiro e o telefone para ligar`
  else frase = `${canal === 'whatsapp' ? 'a mensagem fica pronta para você mandar pelo WhatsApp' : 'o roteiro e o telefone ficam aqui para ligar'}${nome ? `, porque ${nome} não tem e-mail no cadastro` : ''}`
  const depois = d.tipo === 'retorno_concluido' ? '' : ' Depois eu acompanho as compras e conto se voltou.'
  if (quando === 'agora') return `Ao aceitar, ${frase}.${depois}`
  return `${quando === 'amanha' ? 'Amanhã' : 'Na segunda'}, às 9h, ${frase}. Até lá, dá para desfazer.${depois}`
}

// ── O gráfico das compras ───────────────────────────────────────────────────

const MESES = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']
const MESES_INTEIROS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro']
export const mesCurto = (m: string) => MESES[Number(m.slice(5)) - 1] ?? m
export const mesInteiro = (m: string) => MESES_INTEIROS[Number(m.slice(5)) - 1] ?? m

export interface LeituraCompras {
  colunas: { mes: string; rotulo: string; valor: number; altura: number; falta: number; atual: boolean; dica: string }[]
  /** Altura da linha do normal, de 0 a 100. */
  normal: number
  /** Este mês está abaixo do que o cliente costuma comprar até este dia. */
  abaixo: boolean
  frase: string
}

/** O mês atual ainda não acabou: ele se compara com o que o cliente costuma ter comprado até este mesmo dia. */
export function lerCompras(g: GraficoCompras): LeituraCompras {
  const topo = Math.max(g.normal, ...g.meses.map((m) => m.valor), 1)
  const pct = (v: number) => Math.round((1000 * v) / topo) / 10
  const ultimo = g.meses.length - 1
  const valorAtual = g.meses[ultimo]?.valor ?? 0
  const abaixo = g.normal_ate_hoje > 0 && valorAtual < g.normal_ate_hoje * 0.9
  const dia = Number(g.ate.slice(8, 10))
  const colunas = g.meses.map((m, i) => ({
    mes: m.mes,
    rotulo: mesCurto(m.mes),
    valor: m.valor,
    altura: pct(m.valor),
    falta: i === ultimo && abaixo ? Math.max(0, pct(g.normal_ate_hoje) - pct(m.valor)) : 0,
    atual: i === ultimo,
    dica: i === ultimo ? `${mesInteiro(m.mes)} até o dia ${dia}: ${moedaCurta(m.valor)}` : `${mesInteiro(m.mes)}: ${moedaCurta(m.valor)}`,
  }))
  const compra = valorAtual > 0 ? `comprou ${moedaCurta(valorAtual)}` : 'não comprou nada'
  const frase = abaixo
    ? `Neste mês, até o dia ${dia}, ${compra}. O costume até aqui é ${moedaCurta(g.normal_ate_hoje)}. Última compra em ${formatarDiaMes(g.ultima_em)}.`
    : `Neste mês, até o dia ${dia}, ${compra}, dentro do costume. Última compra em ${formatarDiaMes(g.ultima_em)}.`
  return { colunas, normal: pct(g.normal), abaixo, frase }
}
