import { onBeforeUnmount, onMounted, ref, type Ref } from 'vue'

/**
 * Barras de salvar presas ao rodapé da tela (marcadas com `data-barra-fixa`, como a de Configurações › Empresa): quanto
 * o botão e o painel do assistente sobem para não cobrir os botões delas. Só conta a barra encostada no rodapé; a que
 * está no meio do conteúdo (página curta, ou rolada até o fim) não cobre o canto.
 */
export function useFolgaDasBarras(): Ref<number> {
  const folga = ref(0)
  let quadro: number | null = null
  let observador: MutationObserver | null = null

  const proximoQuadro = (f: () => void): number =>
    typeof window.requestAnimationFrame === 'function' ? window.requestAnimationFrame(f) : window.setTimeout(f, 16)

  function medir() {
    quadro = null
    // de baixo para cima: no visual novo, no celular, a barra de salvar fica em cima da dos lugares
    const barras = [...document.querySelectorAll<HTMLElement>('[data-barra-fixa]')].map((el) => el.getBoundingClientRect()).filter((r) => r.height > 0)
    let base = window.innerHeight
    for (const r of barras.sort((a, b) => b.bottom - a.bottom)) if (r.top < base && r.bottom >= base - 48) base = r.top
    const altura = Math.ceil(window.innerHeight - base)
    if (altura !== folga.value) folga.value = altura
  }
  function agendar() {
    if (quadro === null) quadro = proximoQuadro(medir)
  }

  onMounted(() => {
    agendar()
    window.addEventListener('scroll', agendar, { passive: true })
    window.addEventListener('resize', agendar)
    // A barra entra com uma transição (de baixo para cima): mede de novo quando ela termina.
    document.addEventListener('transitionend', agendar, true)
    if (typeof MutationObserver === 'function') {
      observador = new MutationObserver(agendar)
      observador.observe(document.getElementById('conteudo') ?? document.body, { childList: true, subtree: true })
    }
  })
  onBeforeUnmount(() => {
    window.removeEventListener('scroll', agendar)
    window.removeEventListener('resize', agendar)
    document.removeEventListener('transitionend', agendar, true)
    observador?.disconnect()
    if (quadro !== null) {
      if (typeof window.cancelAnimationFrame === 'function') window.cancelAnimationFrame(quadro)
      window.clearTimeout(quadro)
    }
  })

  return folga
}
