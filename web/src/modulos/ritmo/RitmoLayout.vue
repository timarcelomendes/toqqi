<script setup lang="ts">
// A moldura das telas novas (docs/ritmo-visual.md): a noite à esquerda, até a costura; o menu nas duas cores; e a tela. Hoje, a
// linha do cliente e Procurar já são novas; as outras aparecem aqui dentro como eram, com as cores novas (ritmo.css).
import { computed, onBeforeUnmount, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useSessaoStore } from '@/stores/sessao'
import { useTema } from '@/composables/tema'
import AvisoCobranca from '@/components/app/AvisoCobranca.vue'
import { configuracaoAtiva } from '@/layouts/navegacao'
import NavConfiguracoes from '@/layouts/NavConfiguracoes.vue'
import AssistenteFlutuante from '@/modulos/assistente/AssistenteFlutuante.vue'
import ModalFeedback from '@/modulos/feedback/ModalFeedback.vue'
import { instalacaoGuardada } from '@/modulos/integracoes/instalacaoBling'
import AbasLugar from './AbasLugar.vue'
import ClienteCelular from './ClienteCelular.vue'
import HojeCelular from './HojeCelular.vue'
import MenuCelular from './MenuCelular.vue'
import MenuRitmo from './MenuRitmo.vue'
import Palco from './Palco.vue'
import { COSTURA } from './lugares'
import { ehCelular, escalaDe, usarTela } from './usarTela'
import './ritmo.css'

const sessao = useSessaoStore()
const rota = useRoute()
const router = useRouter()
const { tema } = useTema()
const { largura } = usarTela()
const celular = computed(() => ehCelular(largura.value))

// as cores valem para a página toda (janelas e avisos ficam fora desta moldura); o tema escuro volta ao sair
const raiz = document.documentElement
raiz.classList.add('ritmo')
raiz.classList.remove('dark')
onBeforeUnmount(() => {
  raiz.classList.remove('ritmo')
  raiz.classList.toggle('dark', tema.value === 'escuro')
})

function aoVoltarParaAba() {
  if (document.visibilityState === 'visible') void sessao.recarregarSeAntiga()
}
onMounted(() => {
  document.addEventListener('visibilitychange', aoVoltarParaAba)
  if (sessao.admin && instalacaoGuardada()) void router.push('/conectar/bling')
})
onBeforeUnmount(() => document.removeEventListener('visibilitychange', aoVoltarParaAba))

const nome = computed(() => String(rota.name ?? ''))
const noPalco = computed(() => nome.value === 'inicio' || nome.value === 'empresa')
const nova = computed(() => noPalco.value || nome.value === 'procurar')
const costura = computed(() => (celular.value ? 0 : (COSTURA[nome.value] ?? 0)))
const empresaId = computed(() => (nome.value === 'empresa' ? Number(rota.params.id) || null : null))
const emConfiguracoes = computed(() => !!configuracaoAtiva(rota.path))

// "/" procura, de qualquer tela, menos no meio de um texto
function atalho(e: KeyboardEvent) {
  if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || !sessao.pode('contatos.ver')) return
  const el = e.target as HTMLElement | null
  if (el?.closest('input, textarea, select, [contenteditable="true"], [role="dialog"]')) return
  e.preventDefault()
  void router.push('/procurar')
}
watch(celular, () => window.scrollTo({ top: 0 }))
onMounted(() => window.addEventListener('keydown', atalho))
onBeforeUnmount(() => window.removeEventListener('keydown', atalho))
</script>

<template>
  <div class="min-h-dvh bg-[var(--dia)]" data-ritmo>
    <a href="#conteudo" class="sr-only z-[70] rounded-lg bg-superficie px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Pular para o conteúdo</a>
    <AvisoCobranca />
    <div class="relative isolate overflow-x-clip">
      <div v-if="!celular" class="anda anoitece absolute inset-y-0 left-0 -z-10 bg-[var(--noite)]" :style="{ width: `${costura}%` }" aria-hidden="true" data-noite />
      <MenuRitmo v-if="!celular" :costura="costura" :escala="escalaDe(largura)" />
      <MenuCelular v-else-if="!nova" :noite="false" />

      <main id="conteudo" tabindex="-1" class="focus:outline-none">
        <RouterView v-slot="{ Component, route: atual }">
          <template v-if="noPalco">
            <Palco v-if="!celular" :lugar="nome === 'empresa' ? 'cliente' : 'hoje'" :empresa-id="empresaId" :largura="largura" />
            <ClienteCelular v-else-if="nome === 'empresa'" :key="empresaId ?? 0" :empresa-id="empresaId" />
            <HojeCelular v-else />
          </template>
          <component :is="Component" v-else-if="nova" />
          <div
            v-else
            class="w-full px-5 pb-28 pt-[84px] min-[900px]:px-12 min-[900px]:pb-24 min-[900px]:pt-6"
            :class="atual.meta.larguraTotal ? '' : 'max-w-[84rem]'"
          >
            <AbasLugar />
            <div :class="emConfiguracoes ? 'flex flex-col gap-6 xl:grid xl:grid-cols-[13rem_minmax(0,1fr)] xl:items-start xl:gap-12' : ''">
              <NavConfiguracoes v-if="emConfiguracoes" class="xl:sticky xl:top-28" />
              <div class="min-w-0"><component :is="Component" :key="atual.name === 'formulario' ? `formulario-${String(atual.params.id)}` : undefined" /></div>
            </div>
          </div>
        </RouterView>
      </main>
    </div>
    <AssistenteFlutuante :sem-botao="nova" />
    <ModalFeedback />
  </div>
</template>
