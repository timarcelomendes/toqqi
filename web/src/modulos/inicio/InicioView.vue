<script setup lang="ts">
// Início para quem tem painel.ver: simples por padrão (InicioSimples: o que fazer agora) e o painel completo a um
// clique (?painel=completo), com a opção de abrir sempre nele (modoInicio, por conta, neste navegador). ?painel=simples
// volta ao simples mesmo com a preferência ligada. Sem nenhuma resposta, ou no modo exemplo, vale o painel (que mostra
// o "Comece por aqui" e o exemplo). Para quem não tem painel.ver, as boas-vindas. No teste grátis, antes de assinar,
// quem cuida da assinatura vê também o cartão com os dias que faltam (CartaoTeste).
import { computed, defineAsyncComponent, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowLeft } from 'lucide-vue-next'
import { useSessaoStore } from '@/stores/sessao'
import { avisar } from '@/composables/avisos'
import Carregando from '@/components/ui/Carregando.vue'
import Interruptor from '@/components/ui/Interruptor.vue'
import BoasVindas from './BoasVindas.vue'
import CartaoTeste from './CartaoTeste.vue'
import FaixaExemplo from './FaixaExemplo.vue'
import InicioSimples from './InicioSimples.vue'
import ParaVoceDecidir from './ParaVoceDecidir.vue'
import { exemploNaConsulta } from './logica'
import { guardarModo, modoGuardado } from './modoInicio'
import { usarModoExemplo } from './modoExemplo'

const PainelView = defineAsyncComponent({
  loader: () => import('@/modulos/painel/PainelView.vue'),
  loadingComponent: Carregando,
  delay: 150,
})
const sessao = useSessaoStore()
const rota = useRoute()
const { ativo: modoExemplo, desligar: sairDoExemplo } = usarModoExemplo()

const sempreCompleto = ref(modoGuardado(sessao.conta?.id) === 'completo')
const semRespostas = ref(false)
const completo = computed(() => {
  if (modoExemplo.value || semRespostas.value || exemploNaConsulta(rota.query.exemplo)) return true
  if (rota.query.painel === 'completo') return true
  if (rota.query.painel === 'simples') return false
  return sempreCompleto.value
})

function trocarSempre(v: boolean) {
  sempreCompleto.value = v
  const guardou = guardarModo(sessao.conta?.id, v ? 'completo' : 'simples')
  if (!guardou) avisar.info('Seu navegador não deixou guardar essa escolha: ela vale até você sair.')
}
</script>

<template>
  <div>
    <template v-if="sessao.pode('painel.ver')">
      <FaixaExemplo v-if="modoExemplo" @voltar="sairDoExemplo" />
      <template v-if="completo">
        <div v-if="!modoExemplo && !semRespostas" class="mb-4 flex flex-wrap items-center justify-between gap-3" data-barra-completo>
          <RouterLink
            :to="{ path: '/inicio', query: { painel: 'simples' } }"
            class="inline-flex items-center gap-1.5 text-sm font-semibold text-marca-texto hover:underline"
            data-ver-simples
          >
            <ArrowLeft class="size-4" aria-hidden="true" /> Início simples
          </RouterLink>
          <div class="sm:w-72">
            <Interruptor :model-value="sempreCompleto" rotulo="Abrir sempre no painel completo" @update:model-value="trocarSempre" />
          </div>
        </div>
        <PainelView />
      </template>
      <InicioSimples v-else :sempre-completo="sempreCompleto" @update:sempre-completo="trocarSempre" @sem-respostas="semRespostas = true" />
    </template>
    <template v-else>
      <!-- 0036: sem o painel, quem recebeu decisões delegadas (o responsável da conta) as vê aqui -->
      <ParaVoceDecidir class="mb-6" />
      <BoasVindas />
    </template>
    <!-- 20/12/2026: no fim da página e numa linha só. O selo do topo já mostra os dias; o começo do Início fica para o
         que a pessoa veio fazer. -->
    <CartaoTeste />
  </div>
</template>
