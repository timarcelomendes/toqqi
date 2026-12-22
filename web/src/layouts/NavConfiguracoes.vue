<script setup lang="ts">
// 22/12/2026: um menu só para as Configurações (antes eram abas em cima e outra fileira embaixo). No computador largo, a
// lista fica ao lado do conteúdo, em três grupos; em telas menores, um botão com a página atual abre a mesma lista.
import { computed, nextTick, ref, useId, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ChevronDown } from 'lucide-vue-next'
import { useSessaoStore } from '@/stores/sessao'
import { usarPedidosAcesso } from '@/composables/pedidosAcesso'
import { configuracaoAtiva, filtrarConfiguracoes } from './navegacao'

const sessao = useSessaoStore()
const rota = useRoute()
const pedidos = usarPedidosAcesso()
const id = useId()

const grupos = computed(() => filtrarConfiguracoes(sessao.pode, sessao.admin))
const atual = computed(() => configuracaoAtiva(rota.path))

const aberta = ref(false)
const botao = ref<HTMLButtonElement | null>(null)
watch(() => rota.path, () => (aberta.value = false))
async function fechar() {
  if (!aberta.value) return
  aberta.value = false
  await nextTick()
  botao.value?.focus()
}
</script>

<template>
  <nav aria-label="Configurações" class="print:hidden" data-nav-configuracoes @keydown.esc="fechar">
    <button
      ref="botao"
      type="button"
      class="flex min-h-12 w-full items-center justify-between gap-3 rounded-xl border border-borda-forte bg-superficie px-4 text-left xl:hidden"
      :aria-expanded="aberta"
      :aria-controls="`${id}-lista`"
      data-abrir-configuracoes
      @click="aberta = !aberta"
    >
      <span class="truncate text-texto-suave">Configurações: <strong class="text-texto">{{ atual?.rotulo }}</strong></span>
      <ChevronDown class="size-5 shrink-0 text-texto-suave transition-transform motion-reduce:transition-none" :class="aberta ? 'rotate-180' : ''" aria-hidden="true" />
    </button>
    <div
      :id="`${id}-lista`"
      class="gap-x-6 gap-y-5 xl:mt-0 xl:flex xl:flex-col xl:border-0 xl:bg-transparent xl:p-0"
      :class="aberta ? 'mt-2 grid rounded-xl border border-borda bg-superficie p-3 sm:grid-cols-3' : 'hidden'"
    >
      <div v-for="(g, i) in grupos" :key="g.rotulo">
        <p :id="`${id}-g${i}`" class="px-3 pb-1 text-sm text-texto-suave">{{ g.rotulo }}</p>
        <ul :aria-labelledby="`${id}-g${i}`" class="flex flex-col gap-0.5">
          <li v-for="p in g.paginas" :key="p.para">
            <RouterLink
              :to="p.para"
              class="flex min-h-11 items-center justify-between gap-2 rounded-lg px-3 text-sm font-semibold transition-colors xl:min-h-9"
              :class="p.para === atual?.para ? 'bg-marca-suave text-marca-texto' : 'text-texto hover:bg-superficie-2'"
              :aria-current="p.para === atual?.para ? 'page' : undefined"
            >
              {{ p.rotulo }}
              <span v-if="p.para === '/equipe' && pedidos.total.value > 0" class="min-w-5 rounded-full bg-marca-forte px-1.5 text-center text-xs font-bold text-white" data-contador-configuracao><span aria-hidden="true">{{ pedidos.total.value }}</span><span class="sr-only">{{ pedidos.total.value === 1 ? '1 pedido de acesso' : `${pedidos.total.value} pedidos de acesso` }}</span></span>
            </RouterLink>
          </li>
        </ul>
      </div>
    </div>
  </nav>
</template>
