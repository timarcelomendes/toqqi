// O tamanho da janela para as telas novas: abaixo de 900 px, as do celular; de 900 a 1200, as do computador encolhidas.
import { onBeforeUnmount, onMounted, ref, type ComponentPublicInstance } from 'vue'

export const LARGURA_CELULAR = 900
const LARGURA_CHEIA = 1200

export function usarTela() {
  const largura = ref(typeof window === 'undefined' ? 1440 : document.documentElement.clientWidth || window.innerWidth)
  const medir = () => (largura.value = document.documentElement.clientWidth || window.innerWidth)
  onMounted(() => {
    medir()
    window.addEventListener('resize', medir)
  })
  onBeforeUnmount(() => window.removeEventListener('resize', medir))
  return { largura }
}
export const ehCelular = (largura: number) => largura < LARGURA_CELULAR
/** Entre 900 e 1200 px, tudo encolhe junto em vez de quebrar. */
export const escalaDe = (largura: number) => (largura >= LARGURA_CHEIA || largura < LARGURA_CELULAR ? 1 : largura / LARGURA_CHEIA)

/** A altura de um bloco, acompanhando as mudanças dele: o que vem embaixo desce junto. `medir` vai no `:ref`. */
export function usarAltura() {
  const altura = ref(0)
  let olho: ResizeObserver | undefined
  function medir(el: Element | ComponentPublicInstance | null) {
    olho?.disconnect()
    olho = undefined
    if (!(el instanceof HTMLElement)) return
    altura.value = el.offsetHeight
    if (typeof ResizeObserver === 'undefined') return
    olho = new ResizeObserver(() => (altura.value = el.offsetHeight))
    olho.observe(el)
  }
  onBeforeUnmount(() => olho?.disconnect())
  return { altura, medir }
}
