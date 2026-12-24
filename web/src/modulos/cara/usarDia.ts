// O dia de quem usa: os toques que esperam, os já vistos e os clientes. Um estado só para Hoje e para a tela do cliente:
// passar de uma para a outra não relê nem perde o que se fez. Troca de conta, recomeça.
import { computed, ref, shallowRef } from 'vue'
import { ApiError, decisoesApi, mensagemDoErro, ritmoApi, type AceitarDecisao, type CarteiraRitmo, type ClienteRitmo, type Decisao, type HistoriaCliente, type MotivoRecusa, type ResumoInicioDecisoes } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { diasAtras, nomeDe, paraAbrir, recado, type QuemFala } from './frases'

/** Segundos em que ainda dá para desfazer um toque que sai agora. */
export const FOLGA_S = 20
/** O tempo do toque: a bolinha voa do botão até a carinha, que sente e pisca. O próximo só entra depois. */
export const TOQUE_MS = 1150
const MAX_FILA = 20

export type Pessoa = NonNullable<ResumoInicioDecisoes['responsaveis']>[number]
export interface Ultimo {
  tipo: 'dado' | 'adiado' | 'recusado' | 'falhou'
  decisao: Decisao
  quem: QuemFala
  em: number
  /** Até quando dá para desfazer, no relógio daqui (o de quem usa pode estar errado: a conta é pela diferença na API). */
  ate: number
}

/** Um toque do dia: espera, foi dado, ficou para depois ou não precisa (também o que falhou ou alguém recusou). */
export interface DoDia {
  decisao: Decisao
  cliente: ClienteRitmo
  estado: 'espera' | 'dado' | 'depois' | 'nao'
}

const carteira = shallowRef<CarteiraRitmo | null>(null)
const historias = shallowRef<Record<number, HistoriaCliente>>({})
const pendentes = ref<Decisao[]>([])
const total = ref(0)
const vistos = ref<Decisao[]>([])
const adiadas = ref<number[]>([])
/** Os toques do dia, na ordem da fila: quem foi visto continua no lugar. */
const ordem = ref<number[]>([])
const foco = ref<number | null>(null)
const ultimoVisto = ref<number | null>(null)
const batendo = ref<number | null>(null)
const ultimo = ref<Ultimo | null>(null)
const equipe = ref<Pessoa[]>([])
/** Os toques estão em pausa, nas Configurações. */
const pausado = ref(false)
/** Quem acabou de chamar pelo ímã (docs/api-imas.md), com a tela já aberta. */
const chegou = ref<Decisao | null>(null)
const pronto = ref(false)
const erro = ref<string | null>(null)
/** Muda a cada segundo só enquanto há o que desfazer: o "Desfazer" some na hora certa. */
const agora = ref(Date.now())
let relogio: ReturnType<typeof setInterval> | undefined
let daConta: unknown = null
let lendo: Promise<void> | null = null
/** Muda a cada coisa que a pessoa faz: uma leitura que começou antes não passa por cima. */
let versao = 0

export function limparDia() {
  carteira.value = null
  historias.value = {}
  pendentes.value = []
  vistos.value = []
  adiadas.value = []
  ordem.value = []
  equipe.value = []
  foco.value = batendo.value = ultimo.value = erro.value = ultimoVisto.value = chegou.value = null
  total.value = 0
  pausado.value = false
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

export function usarDia() {
  const sessao = useSessaoStore()
  const conta = sessao.conta?.id ?? null
  if (conta !== daConta) {
    limparDia()
    daConta = conta
  }

  const hoje = computed(() => carteira.value?.hoje ?? hojeDaqui())
  const lugar = (id: number) => ordem.value.indexOf(id)
  const fila = computed(() => pendentes.value.filter((d) => !adiadas.value.includes(d.id)).sort((a, b) => lugar(a.id) - lugar(b.id)))
  /** O toque da vez: o que a pessoa abriu, o seguinte ao último visto ou o primeiro que ainda espera. */
  const vez = computed(() => {
    const depois = ultimoVisto.value === null ? -1 : lugar(ultimoVisto.value)
    return fila.value.find((d) => d.id === foco.value) ?? fila.value.find((d) => lugar(d.id) > depois) ?? fila.value[0] ?? null
  })
  /** Quantos ainda esperam (a tela lê só os primeiros). */
  const faltam = computed(() => Math.max(fila.value.length, total.value - adiados.value.length))
  const adiados = computed(() => pendentes.value.filter((d) => adiadas.value.includes(d.id)))
  /** O dia inteiro, na ordem: quem espera, quem recebeu o toque e quem ficou para depois ou não precisa. */
  const dia = computed<DoDia[]>(() => {
    const todos = new Map([...pendentes.value, ...vistos.value].map((d) => [d.id, d]))
    return ordem.value.flatMap((id) => {
      const d = todos.get(id)
      if (!d) return []
      const estado = adiadas.value.includes(id) ? 'depois' : d.situacao === 'pendente' ? 'espera' : d.situacao === 'aceita' || d.situacao === 'executada' ? 'dado' : 'nao'
      return [{ decisao: d, cliente: linhaDe(d), estado } as const]
    })
  })
  const linhaDe = (d: Decisao): ClienteRitmo => carteira.value?.clientes.find((c) => c.id === d.empresa?.id) ?? clienteSolto(d, hoje.value)
  /** Recebeu um toque hoje, da fila ou por conta própria. */
  const tocado = (c: ClienteRitmo) => {
    const agoraDele = historias.value[c.id]?.cliente ?? c
    return dia.value.some((x) => x.estado === 'dado' && x.cliente.id === c.id) || agoraDele.toques[0] === 0 || agoraDele.marcado === 0
  }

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
      const lido = linhas?.hoje ?? hojeDaqui()
      if (pronto.value) chegou.value = resumo.proximas.find((d) => d.dados.ima && !ordem.value.includes(d.id)) ?? resumo.proximas.find((d) => d.id === chegou.value?.id) ?? null
      pendentes.value = resumo.proximas
      total.value = resumo.pendentes
      pausado.value = resumo.pausado
      if (resumo.responsaveis?.length) equipe.value = resumo.responsaveis
      const deHoje = tomadas.itens.filter((d) => d.decidida_em && diasAtras(lido, d.decidida_em) === 0 && d.tipo !== 'toque').reverse()
      vistos.value = deHoje
      // quem já tem lugar fica nele; os vistos em outro momento vêm antes, os novos no fim da fila
      const novos = (l: Decisao[]) => l.map((d) => d.id).filter((id) => !ordem.value.includes(id))
      ordem.value = [...novos(deHoje), ...ordem.value, ...novos(resumo.proximas)]
      adiadas.value = [...new Set([...lerAdiadas(lido), ...adiadas.value])]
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

  /** Uma espiada leve, de tempos em tempos: só relê tudo quando chegou um toque que a tela ainda não tem. */
  async function espiar() {
    if (!pronto.value || batendo.value !== null || lendo) return
    const { proximas } = await decisoesApi.resumo(MAX_FILA).catch(() => ({ proximas: [] as Decisao[] }))
    if (batendo.value === null && proximas.some((d) => !ordem.value.includes(d.id))) await carregar()
  }

  async function lerCliente(id: number): Promise<HistoriaCliente> {
    const h = await ritmoApi.cliente(id)
    historias.value = { ...historias.value, [id]: h }
    if (h.equipe.length) equipe.value = h.equipe
    return h
  }

  const relerSeAberto = (d: Decisao): Promise<unknown> => (d.empresa && historias.value[d.empresa.id] ? lerCliente(d.empresa.id).catch(() => {}) : Promise.resolve())

  function marcar(tipo: Ultimo['tipo'], decisao: Decisao, quem: QuemFala = { nome: '', eu: false }) {
    const { executar_em, decidida_em, situacao } = decisao
    const falta = tipo === 'adiado' ? Infinity : tipo === 'recusado' ? 590_000 : tipo === 'dado' && situacao === 'aceita' && executar_em && decidida_em ? Date.parse(executar_em) - Date.parse(decidida_em) - TOQUE_MS - 500 : 0
    agora.value = Date.now()
    ultimo.value = { tipo, decisao, quem, em: agora.value, ate: agora.value + falta }
    clearInterval(relogio)
    relogio = setInterval(() => {
      agora.value = Date.now()
      if (!podeDesfazer.value) clearInterval(relogio)
    }, 1000)
  }
  const podeDesfazer = computed(() => !!ultimo.value && agora.value < ultimo.value.ate)
  /** O que acabou de acontecer, em palavras, com o que dá para abrir (a conversa de novo, o número para ligar). */
  const acabou = computed(() => {
    const u = ultimo.value
    if (!u) return null
    return { decisao: u.decisao, texto: u.tipo === 'adiado' ? `${nomeDe(u.decisao)} fica para amanhã.` : recado(u.decisao, u.quem, hoje.value), abrir: paraAbrir(u.decisao, u.quem, hoje.value) }
  })

  /** Dá o toque: o da fila (aceita a decisão) ou um por conta própria (`empresaId` e o contato). `relida`: a história do
   *  cliente, quando a tela dele já foi aberta. */
  async function dar(d: { id: number | null }, corpo: AceitarDecisao, quem: QuemFala, propria?: { empresaId: number; contatoId: number }): Promise<{ relida: Promise<unknown> }> {
    batendo.value = d.id ?? 0
    try {
      const pedido = { ...corpo, folga: FOLGA_S }
      const [r] = await Promise.all([
        propria ? ritmoApi.darToque(propria.empresaId, { ...pedido, contato_id: propria.contatoId }) : decisoesApi.aceitar(d.id!, pedido),
        espera(TOQUE_MS),
      ])
      versao++
      if (r.tipo !== 'toque') {
        pendentes.value = pendentes.value.filter((x) => x.id !== r.id)
        vistos.value = [...vistos.value.filter((x) => x.id !== r.id), r]
        if (!ordem.value.includes(r.id)) ordem.value = [r.id, ...ordem.value]
      }
      if (d.id !== null) {
        ultimoVisto.value = d.id
        total.value--
      }
      foco.value = null
      marcar(r.situacao === 'falhou' ? 'falhou' : 'dado', r, quem)
      return { relida: relerSeAberto(r) }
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
    ultimoVisto.value = d.id
    foco.value = null
    marcar('adiado', d)
  }

  async function recusar(d: Decisao, motivo: MotivoRecusa) {
    const r = await decisoesApi.recusar(d.id, { motivo })
    versao++
    pendentes.value = pendentes.value.filter((x) => x.id !== r.id)
    vistos.value = [...vistos.value, r]
    total.value--
    ultimoVisto.value = d.id
    foco.value = null
    marcar('recusado', r)
    await relerSeAberto(r)
  }

  async function desfazer() {
    const u = ultimo.value
    if (!u) return
    const { decisao } = u
    if (u.tipo !== 'adiado') {
      const r = await decisoesApi.desfazer(decisao.id)
      versao++
      vistos.value = vistos.value.filter((x) => x.id !== r.id)
      if (r.tipo !== 'toque') {
        pendentes.value = [r, ...pendentes.value.filter((x) => x.id !== r.id)]
        total.value++
      }
      await relerSeAberto(r)
    }
    ultimo.value = null
    if (decisao.tipo !== 'toque') abrir(decisao.id)
  }

  /** Traz um toque da fila (ou deixado para depois) para a vez. */
  function abrir(id: number) {
    adiadas.value = adiadas.value.filter((x) => x !== id)
    guardarAdiadas()
    foco.value = id
    if (chegou.value?.id === id) chegou.value = null
    if (ultimo.value?.tipo === 'adiado' && ultimo.value.decisao.id === id) ultimo.value = null
  }

  return {
    carteira, historias, hoje, fila, faltam, vez, dia, adiados, equipe, pausado, chegou, pronto, erro, batendo, acabou, podeDesfazer,
    carregar, espiar, lerCliente, dar, adiar, recusar, desfazer, abrir, linhaDe, tocado,
  }
}
