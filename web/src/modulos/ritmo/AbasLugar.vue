<script setup lang="ts">
// As telas de um lugar que ainda são mais de uma (Respostas, Painel, Relatórios), numa linha de palavras.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSessaoStore } from '@/stores/sessao'
import { CLIENTES, lugarDe, paginaDe, visiveis } from './lugares'

const sessao = useSessaoStore()
const rota = useRoute()
const paginas = computed(() => {
  const lugar = lugarDe(rota.path)
  const lista = lugar?.id === 'combinado' ? [] : (lugar?.paginas ?? (paginaDe(CLIENTES, rota.path) ? CLIENTES : []))
  return visiveis(lista, sessao.pode)
})
const atual = computed(() => paginaDe(paginas.value, rota.path))
</script>

<template>
  <nav v-if="paginas.length > 1 && !rota.meta.larguraTotal" aria-label="Neste lugar" class="mb-7 overflow-x-auto print:hidden" data-abas-lugar>
    <ul class="flex w-max gap-6">
      <li v-for="p in paginas" :key="p.para">
        <RouterLink
          :to="p.para"
          class="flex min-h-11 items-center gap-2 text-base font-semibold"
          :class="p === atual ? 'text-[var(--tinta)]' : 'text-[var(--sombra)] hover:text-[var(--tinta)]'"
          :aria-current="p === atual ? 'page' : undefined"
        ><i v-if="p === atual" aria-hidden="true" class="size-3 rounded-full bg-[var(--coral)]" />{{ p.rotulo }}</RouterLink>
      </li>
    </ul>
  </nav>
</template>
