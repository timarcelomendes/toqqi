<script setup lang="ts">
// Um dia no meio da frase ("a partir de [10 de janeiro]"): tocar nele abre o calendário do próprio aparelho.
import { ref } from 'vue'

defineProps<{ rotulo: string; texto: string; min?: string; max?: string }>()
const valor = defineModel<string>({ required: true })
const campo = ref<HTMLInputElement | null>(null)
function abrir() {
  try {
    campo.value?.showPicker?.()
  } catch {
    /* sem calendário próprio: o campo de data comum */
  }
}
const mudar = (e: Event) => (e.target as HTMLInputElement).value && (valor.value = (e.target as HTMLInputElement).value)
</script>

<template>
  <span class="c-palavra dia"><span aria-hidden="true">{{ texto }}</span><input ref="campo" type="date" :aria-label="rotulo" :value="valor" :min="min" :max="max" @click="abrir" @change="mudar" /></span>
</template>

<style scoped>
.dia { position: relative; display: inline-block; white-space: nowrap; }
.dia input { position: absolute; inset: -6px 0; width: 100%; min-width: 0; opacity: 0; cursor: pointer; }
.dia:focus-within { outline: 2.5px solid var(--coral); outline-offset: 4px; border-radius: 8px; }
</style>
