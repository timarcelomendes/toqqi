// "Estou de cara nova": uma vez só, para quem já usava o Toqqi antes de o visual novo chegar a todas as contas. Quem chegou
// depois não vê. Pode sair do código quando passar de `ATE`.
import { computed, ref } from 'vue'
import { useSessaoStore } from '@/stores/sessao'

const CHAVE = 'toqqi.cara-nova'
const DESDE = Date.parse('2026-12-23T15:00:00Z')
const ATE = Date.parse('2027-03-01T03:00:00Z')

function jaViu(): boolean {
  try {
    return localStorage.getItem(CHAVE) === 'vista'
  } catch {
    return true // sem armazenamento, apareceria sempre
  }
}

export function usarCaraNova() {
  const sessao = useSessaoStore()
  const vista = ref(jaViu())
  /** O aceite dos termos diz desde quando a pessoa usa. */
  const deAntes = computed(() => Date.parse(sessao.usuario?.aceite?.aceito_em ?? '') < DESDE)
  const novidade = computed(() => !vista.value && deAntes.value && !sessao.conta?.demonstracao && Date.now() < ATE)
  function entendi() {
    vista.value = true
    try {
      localStorage.setItem(CHAVE, 'vista')
    } catch {
      /* sem armazenamento: vale só nesta visita */
    }
  }
  return { novidade, entendi }
}
