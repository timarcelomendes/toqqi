<script setup lang="ts">
// Início simples (20/12/2026, "acho o Toqqi burocrático"): uma pergunta só, "o que faço agora?". De cima para baixo:
// a saudação com quantas decisões esperam; os primeiros passos (enquanto faltar algum); as decisões do Toqqi; três
// números (empresas insatisfeitas, receita em risco e o que o Toqqi recuperou, ou o NPS para quem não aceita
// decisões); a frase do que mudou; e "Ver painel completo", com a opção de o Início abrir sempre nele. Últimos 90 dias,
// só empresas ativas (o padrão do painel). Sem nenhuma resposta, quem cuida disso é o painel ("Comece por aqui").
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { ArrowRight, LayoutDashboard } from 'lucide-vue-next'
import { decisoesApi, mensagemDoErro, painelApi, type BoletimDecisoes, type Painel } from '@/api'
import { avisar } from '@/composables/avisos'
import { usarDecisoes } from '@/composables/decisoes'
import { useSessaoStore } from '@/stores/sessao'
import { hojeIso } from '@/utils/datas'
import { formatarMoeda, plural } from '@/utils/formatos'
import { intervaloDoPeriodo } from '@/utils/periodo'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import Carregando from '@/components/ui/Carregando.vue'
import Interruptor from '@/components/ui/Interruptor.vue'
import PrimeirosPassos from '@/modulos/painel/PrimeirosPassos.vue'
import {
  dataPorExtenso,
  diasNoIntervalo,
  montarManchete,
  montarPassos,
  mostrarPassos,
  ocultarPassos,
  passosOcultos,
} from '@/modulos/painel/logica'
import ParaVoceDecidir from './ParaVoceDecidir.vue'
import { semRespostas } from './logica'

const props = defineProps<{ sempreCompleto: boolean }>()
const emit = defineEmits<{ 'update:sempreCompleto': [valor: boolean]; semRespostas: [] }>()

const sessao = useSessaoStore()
const hoje = hojeIso()
const primeiroNome = computed(() => sessao.usuario?.nome?.split(' ')[0] ?? '')
const saudacao = computed(() => {
  const hora = Number(new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Sao_Paulo', hour: 'numeric', hour12: false }).format(new Date()))
  return hora < 12 ? 'Bom dia' : hora < 18 ? 'Boa tarde' : 'Boa noite'
})

const podeDecidir = computed(() => sessao.pode('decisoes.aceitar'))
const { resumo: decisoes } = usarDecisoes()
const subtitulo = computed(() => {
  if (!podeDecidir.value || !decisoes.value) return 'O que seus clientes disseram nos últimos 90 dias.'
  const n = decisoes.value.pendentes
  if (!n) return 'Nada esperando por você agora. O Toqqi avisa quando tiver uma decisão.'
  return `O Toqqi tem ${plural(n, 'decisão', 'decisões')} para você. Comece por elas.`
})

// ── Dados: o painel dos últimos 90 dias (só empresas ativas) e, para quem decide, o boletim ──
const dados = ref<Painel | null>(null)
const boletim = ref<BoletimDecisoes | null>(null)
const carregando = ref(true)
const erro = ref<string | null>(null)
const controle = new AbortController()

onMounted(async () => {
  if (podeDecidir.value) {
    decisoesApi.boletim().then((b) => (boletim.value = b)).catch(() => (boletim.value = null))
  }
  try {
    dados.value = await painelApi.obter({ ...intervaloDoPeriodo('90'), so_ativos: true }, controle.signal)
    if (semRespostas(dados.value.primeiros_passos)) emit('semRespostas')
  } catch (e) {
    if (e instanceof DOMException) return
    erro.value = mensagemDoErro(e)
  } finally {
    carregando.value = false
  }
})
onBeforeUnmount(() => controle.abort())

// ── Primeiros passos (os mesmos do painel, escondidos do mesmo jeito) ──
const ocultos = ref(passosOcultos(sessao.conta?.id))
const passos = computed(() => montarPassos(dados.value?.primeiros_passos, sessao.pode, sessao.admin))
const verPassos = computed(() => !!dados.value && mostrarPassos(passos.value, ocultos.value))
function esconderPassos() {
  ocultos.value = true
  ocultarPassos(sessao.conta?.id, true)
  avisar.info('Primeiros passos escondidos. Eles continuam no painel completo.')
}

// ── Os três números ──
const risco = computed(() => dados.value?.atencao.receita_em_risco ?? null)
const valorRisco = computed(() => Number(risco.value?.valor ?? 0))
const recuperado = computed(() => boletim.value?.resultados ?? null)
const nps = computed(() => dados.value?.nps.valor ?? null)
const linkInsatisfeitas = computed(() =>
  sessao.pode('respostas.ver') ? { path: '/respostas', query: { ...intervaloDoPeriodo('90'), so_ativos: 'true', categoria: 'detrator', tipo_nota: 'nps' } } : null,
)

// ── O que mudou: a manchete do painel, numa frase ──
const manchete = computed(() => {
  const d = dados.value
  if (!d) return null
  const m = montarManchete({
    nps: d.nps,
    variacao: d.variacao,
    diasAnteriores: diasNoIntervalo(d.periodo?.anterior?.de, d.periodo?.anterior?.ate),
    picos: d.picos ?? [],
    picosValem: true,
    atencao: d.atencao,
    renovacoes: null,
  })
  return m.regra === 5 ? null : m.titulo
})

const sempre = computed({
  get: () => props.sempreCompleto,
  set: (v: boolean) => emit('update:sempreCompleto', v),
})
</script>

<template>
  <div class="flex flex-col gap-6" data-inicio-simples>
    <header>
      <p class="text-xs font-semibold uppercase tracking-wider text-texto-fraco">{{ dataPorExtenso(hoje) }}</p>
      <h1 class="titulo-pagina mt-1">{{ saudacao }}, {{ primeiroNome }}!</h1>
      <p class="mt-1.5 max-w-2xl text-[0.95rem] text-texto-suave" data-subtitulo>{{ subtitulo }}</p>
    </header>

    <PrimeirosPassos v-if="verPassos" :passos="passos" @ocultar="esconderPassos" />

    <ParaVoceDecidir v-if="podeDecidir" />

    <Carregando v-if="carregando" rotulo="Carregando os números" />
    <Alerta v-else-if="erro" tipo="erro">{{ erro }}</Alerta>
    <template v-else-if="dados">
      <section aria-label="Os números dos últimos 90 dias" class="grid grid-cols-1 gap-3 sm:grid-cols-3" data-numeros>
        <component
          :is="linkInsatisfeitas ? 'RouterLink' : 'div'"
          :to="linkInsatisfeitas ?? undefined"
          class="cartao flex flex-col gap-1 px-5 py-4"
          :class="linkInsatisfeitas ? 'transition-colors hover:border-borda-forte' : ''"
          data-numero="insatisfeitas"
        >
          <span class="text-sm font-semibold text-texto-suave">Empresas insatisfeitas</span>
          <span class="text-2xl font-bold tabular-nums text-texto">{{ risco?.empresas ?? 0 }}</span>
          <span class="text-xs text-texto-fraco">com nota baixa nos últimos 90 dias</span>
        </component>
        <div class="cartao flex flex-col gap-1 px-5 py-4" data-numero="risco">
          <span class="text-sm font-semibold text-texto-suave">Receita em risco</span>
          <span class="text-2xl font-bold tabular-nums" :class="valorRisco > 0 ? 'text-erro' : 'text-texto'">
            {{ formatarMoeda(valorRisco) }}<span class="text-sm font-semibold text-texto-suave">/mês</span>
          </span>
          <span class="text-xs text-texto-fraco">o que essas empresas compram por mês</span>
        </div>
        <RouterLink
          v-if="podeDecidir && recuperado"
          to="/decisoes?aba=boletim"
          class="cartao flex flex-col gap-1 px-5 py-4 transition-colors hover:border-borda-forte"
          data-numero="recuperado"
        >
          <span class="text-sm font-semibold text-texto-suave">Recuperado pelo Toqqi</span>
          <span class="text-2xl font-bold tabular-nums" :class="recuperado.valor_recuperado > 0 ? 'text-sucesso' : 'text-texto'">
            {{ formatarMoeda(recuperado.valor_recuperado) }}<span class="text-sm font-semibold text-texto-suave">/mês</span>
          </span>
          <span class="text-xs text-texto-fraco">{{ recuperado.voltaram ? `${plural(recuperado.voltaram, 'cliente voltou', 'clientes voltaram')} a comprar` : 'o Toqqi mede as compras por 60 dias depois de cada decisão' }}</span>
        </RouterLink>
        <div v-else class="cartao flex flex-col gap-1 px-5 py-4" data-numero="nps">
          <span class="text-sm font-semibold text-texto-suave">NPS</span>
          <span class="text-2xl font-bold tabular-nums text-texto">{{ nps ?? '—' }}</span>
          <span class="text-xs text-texto-fraco">de −100 a 100, nos últimos 90 dias</span>
        </div>
      </section>

      <p v-if="manchete" class="text-[0.95rem] text-texto" data-o-que-mudou>
        <span class="font-semibold">O que mudou: </span>
        <template v-for="(p, i) in manchete" :key="i"><span :class="p.enfase === 'alerta' ? 'font-bold text-erro' : p.enfase === 'forte' ? 'font-semibold' : ''">{{ p.texto }}</span></template>
      </p>
    </template>

    <footer class="flex flex-col gap-4 border-t border-borda pt-5 sm:flex-row sm:items-center sm:justify-between">
      <Botao :para="{ path: '/inicio', query: { painel: 'completo' } }" variante="secundario" data-ver-completo>
        <LayoutDashboard class="size-4" aria-hidden="true" /> Ver painel completo <ArrowRight class="size-4" aria-hidden="true" />
      </Botao>
      <div class="sm:max-w-xs">
        <Interruptor v-model="sempre" rotulo="Abrir sempre no painel completo" data-sempre-completo />
      </div>
    </footer>
  </div>
</template>
