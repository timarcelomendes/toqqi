<script setup lang="ts">
// Entrar, criar conta e as páginas soltas (termos, aceite, decidir), no visual "cara a cara" (docs/cara-a-cara.md): sem
// cartão, uma coluna no meio. Onde a pessoa entra, a carinha do Toqqi recebe: acompanha o que se escreve, fecha os olhos na
// senha, espia com um olho se a senha está à mostra e fica triste quando algo não deu certo.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BotaoTema from '@/components/app/BotaoTema.vue'
import Cara from '@/modulos/cara/Cara.vue'
import LogoToqqi from '@/modulos/cara/LogoToqqi.vue'
import type { Humor } from '@/modulos/cara/humor'
import { usarCara } from '@/modulos/cara/usarCara'

usarCara()
const rota = useRoute()
const largo = computed(() => rota.name === 'termos' || rota.name === 'privacidade')
const medio = computed(() => rota.name === 'aceite' || rota.name === 'decidir')
const COM_CARINHA = ['entrar', 'cadastro', 'confirmar-email', 'esqueci-senha', 'redefinir-senha', 'pedir-acesso']
const comCarinha = computed(() => COM_CARINHA.includes(String(rota.name)))

const caixa = ref<HTMLElement | null>(null)
const humor = ref<Humor>(1)
const olhar = ref(0)
const olhaBaixo = ref(false)

function ler() {
  const el = document.activeElement
  const campo = el instanceof HTMLInputElement && caixa.value?.contains(el) && !['checkbox', 'radio'].includes(el.type) ? el : null
  const senha = !!campo?.autocomplete?.includes('password')
  olhaBaixo.value = !!campo && !senha
  olhar.value = campo && !senha ? Math.min(1, campo.value.length / 26) * 2 - 1 : 0
  const errado = !!caixa.value?.querySelector('[role="alert"], [aria-invalid="true"], [data-triste]')
  humor.value = senha ? (campo!.type === 'password' ? 'cobre' : 'pisca') : errado ? -0.65 : 1
}
let vigia: MutationObserver | null = null
onMounted(() => {
  ler()
  if (!caixa.value || typeof MutationObserver === 'undefined') return
  vigia = new MutationObserver(ler)
  vigia.observe(caixa.value, { subtree: true, childList: true, attributes: true, attributeFilter: ['aria-invalid', 'type'] })
})
onBeforeUnmount(() => vigia?.disconnect())
watch(() => rota.name, () => nextTick(ler))
const aoSair = () => setTimeout(ler, 0)
</script>

<template>
  <div class="acesso relative flex min-h-dvh flex-col">
    <header class="flex items-center justify-between px-5 py-5 sm:px-8">
      <!-- Link comum (não RouterLink): a raiz é a página do site, fora do app (src/entrada.ts). -->
      <a href="/" class="rounded-lg" aria-label="Toqqi, página inicial"><LogoToqqi /></a>
      <BotaoTema />
    </header>

    <main id="conteudo" class="flex flex-1 items-start justify-center px-5 pb-14 pt-2" :class="{ 'sm:items-center': !largo }">
      <div ref="caixa" class="w-full" :class="[largo ? 'max-w-3xl' : medio ? 'max-w-lg' : 'max-w-[400px]', { 'com-carinha': comCarinha }]" @focusin="ler" @focusout="aoSair" @input="ler">
        <Cara
          v-if="comCarinha"
          class="mx-auto mb-5"
          :humor="humor"
          :lado="96"
          laranja
          data-carinha
          :style="{ '--ox': `${olhar * 9}px`, '--oy': olhaBaixo ? '8px' : '0px' }"
        />
        <RouterView />
      </div>
    </main>

    <footer class="flex flex-wrap items-center justify-center gap-x-5 gap-y-1 px-4 pb-7 text-sm text-texto-fraco">
      <span>© {{ new Date().getFullYear() }} Toqqi</span>
      <RouterLink to="/termos" class="hover:text-texto hover:underline">Termos de uso</RouterLink>
      <RouterLink to="/privacidade" class="hover:text-texto hover:underline">Privacidade</RouterLink>
    </footer>
  </div>
</template>

<style scoped>
/* Os campos e botões de sempre, com a cara das telas novas: grandes, redondos e sem borda. */
.com-carinha :deep(h1) { font-size: 32px; line-height: 38px; letter-spacing: -0.035em; text-wrap: balance; }
.com-carinha :deep([data-cabecalho]) { text-align: center; }
.com-carinha :deep(:is(input:not([type='checkbox']), select)) { height: 54px; border-radius: 18px; border-color: transparent; background: var(--nevoa); padding-left: 18px; font-size: 16px; }
.com-carinha :deep(input[aria-invalid='true']) { border-color: var(--t-erro); }
.com-carinha :deep(input:not([type='checkbox']):focus) { border-color: var(--coral); background: var(--fundo); }
.com-carinha :deep(:is(form button[type='submit'], [data-botao-google])) { height: 58px; border-radius: 999px; }
.com-carinha :deep(form button[type='submit']) { background: var(--coral); color: #fff !important; font-size: 19px; font-weight: 700; letter-spacing: -0.015em; }
.com-carinha :deep([data-botao-google]) { font-size: 17px; }
.com-carinha :deep(.rodape-acesso) { border-top: 0; padding-top: 0; }
</style>
