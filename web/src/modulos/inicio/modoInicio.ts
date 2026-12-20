// 20/12/2026 ("acho o Toqqi burocrático"; o meio-termo): o Início abre simples (o que fazer agora) e o painel completo
// de antes fica a um clique, em "Ver painel completo". Quem prefere pode deixar o Início abrir sempre no completo: a
// escolha fica neste navegador, por conta (sem o navegador deixar guardar, vale até sair).
import { ref } from 'vue'

export type ModoInicio = 'simples' | 'completo'

const chave = (contaId: string | number | null | undefined) => `toqqi:inicio:${contaId ?? ''}`
const naMemoria = new Map<string, ModoInicio>()

export function modoGuardado(contaId: string | number | null | undefined): ModoInicio {
  try {
    const v = window.localStorage.getItem(chave(contaId))
    if (v === 'completo' || v === 'simples') return v
  } catch {
    /* sem armazenamento: vale a memória */
  }
  return naMemoria.get(chave(contaId)) ?? 'simples'
}

/** Guarda a escolha; devolve false quando o navegador não deixou guardar (vale até sair). */
export function guardarModo(contaId: string | number | null | undefined, modo: ModoInicio): boolean {
  naMemoria.set(chave(contaId), modo)
  try {
    if (modo === 'completo') window.localStorage.setItem(chave(contaId), modo)
    else window.localStorage.removeItem(chave(contaId))
    return true
  } catch {
    return false
  }
}

/** O completo aberto agora (sem mudar a preferência): "Ver painel completo" e "Voltar ao Início simples". */
const verCompletoAgora = ref(false)
export function usarCompletoAgora() {
  return verCompletoAgora
}
