<script setup lang="ts">
// Procurar: escrever o nome de um cliente (ou de um contato dele), escolher uma pergunta pronta ou fazer qualquer outra ao
// ToqqiAI. À esquerda da costura, quem você já conhece; à direita, o que quer saber. Abre com "/" em qualquer tela nova.
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ritmoApi, type Permissao } from '@/api'
import { useAssistenteStore } from '@/stores/assistente'
import { useSessaoStore } from '@/stores/sessao'
import MenuCelular from './MenuCelular.vue'
import { COSTURA } from './lugares'
import { ehCelular, escalaDe, usarTela } from './usarTela'

const sessao = useSessaoStore()
const assistente = useAssistenteStore()
const router = useRouter()
const { largura } = usarTela()
const celular = computed(() => ehCelular(largura.value))
const escala = computed(() => escalaDe(largura.value))
const S = COSTURA.procurar!

const texto = ref('')
const campo = ref<HTMLInputElement | null>(null)
onMounted(() => campo.value?.focus({ preventScroll: true }))

const clientes = ref<{ id: number; nome: string; contato: string | null }[]>([])
const lidos = ref(false)
let vez = 0
let relogio: ReturnType<typeof setTimeout> | undefined
async function buscar() {
  const minha = ++vez
  try {
    const r = await ritmoApi.procurar(texto.value.trim())
    if (minha !== vez) return
    clientes.value = r.clientes
    lidos.value = true
  } catch {
    if (minha === vez) clientes.value = []
  }
}
watch(texto, () => {
  clearTimeout(relogio)
  relogio = setTimeout(buscar, 180)
})
onMounted(buscar)
onBeforeUnmount(() => clearTimeout(relogio))

const PERGUNTAS: { nome: string; para: string; permissao?: Permissao; admin?: boolean }[] = [
  { nome: 'Quem pede um toque hoje?', para: '/inicio' },
  { nome: 'Por que reclamam?', para: '/relatorios/temas', permissao: 'relatorios.ver' },
  { nome: 'O que disseram nos últimos dias?', para: '/respostas', permissao: 'respostas.ver' },
  { nome: 'Quem voltou a comprar?', para: '/resultado', permissao: 'decisoes.aceitar' },
  { nome: 'Quem vai receber pesquisa?', para: '/envios', permissao: 'envios.ver' },
  { nome: 'O que eu pergunto aos clientes?', para: '/formularios', permissao: 'formularios.ver' },
  { nome: 'O que o Toqqi faz sozinho?', para: '/configuracoes/decisoes', permissao: 'decisoes.aceitar' },
  { nome: 'Todos os clientes e contatos', para: '/contatos', permissao: 'contatos.ver' },
  { nome: 'Indicações e ofertas', para: '/crescimento/indicacoes', permissao: 'crescimento.ver' },
  { nome: 'Quem usa o Toqqi aqui?', para: '/equipe', permissao: 'equipe.gerenciar' },
  { nome: 'Como ligo as minhas vendas?', para: '/integracoes', admin: true },
  { nome: 'Qual é o meu plano?', para: '/assinatura', permissao: 'assinatura.gerenciar' },
]
const MAX_PERGUNTAS = 8
const semAcento = (t: string) => t.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
const perguntas = computed(() => {
  const q = semAcento(texto.value.trim())
  return PERGUNTAS.filter((p) => (p.admin ? sessao.admin : !p.permissao || sessao.pode(p.permissao)))
    .filter((p) => !q || semAcento(p.nome).includes(q))
    .slice(0, q ? PERGUNTAS.length : MAX_PERGUNTAS)
})
const podePerguntar = computed(() => assistente.visivel && texto.value.trim().length > 3)
const rotuloClientes = computed(() => (!texto.value.trim() ? 'Quem mais compra' : clientes.value.length ? 'Clientes' : lidos.value ? 'Nenhum cliente com esse nome' : ''))

function perguntar() {
  const pergunta = texto.value.trim()
  assistente.abrir()
  void assistente.perguntar(pergunta)
}
function entrar() {
  if (texto.value.trim() && clientes.value[0]) void router.push(`/contatos/empresas/${clientes.value[0].id}`)
  else if (texto.value.trim() && perguntas.value[0]) void router.push(perguntas.value[0].para)
  else if (podePerguntar.value) perguntar()
}
</script>

<template>
  <div
    class="palco"
    :class="celular ? 'pb-28' : ''"
    :style="celular ? {} : { '--s': `${S}cqw`, zoom: escala, minHeight: `calc(${100 / escala}dvh - 84px)` }"
    data-procurar
  >
    <template v-if="celular">
      <div class="relative bg-[var(--noite)] px-6 pb-7 pt-[84px] text-[var(--luz)]"><MenuCelular noite /><h1 class="text-[30px] font-semibold leading-[34px] tracking-[-0.04em]"><label for="procurar">O que você quer saber?</label></h1></div>
    </template>
    <h1 v-else class="whitespace-nowrap font-semibold tracking-[-0.045em] text-[clamp(24px,3.47cqw,58px)] leading-[1.12]"><label for="procurar" class="absolute right-[calc(100cqw-var(--s)+13px)] top-3.5 text-[var(--luz)]">O que você quer</label></h1>
    <input
      id="procurar"
      ref="campo"
      v-model="texto"
      type="text"
      autocomplete="off"
      enterkeyhint="go"
      maxlength="100"
      :placeholder="celular ? 'Um cliente ou uma pergunta' : 'saber?'"
      class="!rounded-none border-b-[3px] border-[var(--risco)] bg-transparent caret-[var(--coral)] !outline-none placeholder:text-[var(--sombra)] placeholder:opacity-75"
      :class="celular ? 'block h-[72px] w-full px-6 !text-[20px] font-semibold tracking-[-0.02em]' : 'absolute left-[calc(var(--s)+13px)] right-12 top-2 h-[1.55em] font-semibold tracking-[-0.045em] text-[clamp(24px,3.47cqw,58px)] leading-[1.12]'"
      @keydown.enter.prevent="entrar"
    />

    <div class="chega" :class="celular ? 'px-6 pt-6' : 'flex flex-col items-end pr-[calc(100cqw-var(--s)+16px)] pt-[166px] text-right text-[var(--luz)]'" data-achados>
      <h2 class="mb-2.5 text-[15px] leading-[22px]" :class="celular ? 'text-[var(--sombra)]' : 'text-[var(--lua)]'" role="status">{{ rotuloClientes }}</h2>
      <RouterLink v-for="c in clientes" :key="c.id" :to="`/contatos/empresas/${c.id}`" class="flex min-h-12 flex-col justify-center text-[22px] leading-[30px] tracking-[-0.015em] hover:underline hover:decoration-[var(--coral)] hover:decoration-[3px] hover:underline-offset-[0.24em]">
        {{ c.nome }}<span v-if="c.contato" class="text-sm leading-5 tracking-normal" :class="celular ? 'text-[var(--sombra)]' : 'text-[var(--lua)]'">{{ c.contato }}</span>
      </RouterLink>
    </div>
    <div class="chega" :class="celular ? 'px-6 pt-8' : 'absolute left-[calc(var(--s)+16px)] right-12 top-[166px] pb-24'">
      <button v-if="podePerguntar" type="button" class="mb-5 block min-h-12 text-[22px] leading-[30px] tracking-[-0.015em]" data-perguntar @click="perguntar"><span class="palavra">Perguntar ao ToqqiAI</span><span class="block text-base leading-6 tracking-normal text-[var(--sombra)]">“{{ texto.trim() }}”</span></button>
      <h2 v-if="perguntas.length" class="mb-2.5 text-[15px] leading-[22px] text-[var(--sombra)]">Perguntas prontas</h2>
      <RouterLink v-for="p in perguntas" :key="p.para" :to="p.para" class="flex min-h-12 items-center text-[22px] leading-[30px] tracking-[-0.015em] hover:underline hover:decoration-[var(--risco)] hover:decoration-[3px] hover:underline-offset-[0.24em]">{{ p.nome }}</RouterLink>
    </div>
  </div>
</template>
