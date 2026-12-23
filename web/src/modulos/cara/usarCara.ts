// Liga as cores do visual novo (cara.css) na página toda, porque janelas e avisos ficam fora da moldura, e pinta a barra do
// navegador, no celular, com o fundo da tela. Quem sai devolve como estava, a não ser que outra tela nova já tenha entrado.
import { onBeforeUnmount, watch } from 'vue'
import { useTema } from '@/composables/tema'
import './cara.css'

const FUNDO = { claro: '#ffffff', escuro: '#171315' }
let telas = 0
let deAntes: string | null = null

export function usarCara() {
  const { tema } = useTema()
  const barra = document.querySelector('meta[name="theme-color"]')
  if (!telas++) deAntes = barra?.getAttribute('content') ?? null
  document.documentElement.classList.add('cara')
  watch(tema, (t) => barra?.setAttribute('content', FUNDO[t]), { immediate: true })
  onBeforeUnmount(() => {
    if (--telas) return
    document.documentElement.classList.remove('cara')
    if (deAntes) barra?.setAttribute('content', deAntes)
  })
}
