// Uma lista que cresce por páginas ("Mostrar mais"). Ao voltar para a tela, aparece na hora o que estava nela, e o começo é
// lido de novo. Só o último pedido vale.
import { ref, shallowRef } from 'vue'
import { mensagemDoErro } from '@/api'
import { useSessaoStore } from '@/stores/sessao'

interface Guardada {
  resposta: unknown
  itens: { id: number }[]
  pagina: number
}
const guardadas = new Map<string, Guardada>()
export const limparPaginas = () => guardadas.clear()

export function usarPaginas<R extends { mais: boolean }, T extends { id: number }>(o: {
  /** O que diferencia uma lista da outra: a tela e os filtros. */
  chave: () => string
  buscar: (pagina: number) => Promise<R>
  itens: (r: R) => T[]
}) {
  const sessao = useSessaoStore()
  const resposta = shallowRef<R | null>(null)
  const itens = shallowRef<T[]>([])
  const lendo = ref(false)
  const erro = ref<string | null>(null)
  let pagina = 1
  let pedido = 0

  async function ler(proxima = false) {
    const meu = ++pedido
    const chave = `${sessao.conta?.id}|${o.chave()}`
    const antes = proxima ? undefined : guardadas.get(chave)
    if (antes) {
      resposta.value = antes.resposta as R
      itens.value = antes.itens as T[]
      pagina = antes.pagina
    } else if (!proxima) pagina = 1
    lendo.value = true
    erro.value = null
    try {
      const r = await o.buscar(proxima ? pagina + 1 : 1)
      if (meu !== pedido) return
      const novos = o.itens(r)
      const ids = new Set(novos.map((x) => x.id))
      const outros = itens.value.filter((x) => !ids.has(x.id))
      if (proxima) pagina++
      itens.value = proxima ? [...outros, ...novos] : pagina > 1 ? [...novos, ...outros] : novos
      resposta.value = !proxima && pagina > 1 && antes ? { ...r, mais: (antes.resposta as R).mais } : r
      guardadas.set(chave, { resposta: resposta.value, itens: itens.value, pagina })
    } catch (e) {
      if (meu === pedido) erro.value = mensagemDoErro(e)
    } finally {
      if (meu === pedido) lendo.value = false
    }
  }
  return { resposta, itens, lendo, erro, ler }
}
