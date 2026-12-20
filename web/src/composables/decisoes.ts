// 0036: o resumo das decisões do Toqqi esperando aceite (GET /decisoes/resumo): o número ao lado de "Decisões" no menu
// e o cartão "Para você decidir" do Início. A barra lateral relê ao abrir o app e a cada troca de página (no máximo uma
// vez a cada 60 s); aceitar ou recusar relê na hora.
import { ref } from 'vue'
import { decisoesApi, type ResumoInicioDecisoes } from '@/api'

export const INTERVALO_DECISOES_MS = 60_000

const resumo = ref<ResumoInicioDecisoes | null>(null)
let lidoEm = 0
let lendo: Promise<void> | null = null

export function usarDecisoes() {
  /** Relê o resumo. `forcar` ignora o intervalo de 60 s. Falhou: fica o último. */
  function atualizar(forcar = false): Promise<void> {
    if (lendo) return lendo
    if (!forcar && lidoEm && Date.now() - lidoEm < INTERVALO_DECISOES_MS) return Promise.resolve()
    lendo = decisoesApi
      .resumo()
      .then((r) => {
        resumo.value = r
        lidoEm = Date.now()
      })
      .catch(() => {
        /* sem o resumo novo, fica o último */
      })
      .finally(() => {
        lendo = null
      })
    return lendo
  }

  return { resumo, atualizar }
}

/** Texto para leitores de tela e para a dica do menu recolhido. */
export function textoDecisoes(n: number): string {
  return n === 1 ? '1 decisão para você' : `${n} decisões para você`
}

/** Só para os testes. */
export function limparDecisoes() {
  resumo.value = null
  lidoEm = 0
  lendo = null
}
