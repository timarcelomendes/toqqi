<script setup lang="ts">
// Os últimos seis meses em barras, uma por compra. As mais baixas do que o normal vêm em laranja; a vazia é a que vem.
import type { SeisMeses } from './frases'

defineProps<{ meses: SeisMeses }>()
</script>

<template>
  <div class="barras" role="img" :aria-label="meses.resumo">
    <i v-for="b in meses.barras" :key="b.chave" :class="b.tipo" :style="{ height: `${b.altura}px` }" :title="b.dica" />
  </div>
  <p class="c-leg flex justify-between !mt-2.5"><span>{{ meses.de }}</span><span>{{ meses.ate }}</span></p>
</template>

<style scoped>
.barras { display: flex; align-items: flex-end; justify-content: space-between; height: 72px; }
.barras i { display: block; width: 10px; min-width: 4px; margin: 0 1px; border-radius: 5px; background: var(--risco); }
.barras .fraca { background: var(--coral); }
.barras .vem { background: none; box-shadow: inset 0 0 0 1.6px var(--risco); }
</style>
