<script setup lang="ts">
// Início, "Agir" (22/12/2026, "dá pra ser muito melhor"): uma decisão por vez, em foco. Em cima, quantas são e quanto
// valem; a fila; o caso e a decisão (DecisaoFoco). Aceitou, vem a próxima; acabou, "Por hoje é isso.". Embaixo, como
// anda o negócio em até três gráficos. O painel com tudo fica em Entender › Painel. Quem não aceita decisões vê só os
// primeiros passos e os gráficos. Sem nenhuma resposta e sem decisão, quem cuida é o "Comece por aqui" do painel.
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowRight, Check } from 'lucide-vue-next'
import { decisoesApi, mensagemDoErro, painelApi, type Decisao, type Painel } from '@/api'
import { avisar } from '@/composables/avisos'
import { usarCiclo } from '@/composables/ciclo'
import { usarDecisoes } from '@/composables/decisoes'
import { useSessaoStore } from '@/stores/sessao'
import { moedaInteira, plural } from '@/utils/formatos'
import { intervaloDoPeriodo } from '@/utils/periodo'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import Carregando from '@/components/ui/Carregando.vue'
import Interruptor from '@/components/ui/Interruptor.vue'
import DecisaoFoco from '@/modulos/decisoes/DecisaoFoco.vue'
import { situacaoTexto } from '@/modulos/decisoes/logica'
import PrimeirosPassos from '@/modulos/painel/PrimeirosPassos.vue'
import { montarPassos, mostrarPassos, ocultarPassos, passosOcultos } from '@/modulos/painel/logica'
import PulsoNegocio from './PulsoNegocio.vue'
import { semRespostas } from './logica'

const props = defineProps<{ sempreCompleto: boolean }>()
const emit = defineEmits<{ 'update:sempreCompleto': [valor: boolean]; semRespostas: [] }>()

const sessao = useSessaoStore()
const primeiroNome = computed(() => sessao.usuario?.nome?.split(' ')[0] ?? '')
const { resumo, atualizar } = usarDecisoes()
const { ciclo, atualizar: atualizarCiclo } = usarCiclo()

// ── A fila do dia: as que chegaram enquanto a tela está aberta, na ordem; as tomadas continuam à vista ──
const vistas = ref<Decisao[]>([])
const adiadas = ref(new Set<number>())
const selecionada = ref<number | null>(null)
const pronto = ref(false)

function juntar() {
  const novas = resumo.value?.proximas ?? []
  const ids = new Set(vistas.value.map((d) => d.id))
  vistas.value = [...vistas.value.map((d) => (d.situacao === 'pendente' ? (novas.find((n) => n.id === d.id) ?? d) : d)), ...novas.filter((n) => !ids.has(n.id))]
}
async function reler() {
  await atualizar(true)
  juntar()
}
const esperando = computed(() => vistas.value.filter((d) => d.situacao === 'pendente' && !adiadas.value.has(d.id)))
const atual = computed(() => esperando.value.find((d) => d.id === selecionada.value) ?? esperando.value[0] ?? null)
const tomadas = computed(() => vistas.value.filter((d) => d.situacao !== 'pendente'))
/** Na fila aparecem as últimas 3 tomadas e as que esperam. */
const fila = computed(() => [...tomadas.value.slice(-3), ...vistas.value.filter((d) => d.situacao === 'pendente')])
const total = computed(() => resumo.value?.pendentes ?? 0)
const foraDaFila = computed(() => Math.max(0, total.value - vistas.value.filter((d) => d.situacao === 'pendente').length))
const titulo = computed(() => {
  const n = total.value
  const valor = resumo.value?.valor_em_jogo ?? 0
  const comeco = plural(n, 'decisão para hoje', 'decisões para hoje')
  return valor > 0 ? `${comeco} ${n === 1 ? 'vale' : 'valem'} ${moedaInteira(valor)} por mês.` : `${comeco}.`
})

const topo = ref<HTMLElement | null>(null)
const ultima = ref<Decisao | null>(null)
const desfazendo = ref(false)

async function aoAtualizar(d: Decisao) {
  vistas.value = vistas.value.map((x) => (x.id === d.id ? d : x))
  ultima.value = d
  selecionada.value = null
  void atualizarCiclo(true)
  await reler()
  await nextTick()
  topo.value?.focus() // a decisão aceita saiu da tela: o foco vai para o aviso, com a próxima logo abaixo
}
function adiar(d: Decisao) {
  adiadas.value = new Set([...adiadas.value, d.id])
  selecionada.value = null
}
function abrir(d: Decisao) {
  if (d.situacao !== 'pendente') return
  const s = new Set(adiadas.value)
  s.delete(d.id)
  adiadas.value = s
  selecionada.value = d.id
}
async function desfazer(d: Decisao) {
  desfazendo.value = true
  try {
    const r = await decisoesApi.desfazer(d.id)
    vistas.value = vistas.value.map((x) => (x.id === r.id ? r : x))
    ultima.value = null
    abrir(r)
    await reler()
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  } finally {
    desfazendo.value = false
  }
}
const nomeDe = (d: Decisao) => d.empresa?.nome ?? d.contato?.nome ?? 'Cliente'
function resumoDe(d: Decisao): string {
  if (d.situacao === 'recusada') return 'recusada'
  if (d.situacao === 'falhou') return 'não saiu'
  if (d.situacao !== 'pendente') return 'aceita'
  if (adiadas.value.has(d.id)) return 'deixada para depois'
  return d.valor_em_jogo ? `${moedaInteira(d.valor_em_jogo)} por mês` : d.tipo_rotulo
}

// ── Dados: os primeiros passos vêm do painel ──
const dados = ref<Painel | null>(null)
const erro = ref<string | null>(null)
const controle = new AbortController()
onMounted(async () => {
  void atualizarCiclo()
  const painel = painelApi.obter({ ...intervaloDoPeriodo('90'), so_ativos: true }, controle.signal).catch((e: unknown) => {
    if (!(e instanceof DOMException)) erro.value = mensagemDoErro(e)
    return null
  })
  await reler()
  pronto.value = vistas.value.length > 0 // com decisão, ela já aparece; o resto vem depois
  dados.value = await painel
  if (dados.value && semRespostas(dados.value.primeiros_passos) && !vistas.value.length) emit('semRespostas')
  pronto.value = true
})
onBeforeUnmount(() => controle.abort())

const ocultos = ref(passosOcultos(sessao.conta?.id))
const passos = computed(() => montarPassos(dados.value?.primeiros_passos, sessao.pode, sessao.admin))
const verPassos = computed(() => !!dados.value && mostrarPassos(passos.value, ocultos.value))
function esconderPassos() {
  ocultos.value = true
  ocultarPassos(sessao.conta?.id, true)
  avisar.info('Primeiros passos escondidos. Eles continuam no painel.')
}

// ── Acabou: por onde ir além ──
const caminhos = computed(() => {
  const motivo = ciclo.value?.entender?.motivos[0]
  return [
    { para: '/formularios', titulo: 'Criar uma pergunta nova', texto: 'Comece de um modelo e veja como o cliente recebe.', ok: sessao.pode('formularios.ver') },
    { para: '/relatorios/temas', titulo: motivo ? `Entender por que ${motivo.rotulo.toLowerCase()} pesa tanto` : 'Entender o que os clientes dizem', texto: motivo ? `É ${motivo.pct}% do que os clientes reclamam.` : 'Os temas das respostas, com os comentários.', ok: sessao.pode('relatorios.ver') },
    { para: '/configuracoes/decisoes', titulo: 'Mudar o que o Toqqi faz por você', texto: 'O que ele decide, até que valor e quem pode aceitar.', ok: sessao.pode('decisoes.aceitar') },
  ].filter((c) => c.ok)
})
const sempre = computed({ get: () => props.sempreCompleto, set: (v: boolean) => emit('update:sempreCompleto', v) })
</script>

<template>
  <div class="flex flex-col gap-7" data-inicio-simples>
    <header v-if="atual" class="flex flex-col gap-4">
      <h1 class="text-balance text-2xl font-extrabold tracking-tight tabular-nums text-texto sm:text-3xl" data-titulo-dia>{{ titulo }}</h1>
      <ul v-if="fila.length > 1" class="-mx-1 flex gap-2.5 overflow-x-auto px-1 pb-1 sm:flex-wrap" aria-label="As decisões de hoje" data-fila>
        <li v-for="d in fila" :key="d.id" class="shrink-0">
          <button
            type="button"
            class="flex min-h-14 w-60 items-center gap-3 rounded-2xl border-2 px-4 py-2 text-left transition-colors disabled:cursor-default"
            :class="d.id === atual.id ? 'border-texto bg-superficie' : 'border-borda bg-superficie enabled:hover:border-borda-forte'"
            :aria-pressed="d.id === atual.id"
            :disabled="d.situacao !== 'pendente'"
            :data-na-fila="d.id"
            @click="abrir(d)"
          >
            <Check v-if="d.situacao === 'executada' || d.situacao === 'aceita'" class="size-4 shrink-0 text-sucesso" stroke-width="3" aria-hidden="true" />
            <span v-else class="size-2.5 shrink-0 rounded-full" :class="d.situacao === 'pendente' && !adiadas.has(d.id) ? 'bg-marca-forte' : 'border-2 border-texto-fraco'" aria-hidden="true" />
            <span class="min-w-0">
              <span class="block truncate text-sm font-bold text-texto">{{ nomeDe(d) }}</span>
              <span class="block truncate text-xs tabular-nums text-texto-suave">{{ resumoDe(d) }}</span>
            </span>
          </button>
        </li>
        <li v-if="foraDaFila" class="flex shrink-0 items-center"><RouterLink to="/decisoes" class="link px-2 text-sm" data-ver-todas>mais {{ foraDaFila }}</RouterLink></li>
      </ul>
    </header>

    <div v-if="ultima" ref="topo" tabindex="-1" role="status" class="flex flex-wrap items-center gap-x-4 gap-y-2 rounded-xl bg-superficie-2 px-4 py-2.5 text-sm text-texto focus:outline-none" data-ultima>
      <span><strong>{{ nomeDe(ultima) }}.</strong> {{ situacaoTexto(ultima) }}</span>
      <Botao v-if="ultima.pode_desfazer" variante="secundario" tamanho="sm" :carregando="desfazendo" data-desfazer @click="desfazer(ultima)">Desfazer</Botao>
      <Botao v-if="ultima.link_whatsapp" :href="ultima.link_whatsapp" variante="secundario" tamanho="sm" data-abrir-whatsapp>Abrir no WhatsApp</Botao>
    </div>

    <DecisaoFoco v-if="atual" :key="atual.id" :decisao="atual" :responsaveis="resumo?.responsaveis" @atualizada="aoAtualizar" @adiar="adiar(atual)" />

    <Carregando v-else-if="!pronto" rotulo="Carregando" />

    <div v-else class="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(22rem,26rem)] lg:gap-10" data-por-hoje>
      <section class="flex flex-col gap-4 py-2">
        <template v-if="sessao.pode('decisoes.aceitar') || vistas.length">
          <svg aria-hidden="true" class="size-16 text-marca" viewBox="0 0 48 48" fill="none"><g transform="translate(9.1 9.7) scale(0.21)" stroke="currentColor"><circle cx="33" cy="33" r="24.5" stroke-width="20" /><path d="M57.5 33 V92" stroke-width="20" /><circle cx="109" cy="33" r="24.5" stroke-width="20" /><path d="M133.5 33 V92" stroke-width="20" /><path d="M18 112 Q70 140 122 112" stroke-width="17" stroke-linecap="round" /></g></svg>
          <h1 class="text-4xl font-extrabold tracking-tight text-texto sm:text-5xl">Por hoje é isso.</h1>
          <p class="max-w-xl text-lg leading-relaxed text-texto-suave" data-resumo-fim>
            <template v-if="adiadas.size && total">Você deixou {{ plural(total, 'decisão', 'decisões') }} para depois. Elas esperam aqui até o prazo de cada uma.</template>
            <template v-else>Nada espera por você, {{ primeiroNome }}. Eu continuo olhando as respostas e as compras, e aviso por e-mail quando tiver uma decisão.</template>
          </p>
          <ul v-if="vistas.length" class="flex flex-col gap-3">
            <li v-for="d in vistas" :key="d.id" class="flex items-start gap-3">
              <Check v-if="d.situacao === 'executada' || d.situacao === 'aceita'" class="mt-0.5 size-5 shrink-0 text-sucesso" stroke-width="3" aria-hidden="true" />
              <span v-else class="mx-1 mt-1.5 size-3 shrink-0 rounded-full border-2 border-texto-fraco" aria-hidden="true" />
              <span>
                <span class="block font-semibold text-texto">{{ d.titulo }}</span>
                <span class="block text-sm text-texto-suave">{{ d.situacao === 'pendente' ? 'Deixada para depois.' : situacaoTexto(d) }}</span>
                <button v-if="d.situacao === 'pendente'" type="button" class="link text-sm" :data-reabrir="d.id" @click="abrir(d)">Decidir agora</button>
              </span>
            </li>
          </ul>
        </template>
        <template v-else>
          <h1 class="text-3xl font-extrabold tracking-tight text-texto">Olá, {{ primeiroNome }}.</h1>
          <p class="max-w-xl text-lg leading-relaxed text-texto-suave">Aqui embaixo está como anda o negócio. No Painel ficam todos os gráficos.</p>
        </template>
      </section>
      <nav v-if="caminhos.length" class="rounded-3xl border border-borda bg-superficie p-5 sm:p-6" aria-label="Se quiser ir além">
        <p class="pb-2 text-sm font-bold text-texto-suave">Se quiser ir além</p>
        <RouterLink v-for="c in caminhos" :key="c.para" :to="c.para" class="group flex items-center justify-between gap-3 border-t border-borda py-4 last:pb-0">
          <span><span class="block font-bold text-texto group-hover:underline">{{ c.titulo }}</span><span class="block text-sm text-texto-suave">{{ c.texto }}</span></span>
          <ArrowRight class="size-4 shrink-0 text-texto-fraco" aria-hidden="true" />
        </RouterLink>
      </nav>
    </div>

    <PrimeirosPassos v-if="verPassos" :passos="passos" @ocultar="esconderPassos" />
    <Alerta v-if="erro" tom="erro">{{ erro }}</Alerta>
    <PulsoNegocio v-if="ciclo" :ciclo="ciclo" />

    <footer class="flex flex-wrap items-center justify-between gap-4 border-t border-borda pt-5">
      <RouterLink to="/painel" class="link inline-flex min-h-11 items-center gap-1.5 text-sm" data-ver-completo>Ver o painel com todos os gráficos <ArrowRight class="size-4" aria-hidden="true" /></RouterLink>
      <div class="sm:w-72"><Interruptor v-model="sempre" rotulo="Abrir sempre no painel completo" data-sempre-completo /></div>
    </footer>
  </div>
</template>
