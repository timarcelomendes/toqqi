<script setup lang="ts">
// A carinha da pesquisa, na cor da empresa. O mesmo desenho do app (modulos/cara), sem depender do CSS dele.
import { computed } from 'vue'
import { boca, type Humor } from '@/modulos/cara/humor'

const props = withDefaults(defineProps<{ humor: Humor; pele?: string; traco?: string }>(), { pele: 'var(--cor)', traco: 'var(--cor-texto)' })
const dorme = computed(() => props.humor === 'dormindo')
</script>

<template>
  <svg class="rosto-pesquisa block overflow-visible" viewBox="0 0 100 100" aria-hidden="true" :style="{ '--p': pele, '--t': traco }">
    <circle cx="50" cy="50" r="50" />
    <path :d="dorme ? 'M26.5 49q6.5 5.5 13 0' : 'M33 49h.01'" :stroke-width="dorme ? 5 : 10.4" />
    <path :d="dorme ? 'M60.5 49q6.5 5.5 13 0' : 'M67 49h.01'" :stroke-width="dorme ? 5 : 10.4" />
    <path class="boca" :d="dorme ? 'M47 62H53' : boca(typeof humor === 'number' ? humor : 1)" stroke-width="5" />
  </svg>
</template>

<style scoped>
.rosto-pesquisa circle { fill: var(--p); transition: fill 0.3s; }
.rosto-pesquisa path { fill: none; stroke: var(--t); stroke-linecap: round; transition: d 0.3s ease-out, stroke 0.3s; }
</style>
