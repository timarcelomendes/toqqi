<script setup lang="ts">
// Entrar, criar conta e as páginas soltas (termos, aceite, decidir), no visual "cara a cara" (docs/cara-a-cara.md): sem
// cartão, uma coluna no meio. Onde a pessoa entra, a carinha do Toqqi recebe: acompanha o que se escreve, fecha os olhos na
// senha, espia com um olho se a senha está à mostra e fica triste quando algo não deu certo.
// Tudo cabe na tela sem rolar (25/12/2026): no computador, a carinha e o título de um lado e o formulário do outro; no
// celular, a carinha sobe para a linha do logo.
import { computed, nextTick, onBeforeUnmount, onMounted, provide, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import BotaoTema from '@/components/app/BotaoTema.vue'
import Cara from '@/modulos/cara/Cara.vue'
import LogoToqqi from '@/modulos/cara/LogoToqqi.vue'
import type { Humor } from '@/modulos/cara/humor'
import { usarCara } from '@/modulos/cara/usarCara'
import { RECEPCAO } from './recepcao'

usarCara()
const rota = useRoute()
const largo = computed(() => rota.name === 'termos' || rota.name === 'privacidade')
const medio = computed(() => rota.name === 'aceite' || rota.name === 'decidir')
const COM_CARINHA = ['entrar', 'cadastro', 'confirmar-email', 'esqueci-senha', 'redefinir-senha', 'pedir-acesso']
const comCarinha = computed(() => COM_CARINHA.includes(String(rota.name)))

const caixa = ref<HTMLElement | null>(null)
/** Onde o título de cada tela aparece: embaixo da carinha (CabecalhoAcesso). */
const recepcao = ref<HTMLElement | null>(null)
provide(RECEPCAO, recepcao)
const humor = ref<Humor>(1)
const olhar = ref({ x: 0, y: 0 })
const entre = (v: number) => Math.max(-1, Math.min(1, v))

/** Para onde olhar: a ponta do que se escreve, vista de onde a carinha está. */
function mirar(campo: HTMLInputElement) {
  const rosto = caixa.value!.querySelector('[data-carinha]')?.getBoundingClientRect()
  const c = campo.getBoundingClientRect()
  if (!rosto) return { x: 0, y: 0 }
  const x = c.left + c.width * Math.min(1, campo.value.length / 26) - (rosto.left + rosto.width / 2)
  const y = c.top + c.height / 2 - (rosto.top + rosto.height / 2)
  return { x: entre(x / 180), y: entre(y / 180) }
}

function ler() {
  const el = document.activeElement
  const campo = el instanceof HTMLInputElement && caixa.value?.contains(el) && !['checkbox', 'radio'].includes(el.type) ? el : null
  const senha = !!campo?.autocomplete?.includes('password')
  olhar.value = campo && !senha ? mirar(campo) : { x: 0, y: 0 }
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
    <header class="flex items-center justify-between px-5 py-4 sm:px-8 sm:py-5">
      <!-- Link comum (não RouterLink): a raiz é a página do site, fora do app (src/entrada.ts). -->
      <a href="/" class="rounded-lg" aria-label="Toqqi, página inicial"><LogoToqqi /></a>
      <BotaoTema />
    </header>

    <main id="conteudo" class="flex flex-1 items-start justify-center px-5 pb-4 pt-2 sm:pb-6" :class="{ 'sm:items-center': !largo }">
      <div ref="caixa" class="w-full" :class="[largo ? 'max-w-3xl' : medio ? 'max-w-lg' : 'max-w-[400px] lg:max-w-[1000px]', { 'com-carinha': comCarinha }]" @focusin="ler" @focusout="aoSair" @input="ler">
        <div v-if="comCarinha" class="recebe">
          <Cara class="carinha mx-auto" :humor="humor" :lado="72" laranja data-carinha :style="{ '--ox': `${olhar.x * 9}px`, '--oy': `${olhar.y * 8}px` }" />
          <div ref="recepcao" />
        </div>
        <div class="min-w-0"><RouterView /></div>
      </div>
    </main>

    <footer class="flex flex-wrap items-center justify-center gap-x-5 gap-y-1 px-4 pb-3 text-sm sm:pb-5 text-texto-fraco">
      <span>© {{ new Date().getFullYear() }} Toqqi</span>
      <RouterLink to="/termos" class="hover:text-texto hover:underline">Termos de uso</RouterLink>
      <RouterLink to="/privacidade" class="hover:text-texto hover:underline">Privacidade</RouterLink>
    </footer>
  </div>
</template>

<style scoped>
/* Os campos e botões de sempre, com a cara das telas novas: grandes, redondos e sem borda. */
.recebe { margin-bottom: 20px; text-align: center; }
.com-carinha :deep(h1) { font-size: 28px; line-height: 34px; letter-spacing: -0.035em; text-wrap: balance; }
.com-carinha :deep([data-cabecalho]) { margin: 12px 0 0; text-align: center; text-wrap: balance; }
.com-carinha :deep(:is(input:not([type='checkbox']), select)) { height: 50px; border-radius: 18px; border-color: transparent; background: var(--nevoa); padding-left: 18px; font-size: 16px; }
.com-carinha :deep(input[aria-invalid='true']) { border-color: var(--t-erro); }
.com-carinha :deep(input:not([type='checkbox']):focus) { border-color: var(--coral); background: var(--fundo); }
.com-carinha :deep(:is(form button[type='submit'], [data-botao-google])) { height: 54px; border-radius: 999px; }
.com-carinha :deep(form button[type='submit']) { background: var(--coral); color: #fff !important; font-size: 19px; font-weight: 700; letter-spacing: -0.015em; }
.com-carinha :deep([data-botao-google]) { font-size: 17px; }
.com-carinha :deep([data-divisor]) { margin-block: 12px; }
.com-carinha :deep(.rodape-acesso) { margin-top: 14px; border-top: 0; padding-top: 0; }

/* No celular a carinha usa a linha do logo, que está vazia no meio */
@media (max-width: 639px) {
  .recebe { margin: -58px 0 16px; }
  .carinha { width: 64px; height: 64px; }
}

@media (min-width: 640px) {
  .carinha { width: 104px; height: 104px; }
}

/* No computador, lado a lado: quem recebe à esquerda, o formulário à direita. Sem formulário (avisos), uma coluna no meio. */
@media (min-width: 1024px) {
  .com-carinha:has(form) { display: grid; grid-template-columns: minmax(0, 1fr) 440px; align-items: center; column-gap: 72px; }
  .com-carinha:has(form) .recebe { margin: 0; }
  .com-carinha:not(:has(form)) { max-width: 440px; }
  .carinha { width: 208px; height: 208px; }
  .com-carinha:not(:has(form)) .carinha { width: 144px; height: 144px; }
  .com-carinha :deep([data-cabecalho]) { margin-top: 28px; }
  .com-carinha:has(form) :deep(h1) { font-size: 44px; line-height: 50px; }
  .com-carinha:has(form) :deep([data-cabecalho] p) { margin-top: 10px; font-size: 18px; }
}
</style>
