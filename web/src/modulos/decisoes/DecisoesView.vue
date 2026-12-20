<script setup lang="ts">
// Decisões do Toqqi (0036, docs/api-decisoes.md): "Para você decidir" (as pendentes, de maior valor em jogo primeiro),
// "Decisões tomadas" (com a situação e o resultado) e o Boletim do decisor. O link do e-mail traz ?abrir=ID: a decisão
// aparece no topo, mesmo que já tenha sido decidida.
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Pause, Settings } from 'lucide-vue-next'
import { decisoesApi, mensagemDoErro, type Decisao, type ResumoDecisoes } from '@/api'
import { usarDecisoes } from '@/composables/decisoes'
import { formatarMoeda, plural } from '@/utils/formatos'
import CabecalhoPagina from '@/components/app/CabecalhoPagina.vue'
import Abas from '@/components/ui/Abas.vue'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import Carregando from '@/components/ui/Carregando.vue'
import BoletimDecisor from './BoletimDecisor.vue'
import CartaoDecisao from './CartaoDecisao.vue'

type Aba = 'pendentes' | 'tomadas' | 'boletim'
const rota = useRoute()
const router = useRouter()
const menu = usarDecisoes()

const abaDaRota = (): Aba => (['pendentes', 'tomadas', 'boletim'].includes(String(rota.query.aba)) ? (rota.query.aba as Aba) : 'pendentes')
const aba = ref<Aba>(abaDaRota())
const pendentes = ref<Decisao[]>([])
const tomadas = ref<Decisao[]>([])
const totalTomadas = ref(0)
const paginaTomadas = ref(1)
const resumo = ref<ResumoDecisoes | null>(null)
const destaque = ref<Decisao | null>(null)
const carregando = ref(true)
const carregandoMais = ref(false)
const erro = ref<string | null>(null)

const abas = computed(() => {
  const lista: { valor: Aba; rotulo: string }[] = [
    { valor: 'pendentes', rotulo: resumo.value?.pendentes ? `Para você decidir (${resumo.value.pendentes})` : 'Para você decidir' },
    { valor: 'tomadas', rotulo: 'Decisões tomadas' },
  ]
  if (resumo.value?.pode_configurar) lista.push({ valor: 'boletim', rotulo: 'Boletim' })
  return lista
})

watch(aba, (a) => {
  if (abaDaRota() !== a) router.replace({ query: a === 'pendentes' ? {} : { aba: a } })
  if (a === 'tomadas' && !tomadas.value.length) void carregarTomadas()
})

async function carregar() {
  carregando.value = true
  erro.value = null
  try {
    const r = await decisoesApi.listar('pendentes')
    pendentes.value = r.itens
    resumo.value = r.resumo
    const abrir = Number(rota.query.abrir)
    if (abrir && !r.itens.some((d) => d.id === abrir)) {
      destaque.value = await decisoesApi.obter(abrir).catch(() => null)
    }
    if (aba.value === 'tomadas') await carregarTomadas()
  } catch (e) {
    erro.value = mensagemDoErro(e)
  } finally {
    carregando.value = false
  }
}

async function carregarTomadas(mais = false) {
  carregandoMais.value = mais
  try {
    const pagina = mais ? paginaTomadas.value + 1 : 1
    const r = await decisoesApi.listar('tomadas', pagina)
    tomadas.value = mais ? [...tomadas.value, ...r.itens] : r.itens
    totalTomadas.value = r.total
    paginaTomadas.value = pagina
  } catch (e) {
    erro.value = mensagemDoErro(e)
  } finally {
    carregandoMais.value = false
  }
}

/** Aceita ou recusada: sai de "Para você decidir", entra no topo das tomadas e o menu relê o número. */
function aoAtualizar(d: Decisao) {
  if (destaque.value?.id === d.id) destaque.value = d
  pendentes.value = pendentes.value.filter((x) => x.id !== d.id)
  if (d.situacao !== 'pendente') {
    tomadas.value = [d, ...tomadas.value.filter((x) => x.id !== d.id)]
    totalTomadas.value += 1
    if (resumo.value) {
      resumo.value = {
        ...resumo.value,
        pendentes: Math.max(0, resumo.value.pendentes - 1),
        valor_em_jogo: Math.max(0, resumo.value.valor_em_jogo - (d.valor_em_jogo ?? 0)),
      }
    }
  }
  void menu.atualizar(true)
}

onMounted(carregar)
</script>

<template>
  <CabecalhoPagina
    titulo="Decisões do Toqqi"
    descricao="O Toqqi decide o que fazer com cada cliente, mostra o porquê e espera o seu aceite. Nada sai sem você."
  >
    <template v-if="resumo?.pode_configurar" #acoes>
      <Botao variante="secundario" para="/configuracoes/decisoes"><Settings class="size-4" aria-hidden="true" /> Configurar</Botao>
    </template>
  </CabecalhoPagina>

  <Alerta v-if="resumo?.pausado" tom="atencao" class="mb-5" data-pausado>
    <span class="inline-flex items-center gap-1.5 font-semibold"><Pause class="size-4" aria-hidden="true" /> O Toqqi está pausado.</span>
    Ele não toma decisões novas nem aceita nada sozinho. As que já estão aqui você ainda pode decidir.
    <RouterLink v-if="resumo.pode_configurar" to="/configuracoes/decisoes" class="link ml-1">Retomar</RouterLink>
  </Alerta>

  <Carregando v-if="carregando" rotulo="Carregando as decisões…" />
  <Alerta v-else-if="erro" tom="erro">
    {{ erro }} <button type="button" class="link ml-1" @click="carregar">Tentar de novo</button>
  </Alerta>
  <template v-else>
    <section v-if="destaque" class="mb-6" aria-label="A decisão do e-mail" data-destaque>
      <CartaoDecisao :decisao="destaque" @atualizada="aoAtualizar" />
    </section>

    <Abas v-model="aba" :abas="abas" rotulo="Decisões">
      <div v-show="aba === 'pendentes'" class="flex flex-col gap-4" data-aba-pendentes>
        <p v-if="resumo && resumo.pendentes" class="text-sm text-texto-suave">
          {{ plural(resumo.pendentes, 'decisão espera', 'decisões esperam') }} o seu aceite<template v-if="resumo.valor_em_jogo">,
            com <span class="font-semibold text-texto">{{ formatarMoeda(resumo.valor_em_jogo) }}/mês</span> em jogo</template>.
          Primeiro as de maior valor.
        </p>
        <div v-if="!pendentes.length" class="rounded-cartao border border-dashed border-borda-forte bg-superficie-2 p-6 text-center" data-vazio>
          <p class="font-semibold text-texto">Nada esperando você agora.</p>
          <p class="mt-1 text-sm text-texto-suave">
            Quando chegar uma nota baixa, o Toqqi decide quem fala com o cliente, por onde e com que mensagem, e a decisão aparece aqui.
          </p>
        </div>
        <CartaoDecisao v-for="d in pendentes" :key="d.id" :decisao="d" @atualizada="aoAtualizar" />
      </div>
      <div v-show="aba === 'tomadas'" class="flex flex-col gap-4" data-aba-tomadas>
        <p v-if="!tomadas.length" class="rounded-xl bg-superficie-2 p-4 text-sm text-texto-suave">Nenhuma decisão tomada ainda.</p>
        <CartaoDecisao v-for="d in tomadas" :key="d.id" :decisao="d" @atualizada="aoAtualizar" />
        <Botao v-if="tomadas.length < totalTomadas" variante="secundario" class="self-center" :carregando="carregandoMais" @click="carregarTomadas(true)">
          Ver mais
        </Botao>
      </div>
      <div v-if="aba === 'boletim'">
        <BoletimDecisor />
      </div>
    </Abas>
  </template>
</template>
