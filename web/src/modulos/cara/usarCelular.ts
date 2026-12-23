// A tela é de celular? Uma consulta só, a mesma largura do cara.css.
import { ref, type Ref } from 'vue'

const consulta = typeof window === 'undefined' ? undefined : window.matchMedia?.('(max-width: 719.98px)')
const celular = ref(!!consulta?.matches)
consulta?.addEventListener?.('change', (e) => (celular.value = e.matches))

export const usarCelular = (): Readonly<Ref<boolean>> => celular
