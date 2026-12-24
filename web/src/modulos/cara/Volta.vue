<script setup lang="ts">
// A linha de cima das telas de dentro: "Voltar" e, ao lado, o que acabou de acontecer.
import { useRouter } from 'vue-router'

const props = defineProps<{ para: string; voz?: boolean }>()
const router = useRouter()
/** De onde se veio; quem abriu pelo endereço vai para `para`. */
function voltar() {
  if (window.history.state?.back) router.back()
  else void router.push(props.para)
}
</script>

<template>
  <div class="volta-linha">
    <button type="button" class="volta" :class="{ canto: voz }" aria-label="Voltar" data-voltar @click="voltar">
      <svg aria-hidden="true" width="8" height="14" viewBox="0 0 8 14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6.8 1.4L1.4 7l5.4 5.6" /></svg><span v-if="!voz">Voltar</span>
    </button>
    <p role="status" data-voz><slot /></p>
  </div>
</template>

<style scoped>
.volta-linha { position: relative; min-height: 35px; padding-top: 10px; color: var(--sombra); }
.volta-linha p { text-wrap: balance; }
.volta-linha p:empty { display: none; }
.volta { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; transition: color 0.2s; }
.volta:hover { color: var(--tinta); }
.volta::before { content: ''; position: absolute; inset: 0 auto auto 50%; width: 120px; height: 44px; transform: translateX(-50%); }
.canto { position: absolute; left: -4px; top: 0; justify-content: center; width: 32px; height: 44px; }
.canto::before { content: none; }
.canto + p { padding: 0 30px; }
</style>
