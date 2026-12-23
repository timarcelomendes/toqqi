// O dia de quem usa: os toques que esperam, os já vistos e as linhas dos clientes. Um estado só para Hoje e para a linha do
// cliente (computador e celular): passar de uma para a outra não relê nem perde o que se fez. Troca de conta, recomeça.
import { computed, ref, shallowRef } from 'vue'
import { ApiError, decisoesApi, mensagemDoErro, ritmoApi, type AceitarDecisao, type CarteiraRitmo, type ClienteRitmo, type Decisao, type HistoriaCliente, type MotivoRecusa, type ResumoInicioDecisoes } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { diasAtras } from './frases'

/** Segundos em que ainda dá para desfazer um toque que sai agora. */
export const FOLGA_S = 20
/** O tempo da onda, no botão: o próximo só entra depois dela. */
const ONDA_MS = 900
const MAX_FILA = 20

export type Pessoa = NonNullable<ResumoInicioDecisoes['responsaveis']>[number]
export interface Ultimo {
  tipo: 'dado' | 'adiado' | 'recusado' | 'falhou'
  decisao: Decisao
  em: number
  /** Até quando dá para desfazer, no relógio daqui (o de quem usa pode estar errado: a conta é pela diferença na API). */
  ate: number
}

const carteira = shallowRef<CarteiraRitmo | null>(null)
const historias = shallowRef<Record<number, HistoriaCliente>>({})
const pendentes = ref<Decisao[]>([])
const total = ref(0)
const vistos = ref<Decisao[]>([])
const adiadas = ref<number[]>([])
const foco = ref<number | null>(null)
const batendo = ref<number | null>(null)
const ultimo = ref<Ultimo | null>(null)
const equipe = ref<Pessoa[]>([])
const pronto = ref(false)
const erro = ref<string | null>(null)
/** Muda a cada segundo só enquanto há o que desfazer: o "Desfazer" some na hora certa. */
const agora = ref(Date.now())
let relogio: ReturnType<typeof setInterval> | undefined
let daConta: unknown = null
let lendo: Promise<void> | null = null
/** Muda a cada coisa que a pessoa faz: uma leitura que começou antes não passa por cima. */
let versao = 0

export function limparRitmo() {
  carteira.value = null
  historias.value = {}
  pendentes.value = []
  vistos.value = []
  adiadas.value = []
  equipe.value = []
  foco.value = batendo.value = ultimo.value = erro.value = null
  total.value = 0
  pronto.value = false
  lendo = null
  clearInterval(relogio)
  relogio = undefined
}

// "Agora não" vale até amanhã, neste navegador (a decisão continua esperando, dentro do prazo dela)
const chaveAdiadas = () => `toqqi.toques-adiados.${String(daConta)}`
function lerAdiadas(hoje: string): number[] {
  try {
    const v = JSON.parse(localStorage.getItem(chaveAdiadas()) ?? 'null') as { dia: string; ids: number[] } | null
    return v?.dia === hoje && Array.isArray(v.ids) ? v.ids.filter((i) => typeof i === 'number') : []
  } catch {
    return []
  }
}
function guardarAdiadas() {
  try {
    localStorage.setItem(chaveAdiadas(), JSON.stringify({ dia: carteira.value?.hoje ?? hojeDaqui(), ids: adiadas.value }))
  } catch {
    /* sem armazenamento: vale só nesta visita */
  }
}
const hojeDaqui = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())

const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))

/** O cliente de uma decisão sem empresa (um contato solto): uma linha só com o que ele disse. */
function clienteSolto(d: Decisao, hoje: string): ClienteRitmo {
  const x = d.dados as { nota?: number; tipo_nota?: string; data_resposta?: string }
  return {
    id: -d.id, nome: d.empresa?.nome ?? d.contato?.nome ?? 'Cliente', segmento: null, responsavel: d.responsavel, situacao: 'sem_compras',
    passo: null, por_compra: null, por_mes: d.valor_em_jogo, proxima: null, compras: [], toques: [], marcado: null,
    respostas: x.nota !== undefined && x.data_resposta ? [[Math.max(0, diasAtras(hoje, x.data_resposta)), x.nota, x.tipo_nota ?? 'nps']] : [],
  }
}

export function usarRitmo() {
  const sessao = useSessaoStore()
  const conta = sessao.conta?.id ?? null
  if (conta !== daConta) {
    limparRitmo()
    daConta = conta
  }

  const hoje = computed(() => carteira.value?.hoje ?? hojeDaqui())
  const fila = computed(() => pendentes.value.filter((d) => !adiadas.value.includes(d.id)))
  /** O toque da vez: o que a pessoa abriu ou o primeiro da fila. */
  const vez = computed(() => fila.value.find((d) => d.id === foco.value) ?? fila.value[0] ?? null)
  const adiados = computed(() => pendentes.value.filter((d) => adiadas.value.includes(d.id)))
  const dados = computed(() => vistos.value.filter((d) => d.situacao === 'executada' || d.situacao === 'aceita'))
  const linhaDe = (d: Decisao): ClienteRitmo => carteira.value?.clientes.find((c) => c.id === d.empresa?.id) ?? clienteSolto(d, hoje.value)

  /** Lê tudo de novo (uma leitura por vez). */
  function carregar(): Promise<void> {
    if (lendo) return lendo
    const minha = daConta
    const v = versao
    // o recado de um toque de antes já não é novidade
    if (ultimo.value && Date.now() > Math.max(ultimo.value.em + 60_000, ultimo.value.tipo === 'adiado' ? 0 : ultimo.value.ate)) ultimo.value = null
    lendo = (async () => {
      const [linhas, resumo, tomadas] = await Promise.all([
        sessao.pode('contatos.ver') ? ritmoApi.linhas() : Promise.resolve(null),
        decisoesApi.resumo(MAX_FILA),
        decisoesApi.listar('tomadas', 1, 30),
      ])
      if (minha !== daConta) return
      if (v !== versao) return void setTimeout(() => void carregar(), 0)
      carteira.value = linhas
      const dia = linhas?.hoje ?? hojeDaqui()
      pendentes.value = resumo.proximas
      total.value = resumo.pendentes
      if (resumo.responsaveis?.length) equipe.value = resumo.responsaveis
      const deHoje = tomadas.itens.filter((d) => d.decidida_em && diasAtras(dia, d.decidida_em) === 0 && d.tipo !== 'toque').reverse()
      // na ordem em que a pessoa viu; as que chegaram de outro lugar vêm depois
      const ordem = vistos.value.map((d) => d.id)
      vistos.value = deHoje.sort((a, b) => (ordem.indexOf(a.id) + 1 || 99) - (ordem.indexOf(b.id) + 1 || 99))
      adiadas.value = [...new Set([...lerAdiadas(dia), ...adiadas.value])]
      erro.value = null
      pronto.value = true
    })()
      .catch((e: unknown) => {
        if (minha === daConta) erro.value = mensagemDoErro(e)
      })
      .finally(() => {
        lendo = null
      })
    return lendo
  }

  async function lerCliente(id: number): Promise<HistoriaCliente> {
    const h = await ritmoApi.cliente(id)
    historias.value = { ...historias.value, [id]: h }
    if (h.equipe.length) equipe.value = h.equipe
    return h
  }

  function marcar(tipo: Ultimo['tipo'], decisao: Decisao) {
    const { executar_em, decidida_em, situacao } = decisao
    const falta = tipo === 'adiado' ? Infinity : tipo === 'recusado' ? 590_000 : tipo === 'dado' && situacao === 'aceita' && executar_em && decidida_em ? Date.parse(executar_em) - Date.parse(decidida_em) - ONDA_MS - 500 : 0
    agora.value = Date.now()
    ultimo.value = { tipo, decisao, em: agora.value, ate: agora.value + falta }
    clearInterval(relogio)
    relogio = setInterval(() => {
      agora.value = Date.now()
      if (!podeDesfazer.value) clearInterval(relogio)
    }, 1000)
  }
  const podeDesfazer = computed(() => !!ultimo.value && agora.value < ultimo.value.ate)

  /** Dá o toque: o da fila (aceita a decisão) ou um por conta própria (`empresaId` e o contato). */
  async function dar(d: { id: number | null }, corpo: AceitarDecisao, propria?: { empresaId: number; contatoId: number }): Promise<Decisao> {
    const marca = d.id ?? 0
    batendo.value = marca
    try {
      const pedido = { ...corpo, folga: FOLGA_S }
      const [r] = await Promise.all([
        propria ? ritmoApi.darToque(propria.empresaId, { ...pedido, contato_id: propria.contatoId }) : decisoesApi.aceitar(d.id!, pedido),
        espera(ONDA_MS),
      ])
      versao++
      if (r.tipo !== 'toque') {
        pendentes.value = pendentes.value.filter((x) => x.id !== r.id)
        vistos.value = [...vistos.value.filter((x) => x.id !== r.id), r]
      }
      foco.value = null
      marcar(r.situacao === 'falhou' ? 'falhou' : 'dado', r)
      if (r.empresa) void lerCliente(r.empresa.id).catch(() => {})
      return r
    } catch (e) {
      // alguém decidiu antes, ou o prazo acabou: a fila de agora
      if (e instanceof ApiError && e.status === 409) void carregar()
      throw e
    } finally {
      batendo.value = null
    }
  }

  function adiar(d: Decisao) {
    adiadas.value = [...adiadas.value, d.id]
    guardarAdiadas()
    foco.value = null
    marcar('adiado', d)
  }

  async function recusar(d: Decisao, motivo: MotivoRecusa) {
    const r = await decisoesApi.recusar(d.id, { motivo })
    versao++
    pendentes.value = pendentes.value.filter((x) => x.id !== r.id)
    vistos.value = [...vistos.value, r]
    foco.value = null
    marcar('recusado', r)
    if (r.empresa && historias.value[r.empresa.id]) void lerCliente(r.empresa.id).catch(() => {})
  }

  async function desfazer() {
    const u = ultimo.value
    if (!u) return
    const { decisao } = u
    if (u.tipo !== 'adiado') {
      const r = await decisoesApi.desfazer(decisao.id)
      versao++
      vistos.value = vistos.value.filter((x) => x.id !== r.id)
      if (r.tipo !== 'toque') pendentes.value = [r, ...pendentes.value.filter((x) => x.id !== r.id)]
      if (r.empresa && historias.value[r.empresa.id]) await lerCliente(r.empresa.id).catch(() => {})
    }
    ultimo.value = null
    if (decisao.tipo !== 'toque') abrir(decisao.id)
  }

  /** Traz um toque da fila (ou deixado para depois) para a vez. */
  function abrir(id: number) {
    adiadas.value = adiadas.value.filter((x) => x !== id)
    guardarAdiadas()
    foco.value = id
    if (ultimo.value?.tipo === 'adiado' && ultimo.value.decisao.id === id) ultimo.value = null
  }

  return {
    carteira, historias, hoje, fila, vez, total, vistos, adiados, dados, equipe, pronto, erro, batendo, ultimo, podeDesfazer,
    carregar, lerCliente, dar, adiar, recusar, desfazer, abrir, linhaDe,
  }
}
