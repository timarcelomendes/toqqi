<script setup lang="ts">
// Hoje e a linha do cliente, no computador (docs/ritmo-visual.md): o mesmo palco. Cada cliente é uma linha de bolinhas que
// não some ao passar de uma tela para a outra: ao abrir um cliente, a linha dele sobe e mostra seis meses. À esquerda da
// costura, o que ele comprou e disse; em cima dela, o toque; à direita, a frase, a mensagem e as próximas compras.
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, empresasApi, mensagemDoErro, type AceitarDecisao, type ClienteRitmo, type Decisao, type MotivoRecusa, type SituacaoRitmo } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import { primeiroNome } from '@/modulos/decisoes/logica'
import AcaoToque from './AcaoToque.vue'
import BocaNota from './BocaNota.vue'
import FichaCliente from './FichaCliente.vue'
import HistoriaLista from './HistoriaLista.vue'
import LinkAbrir from './LinkAbrir.vue'
import Palavra from './Palavra.vue'
import { comoFicou, daquiA, descreverLinha, diaPorExtenso, letraDaFala, letraDoTitulo, mesesNaLinha, noDia, nomeDe, paraAbrir, plural, porque, proposta, quemE, reais, recado, sinal, tituloDeHoje, tituloDoCliente, type QuemFala } from './frases'
import { css, maiorCompra, marcas, tempo, type Marca, type Posicao } from './tempo'
import { escalaDe, usarAltura } from './usarTela'
import { usarRitmo } from './usarRitmo'

const props = defineProps<{ lugar: 'hoje' | 'cliente'; empresaId: number | null; largura: number }>()
const sessao = useSessaoStore()
const router = useRouter()
const r = usarRitmo()
const { carteira, historias, hoje, fila, vez, vistos, adiados, dados, equipe, pronto, erro, batendo, ultimo, podeDesfazer } = r

const S = 60
const LINHAS_Y = 178
const TEXTO = 138
const emHoje = computed(() => props.lugar === 'hoje')
const escala = computed(() => escalaDe(props.largura))
const largura = computed(() => props.largura / escala.value)

// ---- ler ----
const naoExiste = ref(false)
const erroCliente = ref<string | null>(null)
async function lerCliente() {
  if (props.empresaId === null) return
  naoExiste.value = false
  erroCliente.value = null
  try {
    const h = await r.lerCliente(props.empresaId)
    if (props.lugar === 'cliente') document.title = `${h.cliente.nome} · Toqqi`
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) naoExiste.value = true
    else erroCliente.value = mensagemDoErro(e)
  }
}
const entrando = ref(true)
const chamarDeHoje = () => (document.title = 'Hoje · Toqqi')
onMounted(async () => {
  if (emHoje.value) chamarDeHoje()
  else await lerCliente()
  await r.carregar()
  setTimeout(() => (entrando.value = false), 2500)
})
watch([() => props.lugar, () => props.empresaId], ([lugar]) => {
  contatoId.value = null
  aponta.value = null
  if (lugar === 'cliente') return void lerCliente()
  chamarDeHoje()
  void r.carregar()
}, { flush: 'post' })
const historia = computed(() => (props.empresaId === null ? null : (historias.value[props.empresaId] ?? null)))

// ---- as linhas ----
type Modo = 'foco' | 'fila' | 'visto' | 'fora' | 'calmo' | 'cliente'
const MEIO: Record<Modo, number> = { foco: 58, fila: 28, visto: 16, fora: 14, calmo: 11, cliente: 58 }
const ESCALA: Record<Modo, number> = { foco: 1, fila: 0.82, visto: 0.72, fora: 0.68, calmo: 0.62, cliente: 1 }
interface Linha {
  chave: string
  cliente: ClienteRitmo
  decisao: Decisao | null
  modo: Modo
  y: number
  ve: boolean
}
interface Rotulo {
  texto: string
  y: number
  dia?: boolean
}
const MAX_NA_FILA = 7
const filaToda = ref(false)
const altFala = usarAltura()
const altAcao = ref(0)

const dias = computed(() => (!emHoje.value ? 180 : largura.value < 1360 ? 88 : 120))
const X = computed(() => (emHoje.value ? tempo(S, dias.value, 284, 76) : tempo(S, 180, 66, 84)))
const pxPorDia = computed(() => (largura.value * S) / 100 / dias.value - (emHoje.value ? 360 : 150) / dias.value)

const composicao = computed(() => {
  const linhas: Linha[] = []
  const rotulos: Rotulo[] = []
  const usados = new Set<number>()
  let y = LINHAS_Y
  const por = (decisao: Decisao, modo: Modo) => {
    const cliente = r.linhaDe(decisao)
    linhas.push({ chave: usados.has(cliente.id) ? `d${decisao.id}` : `c${cliente.id}`, cliente, decisao, modo, y, ve: emHoje.value })
    usados.add(cliente.id)
  }
  const ordem = vez.value ? [vez.value, ...fila.value.filter((d) => d.id !== vez.value!.id)] : []
  const naTela = filaToda.value ? ordem : ordem.slice(0, MAX_NA_FILA)
  naTela.forEach((d, i) => {
    por(d, i ? 'fila' : 'foco')
    y += i ? 58 : Math.max(352, TEXTO + 34 + Math.max(altFala.altura.value, altAcao.value))
  })
  for (const d of ordem) usados.add(r.linhaDe(d).id) // quem espera fora da tela também não está "no ritmo"
  const mais = ordem.length - naTela.length
  const maisY = mais ? y + 4 : null
  if (mais) y += 48
  const jaVistos = [...vistos.value, ...adiados.value]
  if (jaVistos.length) {
    y += ordem.length ? 26 : 0
    rotulos.push({ texto: 'Já vistos hoje', y })
    y += 32
    for (const d of jaVistos) {
      por(d, 'visto')
      y += 34
    }
  }
  const resto = (carteira.value?.clientes ?? []).filter((c) => !usados.has(c.id))
  const bloco = (texto: string, clientes: ClienteRitmo[], modo: Modo, alto: number, futuro: boolean) => {
    if (!clientes.length) return
    y += linhas.length ? 26 : 0
    rotulos.push({ texto, y }, ...(futuro ? [{ texto: 'Próximas compras esperadas', y, dia: true }] : []))
    y += 36
    for (const cliente of clientes) {
      linhas.push({ chave: `c${cliente.id}`, cliente, decisao: null, modo, y, ve: emHoje.value })
      y += alto
    }
  }
  const fora = resto.filter((c) => c.situacao === 'parou' || c.situacao === 'caiu')
  const calmos = resto.filter((c) => c.situacao === 'no_ritmo' || c.situacao === 'voltou' || c.situacao === 'indefinido')
  const outros = resto.filter((c) => !fora.includes(c) && !calmos.includes(c))
  const semNotas = !!carteira.value?.motivo
  // os números contam a carteira toda; as linhas, os maiores
  const quantos = (lista: ClienteRitmo[], ...situacoes: SituacaoRitmo[]) => {
    const total = situacoes.reduce((t, s) => t + (carteira.value?.situacoes[s] ?? 0), 0) - (carteira.value?.clientes ?? []).filter((c) => usados.has(c.id) && situacoes.includes(c.situacao)).length
    return Math.max(total, lista.length)
  }
  const nFora = quantos(fora, 'parou', 'caiu')
  const nCalmos = quantos(calmos, 'no_ritmo', 'voltou', 'indefinido')
  const maiores = (n: number, lista: ClienteRitmo[]) => (n > lista.length ? `, os ${lista.length} maiores` : '')
  bloco(`${nFora} fora do ritmo${maiores(nFora, fora)}`, fora, 'fora', 30, false)
  bloco(`${nCalmos} ${semNotas ? plural(nCalmos, 'cliente', 'clientes') : 'no ritmo'}${maiores(nCalmos, calmos)}`, calmos, 'calmo', 22, calmos.some((c) => c.proxima))
  bloco(semNotas && !calmos.length ? `${outros.length} ${plural(outros.length, 'cliente já falou', 'clientes já falaram')}` : `${outros.length} ainda sem ritmo`, outros, 'calmo', 22, false)
  return { linhas, rotulos, fim: y, mais, maisY, calmos: nCalmos, total: carteira.value?.total ?? 0, naTela: linhas.length }
})

/** A linha do cliente aberto: seis meses, no lugar da linha em foco. As outras ficam onde estavam, apagadas. */
const linhas = computed<Linha[]>(() => {
  const lista = composicao.value.linhas
  if (emHoje.value) return lista
  const c = historia.value?.cliente ?? carteira.value?.clientes.find((x) => x.id === props.empresaId)
  if (!c) return lista
  const aberta: Linha = { chave: `c${c.id}`, cliente: c, decisao: null, modo: 'cliente', y: LINHAS_Y, ve: true }
  return [...lista.filter((l) => l.chave !== aberta.chave), aberta]
})
// a ordem no documento não muda quando a linha anda na tela: mover o elemento cortaria o movimento
const ordemFixa: string[] = []
const desenhadas = computed(() => {
  const maior = maiorCompra(carteira.value?.clientes ?? (historia.value ? [historia.value.cliente] : []))
  for (const l of linhas.value) if (!ordemFixa.includes(l.chave)) ordemFixa.push(l.chave)
  return [...linhas.value]
    .sort((a, b) => ordemFixa.indexOf(a.chave) - ordemFixa.indexOf(b.chave))
    .map((l) => {
      const detalhes = l.modo === 'foco' || l.modo === 'fila' || l.modo === 'fora' || l.modo === 'cliente'
      const grande = l.modo === 'foco' || l.modo === 'cliente'
      const passo = l.cliente.passo ?? 7
      const lista = marcas(l.cliente, {
        alcance: dias.value,
        maior: l.modo === 'cliente' ? null : maior,
        cheia: l.modo === 'cliente' ? Math.min(25, passo * 3.6) : 25 * ESCALA[l.modo],
        minimo: l.modo === 'calmo' ? 3.5 : 4,
        pxPorDia: pxPorDia.value,
        detalhes,
        futuro: grande || l.modo === 'calmo',
        bocas: grande ? 24 : undefined,
      })
      return { ...l, marcas: lista.map((m) => ({ ...m, ...estilo(l, m) })) }
    })
})

const LUZ = 'var(--luz)'
const LUA = 'var(--lua)'
const CORAL = 'var(--coral)'
/** O toque de hoje fica em cima da costura; o resto, no dia dele. */
const onde = (m: Marca): Posicao => (m.tipo === 'toque' && m.dia === 0 ? [S, 0] : X.value(Math.min(m.dia, dias.value)))
function estilo(l: Linha, m: Marca) {
  const calmo = l.modo === 'calmo'
  const grande = l.modo === 'foco' || l.modo === 'cliente'
  const [cqw, px] = onde(m)
  const alto = m.tipo === 'resposta' ? 0.65 : 1
  // com compras, a boca fica em cima da linha, no dia em que ele falou
  const meio = MEIO[l.modo] - (m.tipo === 'resposta' && l.cliente.compras.length ? 34 : 0)
  const anel = { menor: `2px solid ${CORAL}`, falta: `2px solid ${CORAL}`, silencio: `2px solid ${LUA}`, proxima: `${grande ? 2.5 : 1.5}px solid var(--tinta)` }[m.tipo as string]
  return {
    x: css([cqw, px], m.d),
    y: `${(meio - (m.d * alto) / 2).toFixed(1)}px`,
    fundo: m.tipo === 'compra' ? (calmo ? LUA : LUZ) : m.tipo === 'toque' ? CORAL : 'transparent',
    borda: anel ?? '0 solid transparent',
    espera: entrando.value ? `${Math.max(0, Math.round(((cqw / 100) * largura.value + px - 250) * 1.2 + l.y * 0.1))}ms` : '0ms',
    dica: grande ? dicaDe(l.cliente, m) : undefined,
  }
}
function dicaDe(c: ClienteRitmo, m: Marca): string {
  const quando = diaPorExtenso(hoje.value, m.dia)
  if (m.tipo === 'compra') return `${reais(c.compras.find(([d]) => d === m.dia)?.[1] ?? 0)}, ${quando}`
  if (m.tipo === 'falta' || m.tipo === 'silencio') return `Faltou uma compra perto de ${quando}`
  if (m.tipo === 'proxima') return `Deve comprar ${quando}`
  if (m.tipo === 'toque') return `Toque, ${quando}`
  if (m.tipo === 'resposta') return `Nota ${c.respostas.find(([d]) => d === m.dia)?.[1]}, ${quando}`
  return ''
}

// ---- a bolinha em cima da costura, nas linhas que não estão em foco ----
function naCostura(l: Linha) {
  if (l.modo === 'fila') return { d: 30, cheia: true }
  if (l.modo === 'fora') return { d: 16, cheia: false }
  if (l.modo !== 'visto') return null
  const dado = !!l.decisao && dados.value.some((d) => d.id === l.decisao!.id)
  return { d: dado ? 20 : 16, cheia: dado }
}
const adiada = (d: Decisao | null) => !!d && adiados.value.some((x) => x.id === d.id)

function abrirLinha(l: Linha) {
  if (l.modo === 'fila' && l.decisao) return abrirToque(l.decisao)
  if (l.cliente.id > 0 && sessao.pode('contatos.ver')) void router.push(`/contatos/empresas/${l.cliente.id}`)
}
const temTela = (l: Linha) => l.modo === 'fila' || (l.cliente.id > 0 && sessao.pode('contatos.ver'))
function abrirToque(d: Decisao) {
  r.abrir(d.id)
  void nextTick(() => palco.value?.querySelector<HTMLElement>('[data-dar-toque]')?.focus({ preventScroll: true }))
}

// ---- o toque da vez (na fila) ou o do cliente aberto ----
const contatoId = ref<number | null>(null)
const doCliente = computed(() => {
  const h = historia.value
  if (!h) return null
  return h.decisao ?? h.prontos.find((p) => p.contato?.id === contatoId.value) ?? h.prontos[0] ?? null
})
const toque = computed(() => (emHoje.value ? vez.value : doCliente.value))
const fala = computed(() => (emHoje.value && vez.value ? porque(vez.value, hoje.value) : null))
const letra = computed(() => letraDaFala(fala.value?.texto ?? ''))
const quemDoUltimo = ref<QuemFala>({ nome: '', eu: false })
const focar = ref(false)

async function dar(corpo: AceitarDecisao, quem: QuemFala) {
  const t = toque.value
  if (!t) return
  focar.value = !!palco.value?.querySelector('[data-dar-toque]:focus-visible')
  quemDoUltimo.value = quem
  const propria = t.id === null && props.empresaId !== null && t.contato ? { empresaId: props.empresaId, contatoId: t.contato.id } : undefined
  await r.dar(t, corpo, propria)
  await seguir()
}
/** Pelo teclado, o foco segue para o próximo toque (AcaoToque) ou, sem mais nenhum, para o que acabou de acontecer. */
async function seguir() {
  if (!focar.value) return
  await nextTick()
  if (!toque.value) recadoEl.value?.focus({ preventScroll: true })
}
async function recusar(motivo: MotivoRecusa) {
  if (!toque.value?.id) return
  focar.value = true // a escolha do motivo some junto com o cliente
  await r.recusar(toque.value as Decisao, motivo)
  await seguir()
}
function adiar(d: Decisao) {
  focar.value = !!palco.value?.querySelector('[data-adiar]:focus-visible')
  r.adiar(d)
  void seguir()
}
async function desfazer() {
  try {
    await r.desfazer()
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
    ultimo.value = null
  }
}

// ---- o que a tela diz ----
const somaDaFila = computed(() => {
  const vistosNaSoma = new Set<number>()
  return fila.value.reduce((t, d) => {
    const c = r.linhaDe(d)
    if (vistosNaSoma.has(c.id)) return t
    vistosNaSoma.add(c.id)
    return t + (c.por_mes ?? 0)
  }, 0)
})
const distintos = computed(() => new Set(fila.value.map((d) => r.linhaDe(d).id)).size)
const semNada = computed(() => pronto.value && !carteira.value?.total && !fila.value.length && !vistos.value.length && sessao.pode('contatos.ver'))
const titulo = computed(() => {
  if (emHoje.value) {
    return pronto.value ? tituloDeHoje({ fila: distintos.value, valor: somaDaFila.value, dados: dados.value.length, adiados: adiados.value.length, calmos: composicao.value.calmos, semNada: semNada.value }) : null
  }
  if (naoExiste.value) return { antes: 'Não achei', depois: 'esse cliente.', fato: '', recado: '' }
  return historia.value ? { ...tituloDoCliente(historia.value), recado: '' } : null
})
const letraTitulo = computed(() => (titulo.value ? letraDoTitulo(titulo.value.antes, titulo.value.depois, S) : ''))
/** O que acabou de acontecer (aqui ou com este cliente) fica no lugar do recado, com o "Desfazer". */
const acabou = computed(() => {
  const u = ultimo.value
  if (!u || (!emHoje.value && u.decisao.empresa?.id !== props.empresaId)) return null
  return { texto: u.tipo === 'adiado' ? `${nomeDe(u.decisao)} fica para amanhã.` : recado(u.decisao, quemDoUltimo.value, hoje.value), abrir: paraAbrir(u.decisao, quemDoUltimo.value, hoje.value) }
})
const meses = computed(() => mesesNaLinha(hoje.value, dias.value, emHoje.value ? 45 : 60))

// ---- quem cuida ----
const cuida = computed({
  get: () => historia.value?.cliente.responsavel?.id ?? 0,
  set: async (id: number) => {
    if (props.empresaId === null || !id) return
    try {
      await empresasApi.atualizar(props.empresaId, { responsavel_id: id })
      await r.lerCliente(props.empresaId)
    } catch (e) {
      avisar.erro(mensagemDoErro(e))
    }
  },
})
const opcoesCuida = computed(() => {
  const lista = equipe.value.map((p) => ({ valor: p.id, rotulo: primeiroNome(p.nome) }))
  return historia.value?.cliente.responsavel ? lista : [{ valor: 0, rotulo: 'ninguém' }, ...lista]
})

// ---- medidas ----
const palco = ref<HTMLElement | null>(null)
const recadoEl = ref<HTMLElement | null>(null)
const altHistoria = usarAltura()
const altFicha = usarAltura()
const fichaY = computed(() => LINHAS_Y + TEXTO + (toque.value ? altAcao.value + 44 : 0))
const altura = computed(() => {
  if (emHoje.value) return composicao.value.fim + (composicao.value.total > composicao.value.naTela ? 140 : 100)
  return Math.max(640, LINHAS_Y + 142 + altHistoria.altura.value + 90, fichaY.value + altFicha.altura.value + 90)
})

// ---- o que é cada bolinha, ao passar o mouse ----
const aponta = ref<{ x: string; y: number; texto: string } | null>(null)
function apontar(e: PointerEvent) {
  const el = (e.target as HTMLElement).closest<HTMLElement>('[data-dica]')
  const linha = el && desenhadas.value.find((l) => l.chave === el.dataset.linha)
  const m = linha?.marcas.find((x) => x.chave === el!.dataset.marca)
  aponta.value = m?.dica && m.op > 0 ? { x: css(onde(m)), y: linha!.y + MEIO[linha!.modo] + (m.tipo === 'resposta' ? -34 : 0), texto: m.dica } : null
}
</script>

<template>
  <div
    ref="palco"
    class="palco"
    :style="{ '--s': `${S}cqw`, '--bola-topo': `${LINHAS_Y - 2}px`, '--texto-topo': `${LINHAS_Y + TEXTO}px`, zoom: escala, height: `${altura}px`, minHeight: `calc(${100 / escala}dvh - 84px)` }"
    :aria-busy="!titulo"
    :data-palco="lugar"
    @pointerover="apontar"
    @pointerleave="aponta = null"
  >
    <template v-if="titulo">
      <h1 class="whitespace-nowrap font-semibold leading-[1.12] tracking-[-0.045em]" :style="{ fontSize: letraTitulo }" data-titulo>
        <span class="absolute right-[calc(100cqw-var(--s)+13px)] top-3.5 text-[var(--luz)]">{{ titulo.antes }}{{ ' ' }}</span>
        <span class="absolute left-[calc(var(--s)+13px)] top-3.5">{{ titulo.depois }}</span>
      </h1>
      <p class="absolute right-[calc(100cqw-var(--s)+16px)] top-[82px] whitespace-nowrap text-[clamp(15px,1.32cqw,22px)] leading-[26px] text-[var(--lua)]" data-fato>{{ titulo.fato }}</p>
      <div ref="recadoEl" role="status" tabindex="-1" class="absolute left-[calc(var(--s)+16px)] right-12 top-[82px] z-[4] text-[clamp(15px,1.32cqw,22px)] leading-[26px] text-[var(--sombra)]" data-recado>
        <template v-if="acabou">
          {{ acabou.texto }}
          <LinkAbrir v-if="acabou.abrir" :abrir="acabou.abrir" class="palavra" />{{ ' ' }}
          <button v-if="podeDesfazer" type="button" class="palavra text-[var(--tinta)]" data-desfazer @click="desfazer">Desfazer</button>
        </template>
        <template v-else-if="historia && !emHoje">
          Quem cuida é <span class="whitespace-nowrap"><Palavra v-model="cuida" rotulo="Quem cuida deste cliente" :opcoes="opcoesCuida" :desabilitado="!sessao.pode('contatos.editar')" />.</span>
        </template>
        <template v-else>{{ titulo.recado }}</template>
      </div>
    </template>

    <template v-if="desenhadas.some((l) => l.ve)">
      <span
        v-for="m in meses"
        :key="`${lugar}-${m.nome}`"
        aria-hidden="true"
        class="surge absolute top-36 text-[13px] leading-[18px]"
        :class="m.dia < 0 ? 'text-[var(--sombra)]' : 'text-[var(--lua)]'"
        :style="{ left: css(X(m.dia)) }"
      >{{ m.nome }}</span>
    </template>

    <!-- por quê: as palavras do cliente ou o que as compras mostram -->
    <figure v-if="fala && vez" :key="`f${vez.id}`" :ref="altFala.medir" class="chega absolute z-[2] w-[min(560px,46cqw)] text-right text-[var(--luz)] right-[calc(100cqw-var(--s)+36px)] top-[var(--texto-topo)]" data-fala>
      <blockquote class="fala text-balance tracking-[-0.02em]" :style="{ fontSize: `${letra.fonte}px`, lineHeight: `${letra.linha}px`, WebkitLineClamp: letra.linhas }">{{ fala.texto }}</blockquote>
      <figcaption class="mt-3.5 flex items-center justify-end gap-3 text-[15px] leading-[22px] text-[var(--lua)]">{{ fala.quem }}<BocaNota v-if="fala.nota !== null" :nota="fala.nota" /></figcaption>
    </figure>

    <AcaoToque
      v-if="toque"
      :key="toque.id ?? `novo-${empresaId}`"
      :toque="toque"
      :outros="emHoje ? undefined : historia?.prontos"
      :equipe="equipe"
      :batendo="batendo !== null"
      :sem-adiar="!emHoje"
      :espera="!emHoje"
      :focar="focar"
      :dar-toque="dar"
      :recusar-toque="toque.id === null ? undefined : recusar"
      @adiar="adiar(toque as Decisao)"
      @contato="(i: number) => (contatoId = i)"
      @altura="(px: number) => (altAcao = px)"
    />

    <!-- as linhas: a mesma, em todos os lugares -->
    <div
      v-for="l in desenhadas"
      :key="l.chave"
      class="linha anda absolute inset-x-0 top-0 z-[1] h-0"
      :class="[`modo-${l.modo}`, l.ve ? '' : 'pointer-events-none']"
      :style="{ transform: `translateY(${l.y}px)`, opacity: l.ve ? 1 : 0 }"
      :inert="!l.ve"
      :data-linha-cliente="l.cliente.nome"
    >
      <component
        :is="temTela(l) ? 'button' : 'div'"
        v-if="l.modo !== 'cliente'"
        v-bind="temTela(l) ? { type: 'button' } : {}"
        class="nome absolute left-12"
        :title="l.cliente.nome"
        @click="abrirLinha(l)"
      >
        <span class="nome-texto anda block">{{ l.cliente.nome }}</span>
        <template v-if="l.modo === 'foco'">
          <span v-for="t in quemE(l.cliente)" :key="t" class="block text-sm leading-[21px] text-[var(--lua)]">{{ t }}</span>
          <span v-if="temTela(l)" class="palavra na-noite mt-2 inline-block text-sm leading-[21px] text-[var(--luz)] decoration-2">Ver seis meses</span>
        </template>
        <span v-else-if="l.modo === 'fila' && l.decisao" class="block text-sm leading-[21px] text-[var(--lua)]">{{ sinal(l.decisao) }}</span>
        <span class="sr-only">. {{ descreverLinha(l.cliente, hoje) }}</span>
      </component>

      <template v-for="m in l.marcas" :key="m.chave">
        <svg
          v-if="m.tipo === 'resposta'"
          class="anda surge absolute left-0 top-0 overflow-visible"
          aria-hidden="true"
          :width="m.d"
          :height="m.d * 0.65"
          :viewBox="`${-m.d / 2} ${-m.d * 0.325} ${m.d} ${m.d * 0.65}`"
          :style="{ transform: `translate(${m.x}, ${m.y})`, opacity: m.op, animationDelay: m.espera }"
          :data-dica="m.dica || undefined"
          :data-linha="l.chave"
          :data-marca="m.chave"
        ><path :d="m.boca" fill="none" stroke="var(--luz)" :stroke-width="m.d > 18 ? 3.4 : 2.4" stroke-linecap="round" /></svg>
        <i
          v-else
          class="anda surge absolute left-0 top-0 box-border rounded-full"
          :class="m.dica ? 'aponta' : ''"
          aria-hidden="true"
          :style="{ transform: `translate(${m.x}, ${m.y})`, width: `${m.d.toFixed(1)}px`, height: `${m.d.toFixed(1)}px`, background: m.fundo, border: m.borda, opacity: m.op, animationDelay: m.espera }"
          :data-tipo="m.tipo"
          :data-dica="m.dica || undefined"
          :data-linha="l.chave"
          :data-marca="m.chave"
        />
      </template>
      <i
        aria-hidden="true"
        class="anda absolute left-0 top-0 box-border rounded-full"
        :style="{ transform: `translate(${css([S, 0], naCostura(l)?.d ?? 0)}, ${MEIO[l.modo] - (naCostura(l)?.d ?? 0) / 2}px)`, width: `${naCostura(l)?.d ?? 0}px`, height: `${naCostura(l)?.d ?? 0}px`, background: naCostura(l)?.cheia ? CORAL : 'transparent', border: naCostura(l)?.cheia === false ? `2.5px solid ${l.modo === 'fora' ? CORAL : 'var(--meio)'}` : '0 solid transparent' }"
      />

      <button v-if="l.modo === 'fila' && l.decisao" type="button" class="absolute left-[calc(var(--s)-22px)] right-12 top-1.5 min-h-11 pl-[58px] text-[17px] leading-6" @click="abrirToque(l.decisao)">{{ proposta(l.decisao) }}</button>
      <button v-else-if="l.modo === 'visto' && adiada(l.decisao)" type="button" class="absolute left-[calc(var(--s)+36px)] right-12 -top-1.5 min-h-11 text-[15px] leading-6 text-[var(--sombra)]" @click="abrirToque(l.decisao!)">Volto a lembrar amanhã. <span class="palavra text-[var(--tinta)] decoration-2">Ver agora</span></button>
      <p v-else-if="l.modo === 'visto' && l.decisao" class="absolute left-[calc(var(--s)+36px)] right-12 top-1 truncate text-[15px] leading-6 text-[var(--sombra)]">{{ comoFicou(l.decisao, hoje, false) }}</p>
      <p v-else-if="l.modo === 'fora'" class="absolute left-[calc(var(--s)+36px)] right-12 top-0.5 text-[15px] leading-6 text-[var(--sombra)]">{{ l.cliente.situacao === 'parou' ? `Última compra ${noDia(hoje, l.cliente.compras[0]?.[0] ?? 0)}` : 'Está comprando menos' }}</p>
      <p v-else-if="l.modo === 'calmo' && l.cliente.proxima" class="espera absolute right-12 top-0.5 text-[13.5px] leading-[18px] text-[var(--sombra)]">{{ daquiA(hoje, l.cliente.proxima) }}</p>
    </div>

    <template v-if="emHoje && pronto">
      <p v-for="t in composicao.rotulos" :key="`${t.texto.replace(/\d+/, '')}`" class="anda absolute top-0 z-[1] leading-[22px]" :class="t.dia ? 'left-[calc(var(--s)+36px)] text-[15px] text-[var(--sombra)]' : 'left-12 font-semibold text-[var(--luz)]'" :style="{ transform: `translateY(${t.y}px)` }">{{ t.texto }}</p>
      <RouterLink v-if="composicao.total > composicao.naTela && sessao.pode('contatos.ver')" to="/contatos?aba=empresas" class="palavra na-noite absolute left-12 z-[2] flex min-h-11 items-center text-[15px] decoration-2 text-[var(--luz)]" :style="{ top: `${composicao.fim + 6}px` }">Ver os {{ composicao.total }} clientes</RouterLink>
      <button v-if="composicao.maisY !== null" type="button" class="palavra absolute left-[calc(var(--s)+36px)] z-[2] min-h-11 text-[17px]" :style="{ top: `${composicao.maisY}px` }" @click="filaToda = true">Mais {{ composicao.mais }} {{ plural(composicao.mais, 'espera', 'esperam') }}</button>
    </template>

    <template v-if="historia && !emHoje">
      <HistoriaLista :ref="(c) => altHistoria.medir((c as { $el?: Element } | null)?.$el ?? null)" class="chega absolute left-12 right-[calc(100cqw-var(--s)+36px)] z-[1]" :style="{ top: `${LINHAS_Y + 142}px`, animationDelay: '.28s' }" :historia="historia" />
      <div :ref="altFicha.medir" class="anda absolute left-[calc(var(--s)+36px)] right-12 z-[1]" :style="{ top: `${fichaY}px` }">
        <FichaCliente class="chega" style="animation-delay: .28s" :historia="historia" @mudou="lerCliente" />
      </div>
    </template>

    <p v-if="aponta" class="pointer-events-none absolute z-20 -translate-x-1/2 -translate-y-[calc(100%+20px)] whitespace-nowrap rounded-full bg-[var(--luz)] px-3.5 py-1.5 text-sm font-semibold leading-5 text-[var(--tinta)] shadow-[0_0_0_4px_var(--noite)]" :style="{ left: aponta.x, top: `${aponta.y}px` }">{{ aponta.texto }}</p>

    <div v-if="(emHoje && erro && !pronto) || erroCliente" class="absolute left-[calc(var(--s)+36px)] right-12 top-[178px] text-[17px]" role="alert">
      {{ erroCliente ?? erro }} <button type="button" class="palavra min-h-11" @click="emHoje ? r.carregar() : lerCliente()">Tentar de novo</button>
    </div>
    <div v-if="emHoje && semNada" class="absolute left-[calc(var(--s)+16px)] top-[178px] flex flex-col items-start gap-3 text-[22px]">
      <RouterLink v-if="sessao.admin" to="/integracoes" class="palavra">Ligar as minhas vendas</RouterLink>
      <RouterLink v-if="sessao.pode('importacao.usar')" to="/contatos/importar" class="palavra">Trazer uma planilha</RouterLink>
    </div>

    <ul v-if="emHoje && carteira?.clientes.length" class="absolute bottom-[34px] left-12 flex items-center gap-7 whitespace-nowrap text-sm leading-5 text-[var(--lua)]" aria-label="O que é cada sinal">
      <template v-if="carteira.motivo !== 'sem_notas'">
        <li class="flex items-center gap-[9px]"><i aria-hidden="true" class="size-[11px] rounded-full bg-[var(--luz)]" />compra</li>
        <li class="flex items-center gap-[9px]"><i aria-hidden="true" class="box-border size-3.5 rounded-full border-2 border-[var(--coral)]" />compra que faltou ou veio menor</li>
      </template>
      <li class="flex items-center gap-[9px]"><i aria-hidden="true" class="size-3.5 rounded-full bg-[var(--coral)]" />toque</li>
      <li class="flex items-center gap-[9px]"><BocaNota :nota="9.4" :largura="24" :traco="3.4" />o que disseram</li>
    </ul>
    <p v-if="emHoje && pronto && sessao.conta?.demonstracao" class="absolute bottom-[34px] left-[calc(var(--s)+36px)] right-12 text-sm leading-5 text-[var(--sombra)]">Demonstração: empresa inventada, nada sai de verdade.</p>
    <p v-else-if="emHoje && carteira?.motivo === 'notas_paradas' && carteira.notas_ate" class="absolute bottom-[34px] left-[calc(var(--s)+36px)] right-12 text-sm leading-5 text-[var(--sombra)]">
      A última nota fiscal que li é de {{ diaPorExtenso(hoje, Math.round((Date.parse(hoje) - Date.parse(carteira.notas_ate)) / 86_400_000)) }}. <RouterLink v-if="sessao.admin" to="/integracoes" class="palavra text-[var(--tinta)] decoration-2">Conferir a integração</RouterLink>
    </p>
  </div>
</template>

<style scoped>
.nome { width: 214px; color: var(--luz); }
.nome-texto { font-size: 13.5px; line-height: 1.22; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.modo-foco .nome { top: 44px; }
.modo-foco .nome-texto { margin-bottom: 8px; font-size: 23px; font-weight: 700; letter-spacing: -0.02em; white-space: normal; }
.modo-fila .nome { top: 7px; }
.modo-fila .nome-texto { font-size: 16px; font-weight: 600; }
.modo-visto .nome { top: 7px; }
.modo-visto .nome-texto { font-size: 15px; font-weight: 600; }
.modo-fora .nome { top: 4px; }
.modo-fora .nome-texto { font-size: 15px; font-weight: 600; }
.modo-calmo .nome { top: 0; left: 0; width: calc(var(--s) - 40px); height: 22px; padding: 2px 0 0 48px; color: var(--lua); }
.modo-calmo .nome-texto { width: 214px; }
.modo-calmo .nome:hover { color: var(--luz); }
.modo-calmo:hover [data-tipo='compra'] { background: var(--luz) !important; }
.espera { opacity: 0; transition: opacity 0.2s ease; }
.modo-calmo:hover .espera, .modo-calmo:focus-within .espera { opacity: 1; }
.linha i { pointer-events: none; }
.linha i.aponta { pointer-events: auto; }
.linha i.aponta::after { content: ''; position: absolute; inset: -9px -3px; }
.fala { display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; }
</style>
