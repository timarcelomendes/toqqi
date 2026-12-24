<script setup lang="ts">
// Um número no meio da frase ("o preço sobe [6]%"): escreve-se em cima dele, com vírgula ou ponto.
import { computed, ref, watch } from 'vue'

const props = withDefaults(defineProps<{ rotulo: string; max?: number }>(), { max: 100 })
const valor = defineModel<number>({ required: true })
const comoTexto = (n: number) => n.toLocaleString('pt-BR', { maximumFractionDigits: 2 })
const escrito = ref(comoTexto(valor.value))
watch(valor, (n) => lido(escrito.value) !== n && (escrito.value = comoTexto(n)))
const lido = (s: string) => Number(s.replace(',', '.'))
const largura = computed(() => `${Math.max(1, escrito.value.length) * 0.62 + 0.06}em`)
function mudar(e: Event) {
  const limpo = (e.target as HTMLInputElement).value.replace(/[^\d.,]/g, '').slice(0, 5)
  escrito.value = (e.target as HTMLInputElement).value = limpo
  const n = lido(limpo)
  if (n > 0 && n <= props.max) valor.value = Math.round(n * 100) / 100
}
/** Vazio ou fora do limite: volta ao último número que valia. */
const conferir = () => (escrito.value = comoTexto(valor.value))
</script>

<template>
  <input class="c-palavra numero" type="text" inputmode="decimal" autocomplete="off" :aria-label="rotulo" :value="escrito" :style="{ width: largura }" @input="mudar" @blur="conferir" @focus="($event.target as HTMLInputElement).select()" @keydown.enter="($event.target as HTMLInputElement).blur()" />
</template>

<style scoped>
.numero { padding: 0; border: 0; border-radius: 0 !important; background: linear-gradient(var(--risco), var(--risco)) 0 calc(100% - 1px) / 100% 1.5px no-repeat; font: inherit; line-height: inherit; letter-spacing: inherit; text-align: center; text-decoration: none; outline: none !important; }
.numero:hover, .numero:focus { background-image: linear-gradient(var(--coral), var(--coral)); }
</style>
