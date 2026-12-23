<script setup lang="ts">
// A conversa com o cliente: o que ele disse, com a carinha da nota, e o que fizemos.
import { computed, ref } from 'vue'
import Cara from './Cara.vue'
import type { Fala } from './historia'

const props = defineProps<{ falas: Fala[] }>()
const CABEM = 6
const todas = ref(false)
const mostra = computed(() => (todas.value || props.falas.length <= CABEM + 1 ? props.falas : props.falas.slice(0, CABEM)))
</script>

<template>
  <ol class="papo" data-conversa>
    <li v-for="(f, i) in mostra" :key="f.chave" :class="f.lado">
      <template v-if="f.lado === 'dele'">
        <Cara class="mb-[26px]" :humor="f.humor ?? 0.3" :lado="40" :semente="i" />
        <div class="min-w-0"><p class="texto">{{ f.texto }}</p><p class="c-leg ml-5 !mt-[5px]">{{ f.leg }}</p></div>
      </template>
      <template v-else><p class="texto">{{ f.texto }}</p><p v-if="f.leg" class="c-leg mr-5 !mt-[5px]">{{ f.leg }}</p></template>
    </li>
  </ol>
  <button v-if="mostra.length < falas.length" type="button" class="c-liga mt-6 min-h-11" @click="todas = true">Ver toda a conversa</button>
</template>

<style scoped>
.papo { display: flex; flex-direction: column; gap: 22px; text-align: left; }
.texto { overflow-wrap: anywhere; }
.dele { display: flex; align-items: flex-end; gap: 12px; max-width: min(100%, 460px); }
.dele .texto { padding: 13px 20px; border-radius: 24px 24px 24px 8px; background: var(--nevoa); }
.nosso { align-self: flex-end; max-width: min(86%, 430px); text-align: right; }
.nosso .texto { padding: 13px 20px; border-radius: 24px 24px 8px; background: var(--rosa); text-align: left; }
.meio { align-self: center; color: var(--sombra); text-align: center; }
.meio .c-leg { margin-right: 0; }
</style>
