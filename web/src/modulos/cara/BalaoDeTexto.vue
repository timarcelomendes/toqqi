<script setup lang="ts">
// O balão rosa em que se escreve: cresce com o texto, até caber na tela. `antes`: a saudação de cada um, que não se muda.
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

defineProps<{ rotulo: string; antes?: string; max?: number; dica?: string; desabilitado?: boolean }>()
const texto = defineModel<string>({ required: true })
const caixa = ref<HTMLTextAreaElement | null>(null)
function ajustar() {
  const el = caixa.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 340)}px`
}
watch(texto, () => void nextTick(ajustar))
onMounted(() => {
  ajustar()
  void document.fonts?.ready.then(ajustar)
  window.addEventListener('resize', ajustar)
})
onBeforeUnmount(() => window.removeEventListener('resize', ajustar))
defineExpose({ focar: () => caixa.value?.focus() })
</script>

<template>
  <div class="balao">
    <p v-if="antes" class="antes">{{ antes }}</p>
    <textarea ref="caixa" v-model="texto" rows="2" :maxlength="max ?? 1200" :aria-label="rotulo" :placeholder="dica" :disabled="desabilitado" data-balao />
  </div>
</template>

<style scoped>
.balao { padding: 18px 24px; border-radius: 28px 28px 8px; background: var(--rosa); text-align: left; }
.balao:focus-within { box-shadow: 0 0 0 2.5px var(--coral); }
.antes { opacity: 0.62; }
.balao textarea { display: block; width: 100%; padding: 0; border: 0; background: none; color: inherit; font: inherit; line-height: 25px; resize: none; overflow: auto; outline: none !important; }
.balao textarea::placeholder { color: var(--sombra); opacity: 1; }
.balao textarea:disabled { opacity: 1; -webkit-text-fill-color: currentcolor; }
@media (max-width: 719.98px) { .balao { padding: 16px 20px; } }
</style>
