<script setup lang="ts">
// 20/12/2026: as páginas da seção do menu, em abas no topo da tela (ex.: Início › Visão geral, Decisões, Planos de
// ação). Só aparece quando a seção tem mais de uma página que a pessoa pode ver. Os números (decisões, pedidos de
// acesso) vêm dos mesmos lugares da barra lateral.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSessaoStore } from '@/stores/sessao'
import { usarDecisoes } from '@/composables/decisoes'
import { usarPedidosAcesso } from '@/composables/pedidosAcesso'
import { configuracaoAtiva, filtrarSecoes, paginaAtiva, rotuloAba, type ItemNavegacao } from './navegacao'

const sessao = useSessaoStore()
const rota = useRoute()
const decisoes = usarDecisoes()
const pedidos = usarPedidosAcesso()

const atual = computed(() => {
  for (const s of filtrarSecoes(sessao.pode, sessao.superadmin, sessao.admin)) {
    const p = paginaAtiva(s, rota.path, rota.query)
    if (p) return { secao: s, pagina: p }
  }
  return null
})
const mostrar = computed(() => !!atual.value && atual.value.secao.visiveis.length > 1 && !rota.meta.larguraTotal && !configuracaoAtiva(rota.path)) // nas Configurações, o menu é o NavConfiguracoes

function contagem(i: ItemNavegacao): number {
  if (i.contador === 'decisoes') return decisoes.resumo.value?.pendentes ?? 0
  if (i.contador === 'pedidosAcesso') return pedidos.total.value
  return 0
}
</script>

<template>
  <nav v-if="mostrar && atual" :aria-label="atual.secao.rotulo" class="-mx-1 mb-6 overflow-x-auto px-1 print:hidden" data-abas-secao>
    <ul class="flex w-max gap-1 rounded-xl bg-superficie-2 p-1">
      <li v-for="p in atual.secao.visiveis" :key="p.para">
        <RouterLink
          :to="p.para"
          class="flex items-center gap-2 whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-semibold transition-colors"
          :class="p === atual.pagina ? 'bg-superficie text-texto shadow-sm' : 'text-texto-suave hover:text-texto'"
          :aria-current="p === atual.pagina ? 'page' : undefined"
        >
          {{ rotuloAba(atual.secao, p) }}
          <span v-if="contagem(p) > 0" class="min-w-5 rounded-full bg-marca-forte px-1.5 text-center text-xs font-bold text-white" data-contador-aba>{{ contagem(p) }}</span>
        </RouterLink>
      </li>
    </ul>
  </nav>
</template>
