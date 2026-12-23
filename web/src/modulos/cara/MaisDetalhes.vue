<script setup lang="ts">
// As páginas de sempre, com mais detalhes: embaixo das telas simples, em voz baixa, e no alto das próprias páginas (`aqui`).
import { computed } from 'vue'
import { useSessaoStore } from '@/stores/sessao'
import { LUGARES, paginaDe, paginasDe, type IdLugar } from './lugares'

const props = defineProps<{ lugar: IdLugar; aqui?: string }>()
const sessao = useSessaoStore()
const lugar = computed(() => LUGARES.find((l) => l.id === props.lugar)!)
const paginas = computed(() => paginasDe(lugar.value, sessao.pode))
const atual = computed(() => (props.aqui ? paginaDe(lugar.value, props.aqui) : null))
</script>

<template>
  <nav v-if="paginas.length" class="flex flex-wrap gap-x-7 text-[14.5px] font-semibold text-[var(--sombra)]" :class="aqui ? '' : 'mt-20 justify-center px-5'" :aria-label="`Mais em ${lugar.nome}`" data-mais-detalhes>
    <RouterLink v-for="p in paginas" :key="p.para" :to="p.para" class="inline-flex min-h-11 items-center transition-colors hover:text-[var(--tinta)]" :class="p.para === atual?.para ? 'font-bold text-[var(--tinta)]' : ''" :aria-current="p.para === atual?.para ? 'page' : undefined">{{ p.rotulo }}</RouterLink>
  </nav>
</template>
