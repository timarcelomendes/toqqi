<script setup lang="ts">
// A moldura das telas novas (docs/cara-a-cara.md): o menu em cima (embaixo, no celular) e a tela. As páginas ainda não
// redesenhadas aparecem aqui dentro como eram, com as cores novas (cara.css).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter, type RouteLocationNormalizedLoaded } from 'vue-router'
import { useSessaoStore } from '@/stores/sessao'
import AvisoCobranca from '@/components/app/AvisoCobranca.vue'
import { configuracaoAtiva } from '@/layouts/navegacao'
import NavConfiguracoes from '@/layouts/NavConfiguracoes.vue'
import AssistenteFlutuante from '@/modulos/assistente/AssistenteFlutuante.vue'
import ModalFeedback from '@/modulos/feedback/ModalFeedback.vue'
import FaixaExemplo from '@/modulos/inicio/FaixaExemplo.vue'
import { usarModoExemplo } from '@/modulos/inicio/modoExemplo'
import { instalacaoGuardada } from '@/modulos/integracoes/instalacaoBling'
import MaisDetalhes from './MaisDetalhes.vue'
import MenuAbas from './MenuAbas.vue'
import MenuTopo from './MenuTopo.vue'
import { querProcurar } from './busca'
import { lugarDe, lugaresDe, type IdLugar } from './lugares'
import { usarCara } from './usarCara'

const sessao = useSessaoStore()
const rota = useRoute()
const router = useRouter()
const { ativo: modoExemplo, desligar: sairDoExemplo } = usarModoExemplo()
usarCara()

function aoVoltarParaAba() {
  if (document.visibilityState === 'visible') void sessao.recarregarSeAntiga()
}
onMounted(() => {
  document.addEventListener('visibilitychange', aoVoltarParaAba)
  if (sessao.admin && instalacaoGuardada()) void router.push('/conectar/bling')
})
onBeforeUnmount(() => document.removeEventListener('visibilitychange', aoVoltarParaAba))

const nome = computed(() => String(rota.name ?? ''))
const NOVAS = ['inicio', 'empresa', 'clientes', 'contar', 'contando', 'imas', 'se-alguem-sair', 'disseram', 'pesquisa', 'voltaram']
const nova = computed(() => NOVAS.includes(nome.value))
const emConfiguracoes = computed(() => !!configuracaoAtiva(rota.path))
const lugares = computed(() => lugaresDe(sessao.pode))
/** A tela de um cliente fica no lugar de onde se veio. */
const aqui = ref<IdLugar | null>(null)
watch(() => rota.path, (caminho) => (aqui.value = nome.value === 'empresa' ? (aqui.value ?? 'clientes') : (lugarDe(caminho)?.id ?? null)), { immediate: true })
/** De um cliente ou de um formulário direto para outro, a tela monta de novo. */
const chaveDe = (r: RouteLocationNormalizedLoaded) => (['empresa', 'formulario', 'contando'].includes(String(r.name)) ? `${String(r.name)}-${String(r.params.id)}` : undefined)
const daPagina = computed(() => (nova.value || emConfiguracoes.value ? null : lugarDe(rota.path)))

// ---- procurar, com "/" de qualquer tela, menos no meio de um texto ----
function procurar() {
  querProcurar.value = true
  void router.push('/clientes')
}
function atalho(e: KeyboardEvent) {
  if (e.key !== '/' || e.ctrlKey || e.metaKey || e.altKey || !sessao.pode('contatos.ver')) return
  if ((e.target as HTMLElement | null)?.closest('input, textarea, select, [contenteditable="true"], [role="dialog"]')) return
  e.preventDefault()
  procurar()
}
onMounted(() => window.addEventListener('keydown', atalho))
onBeforeUnmount(() => window.removeEventListener('keydown', atalho))

// ---- as carinhas olham para o mouse ----
const raiz = ref<HTMLElement | null>(null)
const parado = !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches || !window.matchMedia?.('(hover: hover)').matches
function olhar(e: MouseEvent) {
  const el = raiz.value
  if (!el || parado || !nova.value) return
  const alvo = (el.querySelector('[data-roda]') ?? el).getBoundingClientRect()
  const x = e.clientX - (alvo.left + alvo.width / 2)
  const y = e.clientY - (alvo.top + 52)
  const longe = Math.hypot(x, y) || 1
  const anda = Math.min(1, longe / 260) * 5.5
  el.style.setProperty('--ox', `${((x / longe) * anda).toFixed(1)}px`)
  el.style.setProperty('--oy', `${((y / longe) * anda).toFixed(1)}px`)
}
</script>

<template>
  <div ref="raiz" class="min-h-dvh bg-[var(--fundo)]" data-cara @mousemove="olhar">
    <a href="#conteudo" class="sr-only z-[70] rounded-lg bg-superficie px-4 py-2 font-semibold focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Pular para o conteúdo</a>
    <AvisoCobranca />
    <MenuTopo :lugares="lugares" :aqui="aqui" @procurar="procurar" />
    <main id="conteudo" tabindex="-1" class="focus:outline-none">
      <RouterView v-slot="{ Component, route: atual }">
        <component :is="Component" v-if="nova" :key="chaveDe(atual)" />
        <div v-else class="mx-auto w-full px-5 pt-4 min-[720px]:px-10 min-[720px]:pt-6" :class="atual.meta.larguraTotal ? '' : 'max-w-[80rem]'" data-de-sempre>
          <MaisDetalhes v-if="daPagina" :lugar="daPagina.id" :aqui="rota.path" class="mb-6" />
          <FaixaExemplo v-if="modoExemplo && nome === 'painel'" @voltar="sairDoExemplo" />
          <div :class="emConfiguracoes ? 'flex flex-col gap-6 xl:grid xl:grid-cols-[13rem_minmax(0,1fr)] xl:items-start xl:gap-12' : ''">
            <NavConfiguracoes v-if="emConfiguracoes" class="xl:sticky xl:top-24" />
            <div class="min-w-0"><component :is="Component" :key="chaveDe(atual)" /></div>
          </div>
        </div>
      </RouterView>
    </main>
    <div class="c-pe" />
    <MenuAbas :lugares="lugares" :aqui="aqui" />
    <AssistenteFlutuante :sem-botao="nova" />
    <ModalFeedback />
  </div>
</template>
