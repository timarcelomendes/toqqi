<script setup lang="ts">
// A resposta de um cliente: a curva da boca é a nota.
import { computed } from 'vue'
import { boca } from './tempo'

const props = withDefaults(defineProps<{ nota: number; largura?: number; traco?: number; cor?: string }>(), { largura: 40, traco: 5, cor: 'var(--luz)' })
const alta = computed(() => Math.round(props.largura * 0.65))
</script>

<template>
  <svg aria-hidden="true" class="shrink-0" :width="largura" :height="alta" :viewBox="`${-largura / 2} ${-alta / 2} ${largura} ${alta}`">
    <path :d="boca(nota, largura * 0.84)" fill="none" :stroke="cor" :stroke-width="traco" stroke-linecap="round" />
  </svg>
</template>
