<script setup lang="ts">
// Uma carinha. Laranja, só quem precisa de um toque (ou voltou depois de um). O nome vem de quem a usa.
import { computed } from 'vue'
import { boca, type Humor } from './humor'

const props = withDefaults(
  defineProps<{
    humor: Humor
    lado?: number
    laranja?: boolean
    /** Cada um pisca na sua hora. */
    semente?: number
  }>(),
  { lado: 104, semente: 0 },
)
const fechado = (x: number) => `M${x - 6.5} 49q6.5 5.5 13 0`
const dorme = computed(() => props.humor === 'dormindo')
const fecha = computed(() => dorme.value || props.humor === 'cobre')
const pisca = computed(() => fecha.value || props.humor === 'pisca')
const espera = computed(() => `-${(((props.semente * 0.618) % 1) * 6).toFixed(2)}s`)
const riso = computed(() => (dorme.value ? 'M47 62H53' : boca(typeof props.humor === 'number' ? props.humor : 1)))
</script>

<template>
  <svg class="rosto" :class="{ laranja }" :width="lado" :height="lado" viewBox="0 0 100 100" aria-hidden="true">
    <circle cx="50" cy="50" r="50" />
    <g class="olhar">
      <g class="olhos" :style="{ animationDelay: espera }">
        <path :d="fecha ? fechado(33) : 'M33 49h.01'" :stroke-width="fecha ? 5 : 10.4" />
        <path :d="pisca ? fechado(67) : 'M67 49h.01'" :stroke-width="pisca ? 5 : 10.4" />
      </g>
      <path :d="riso" stroke-width="5" />
    </g>
  </svg>
</template>
