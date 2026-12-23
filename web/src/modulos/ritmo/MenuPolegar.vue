<script setup lang="ts">
// No celular, os lugares ficam embaixo, na altura do polegar.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSessaoStore } from '@/stores/sessao'
import { LUGARES, lugarDe, visiveis } from './lugares'

const sessao = useSessaoStore()
const rota = useRoute()
const atual = computed(() => lugarDe(rota.path)?.id ?? null)
const NO_POLEGAR = ['dizem', 'voltou', 'hoje', 'vem', 'combinado']
const itens = computed(() => LUGARES.filter((l) => NO_POLEGAR.includes(l.id)).map((l) => ({ ...l, para: visiveis(l.paginas, sessao.pode)[0]?.para })).filter((l) => l.para))
</script>

<template>
  <nav aria-label="Toqqi" data-barra-fixa class="menu-ritmo fixed inset-x-0 bottom-0 z-30 flex h-[calc(66px+env(safe-area-inset-bottom))] items-start justify-between bg-[var(--dia)] px-3 pt-1.5 text-[clamp(12px,3.9vw,14.5px)] font-semibold leading-5 print:hidden">
    <RouterLink
      v-for="l in itens"
      :key="l.id"
      :to="l.para!"
      class="flex h-[46px] items-center whitespace-nowrap rounded-full px-2.5"
      :class="l.id === atual ? 'bg-[var(--coral)] text-[var(--tinta)]' : 'text-[var(--sombra)]'"
      :aria-current="l.id === atual ? 'page' : undefined"
      :data-lugar="l.id"
    >{{ l.curto }}</RouterLink>
  </nav>
</template>
