// 0038: o ciclo do Toqqi em números (GET /decisoes/ciclo): ouvir, entender, agir e resultado, embaixo do nome de cada um
// no menu, e os três gráficos do Início. Relido no máximo a cada 2 minutos; aceitar uma decisão relê na hora.
import { computed, ref } from 'vue'
import { decisoesApi, type CicloToqqi } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import type { EtapaCiclo } from '@/layouts/navegacao'
import { moedaInteira, plural } from '@/utils/formatos'

export const INTERVALO_CICLO_MS = 120_000

const ciclo = ref<CicloToqqi | null>(null)
let lidoEm = 0
let daConta: unknown = null
let lendo: Promise<void> | null = null

/** O número de cada etapa, em poucas palavras; sem dado, a etapa fica só com o nome. */
export function textosDoCiclo(c: CicloToqqi | null): Partial<Record<EtapaCiclo, string>> {
  if (!c) return {}
  const motivo = c.entender?.motivos[0]
  const t: Partial<Record<EtapaCiclo, string>> = {}
  if (c.ouvir?.convidados && c.ouvir.percentual !== null) t.ouvir = `${Math.round(c.ouvir.percentual)}% respondem`
  if (motivo) t.entender = `${motivo.rotulo}: ${motivo.pct}%`
  if (c.agir.pendentes) t.agir = c.agir.valor_em_jogo ? `${moedaInteira(c.agir.valor_em_jogo)} em jogo` : `${plural(c.agir.pendentes, 'decisão', 'decisões')} para hoje`
  else if (c.resultado) t.agir = 'tudo em dia'
  if (c.resultado?.valor) t.resultado = `${moedaInteira(c.resultado.valor)} por mês`
  return t
}

export function usarCiclo() {
  function atualizar(forcar = false): Promise<void> {
    const conta = useSessaoStore().conta?.id ?? null
    if (conta !== daConta) limparCiclo() // saiu e entrou em outra conta: nada dos números da anterior
    daConta = conta
    if (lendo) return lendo
    if (!forcar && lidoEm && Date.now() - lidoEm < INTERVALO_CICLO_MS) return Promise.resolve()
    lendo = decisoesApi
      .ciclo()
      .then((r) => {
        if (conta !== daConta) return
        ciclo.value = r
        lidoEm = Date.now()
      })
      .catch(() => {
        /* sem os números novos, ficam os últimos */
      })
      .finally(() => {
        lendo = null
      })
    return lendo
  }
  return { ciclo, atualizar, textos: computed(() => textosDoCiclo(ciclo.value)) }
}

/** Ao trocar de conta (e nos testes). */
export function limparCiclo() {
  ciclo.value = null
  lidoEm = 0
  lendo = null
}
