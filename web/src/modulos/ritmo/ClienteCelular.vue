<script setup lang="ts">
// A linha do cliente no celular: seis meses em pé, como uma conversa. A tela abre no hoje; para cima, o que já aconteceu, com
// cada compra no seu dia; para baixo, o toque, a próxima compra e com quem falar.
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, empresasApi, mensagemDoErro, type AceitarDecisao, type Decisao, type MotivoRecusa } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import { primeiroNome } from '@/modulos/decisoes/logica'
import AcaoToque from './AcaoToque.vue'
import BocaNota from './BocaNota.vue'
import FichaCliente from './FichaCliente.vue'
import LinkAbrir from './LinkAbrir.vue'
import MenuPolegar from './MenuPolegar.vue'
import Palavra from './Palavra.vue'
import { mesesNaLinha, paraAbrir, recado, tituloDoCliente, type QuemFala } from './frases'
import { eventos, type Evento } from './historia'
import { faltas, proximas, tamanho, veioMenor } from './tempo'
import { usarRitmo } from './usarRitmo'

const props = defineProps<{ empresaId: number | null }>()
const sessao = useSessaoStore()
const router = useRouter()
const r = usarRitmo()
const { historias, equipe, batendo, ultimo, podeDesfazer } = r
const historia = computed(() => (props.empresaId === null ? null : (historias.value[props.empresaId] ?? null)))
const titulo = computed(() => (historia.value ? tituloDoCliente(historia.value) : null))
const erro = ref<string | null>(null)

const costura = ref<HTMLElement | null>(null)
async function ler() {
  if (props.empresaId === null) return
  erro.value = null
  try {
    const h = await r.lerCliente(props.empresaId)
    document.title = `${h.cliente.nome} · Toqqi`
  } catch (e) {
    erro.value = e instanceof ApiError && e.status === 404 ? 'Não achei esse cliente.' : mensagemDoErro(e)
  }
}
async function irParaHoje() {
  await nextTick()
  const y = (costura.value?.getBoundingClientRect().top ?? 0) + window.scrollY - window.innerHeight * 0.48
  if (y > 0) window.scrollTo({ top: y })
}
onMounted(async () => {
  if (historia.value) void irParaHoje()
  await ler()
  await irParaHoje()
  if (!r.pronto.value) void r.carregar()
})

// ---- os seis meses em trechos: cada um começa num acontecimento e vai até o seguinte ----
const PX_DIA = 5.2
interface Ponto { chave: string; topo: number; d: number; fundo: string; borda: string }
interface Trecho { chave: string; dias: number; evento: Evento | null; pontos: Ponto[]; meses: { nome: string; topo: number }[] }
const trechos = computed<Trecho[]>(() => {
  const h = historia.value
  if (!h) return []
  const c = h.cliente
  const lista = eventos(h).reverse()
  const comeco = Math.min(h.dias, Math.max(c.compras.at(-1)?.[0] ?? 0, 30))
  const cortes: { dia: number; evento: Evento | null }[] = lista.map((e) => ({ dia: e.dia, evento: e }))
  if (!cortes.length || cortes[0]!.dia < comeco) cortes.unshift({ dia: comeco, evento: null })
  const normal = c.por_compra ?? 0
  const cheia = Math.min(24, Math.max(6, (c.passo ?? 7) * PX_DIA * 0.95))
  const vazias = faltas(c, Math.ceil((cheia + 4) / PX_DIA))
  const meses = mesesNaLinha(h.hoje, h.dias, 0)
  return cortes.map(({ dia: de, evento }, i) => {
    const ate = cortes[i + 1]?.dia ?? 0
    const dias = Math.max(0, Math.min(de, h.dias) - ate)
    const dentro = (dia: number) => (i === cortes.length - 1 ? dia <= de && dia >= 0 : dia <= de && dia > ate)
    const topo = (dia: number) => (dias ? (100 * (Math.min(de, h.dias) - dia)) / dias : 0)
    const pontos: Ponto[] = []
    for (const [dia, valor] of c.compras) {
      if (!dentro(dia)) continue
      if (veioMenor(c, dia, valor)) pontos.push({ chave: `m${dia}`, topo: topo(dia), d: cheia + 6, fundo: 'transparent', borda: '2px solid var(--coral)' })
      pontos.push({ chave: `c${dia}`, topo: topo(dia), d: tamanho(valor, normal, cheia, 6), fundo: 'var(--luz)', borda: '0' })
    }
    for (const f of vazias) if (dentro(f.dia)) pontos.push({ chave: `f${f.dia}`, topo: topo(f.dia), d: cheia + 3, fundo: 'transparent', borda: `2px solid var(${f.agora ? '--coral' : '--lua'})` })
    if (evento?.toque) pontos.push({ chave: 'toque', topo: 0, d: 26, fundo: 'var(--coral)', borda: '0' })
    return { chave: evento?.chave ?? `inicio${de}`, dias, evento, pontos, meses: meses.filter((m) => dentro(m.dia)).map((m) => ({ nome: m.nome.slice(0, 3), topo: topo(m.dia) })) }
  })
})
const aneis = computed(() => {
  const c = historia.value?.cliente
  if (!c) return []
  return proximas(c, 3).map((dia, k) => ({ y: 76 - dia * PX_DIA, d: Math.min(24, (c.passo ?? 7) * PX_DIA * 0.95), op: 1 - k * 0.4 })).filter((a) => a.y <= 124)
})

// ---- o toque ----
const contatoId = ref<number | null>(null)
const toque = computed(() => {
  const h = historia.value
  return h ? (h.decisao ?? h.prontos.find((p) => p.contato?.id === contatoId.value) ?? h.prontos[0] ?? null) : null
})
const quemDoUltimo = ref<QuemFala>({ nome: '', eu: false })
async function dar(corpo: AceitarDecisao, quem: QuemFala) {
  const t = toque.value
  if (!t || props.empresaId === null) return
  quemDoUltimo.value = quem
  await r.dar(t, corpo, t.id === null && t.contato ? { empresaId: props.empresaId, contatoId: t.contato.id } : undefined)
}
async function recusar(motivo: MotivoRecusa) {
  if (toque.value?.id) await r.recusar(toque.value as Decisao, motivo)
}
async function desfazer() {
  try {
    await r.desfazer()
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
    ultimo.value = null
  }
}
const aviso = computed(() => {
  const u = ultimo.value
  if (!u || u.decisao.empresa?.id !== props.empresaId) return null
  const hoje = historia.value?.hoje ?? ''
  return { texto: recado(u.decisao, quemDoUltimo.value, hoje), abrir: paraAbrir(u.decisao, quemDoUltimo.value, hoje) }
})
const tocouHoje = computed(() => historia.value?.cliente.marcado === 0 || historia.value?.cliente.toques[0] === 0)

const cuida = computed({
  get: () => historia.value?.cliente.responsavel?.id ?? 0,
  set: async (id: number) => {
    if (props.empresaId === null || !id) return
    try {
      await empresasApi.atualizar(props.empresaId, { responsavel_id: id })
      await ler()
    } catch (e) {
      avisar.erro(mensagemDoErro(e))
    }
  },
})
const opcoesCuida = computed(() => {
  const lista = equipe.value.map((p) => ({ valor: p.id, rotulo: primeiroNome(p.nome) }))
  return historia.value?.cliente.responsavel ? lista : [{ valor: 0, rotulo: 'ninguém' }, ...lista]
})
const voltar = () => (window.history.state?.back ? router.back() : router.push('/inicio'))
</script>

<template>
  <div class="palco min-h-svh pb-32" data-cliente-celular>
    <header class="sticky top-0 z-20 flex h-[60px] items-center gap-1 bg-[var(--noite)] pl-2 pr-6 text-[var(--luz)]">
      <button type="button" class="flex size-11 shrink-0 items-center justify-center" aria-label="Voltar" @click="voltar">
        <svg aria-hidden="true" width="22" height="22" viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M13.5 4.5L7 11l6.5 6.5" /></svg>
      </button>
      <h1 class="truncate text-[21px] font-bold tracking-[-0.02em]" data-titulo>{{ titulo?.antes }}</h1>
    </header>

    <section class="bg-[var(--noite)] text-[var(--luz)]" aria-label="O que aconteceu">
      <ol v-if="historia" class="pt-4">
        <li v-for="t in trechos" :key="t.chave" class="relative" :style="{ minHeight: `${Math.max(t.evento ? 60 : 0, t.dias * PX_DIA)}px` }">
          <div v-if="t.evento" class="w-[calc(100cqw-116px)] pb-6 pl-6">
            <BocaNota v-if="t.evento.nota !== null" :nota="t.evento.nota" :largura="38" :traco="4.4" class="mb-1.5" />
            <p class="text-pretty text-[18px] leading-[25px] tracking-[-0.01em]">{{ t.evento.texto }}</p>
            <p class="mt-1 text-[13.5px] leading-[19px] text-[var(--lua)]">{{ t.evento.quem }}</p>
          </div>
          <i v-for="p in t.pontos" :key="p.chave" aria-hidden="true" class="absolute box-border -translate-y-1/2 rounded-full" :style="{ top: `${p.topo}%`, right: `${74 - p.d / 2}px`, width: `${p.d}px`, height: `${p.d}px`, background: p.fundo, border: p.borda }" />
          <span v-for="m in t.meses" :key="m.nome" aria-hidden="true" class="absolute right-4 -translate-y-1/2 text-[13px] text-[var(--lua)]" :style="{ top: `${m.topo}%` }">{{ m.nome }}</span>
        </li>
      </ol>
      <p v-if="titulo" class="w-[calc(100cqw-140px)] pb-7 pl-6 pt-7 text-[15px] leading-[22px] text-[var(--lua)]" data-fato>{{ titulo.fato }}</p>
    </section>

    <section ref="costura" class="relative" :style="{ '--s': '0px' }" aria-label="O que vem">
      <i v-for="(a, k) in aneis" :key="k" aria-hidden="true" class="absolute box-border rounded-full border-[2.5px] border-[var(--tinta)]" :style="{ top: `${a.y - a.d / 2}px`, right: `${74 - a.d / 2}px`, width: `${a.d}px`, height: `${a.d}px`, opacity: a.op }" />
      <i v-if="tocouHoje && !toque" aria-hidden="true" class="absolute right-[61px] top-[-13px] size-[26px] rounded-full bg-[var(--coral)]" />
      <div v-if="titulo && !toque" class="pl-6 pr-28 pt-7">
        <p class="text-[28px] font-semibold leading-8 tracking-[-0.035em]" data-situacao>{{ titulo.depois[0]!.toUpperCase() + titulo.depois.slice(1) }}</p>
        <div v-if="aviso" class="mt-2 text-base leading-6 text-[var(--sombra)]" role="status" data-aviso-toque>
          {{ aviso.texto }}
          <LinkAbrir v-if="aviso.abrir" :abrir="aviso.abrir" class="palavra" />{{ ' ' }}
          <button v-if="podeDesfazer" type="button" class="palavra text-[var(--tinta)]" data-desfazer @click="desfazer">Desfazer</button>
        </div>
      </div>
      <AcaoToque
        v-if="toque"
        :key="toque.id ?? `novo-${empresaId}`"
        celular
        no-fluxo
        sem-adiar
        :toque="toque"
        :outros="historia?.prontos"
        :equipe="equipe"
        :batendo="batendo !== null"
        :dar-toque="dar"
        :recusar-toque="toque.id === null ? undefined : recusar"
        @contato="(i: number) => (contatoId = i)"
      />
      <div v-if="historia" class="px-6 pt-8">
        <p class="mb-6 text-lg">Quem cuida é <span class="whitespace-nowrap"><Palavra v-model="cuida" rotulo="Quem cuida deste cliente" :opcoes="opcoesCuida" :desabilitado="!sessao.pode('contatos.editar')" />.</span></p>
        <FichaCliente :historia="historia" @mudou="ler" />
      </div>
      <p v-if="erro" role="alert" class="px-6 pt-8 text-lg">{{ erro }} <button type="button" class="palavra min-h-11" @click="ler">Tentar de novo</button></p>
    </section>

    <MenuPolegar />
  </div>
</template>
