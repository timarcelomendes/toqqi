<script setup lang="ts">
// 0038: "Como anda o negócio", embaixo das decisões: até três gráficos pequenos, cada um com a conclusão no título e o
// caminho para o detalhe. Só aparece o que tem dado de verdade.
import { computed } from 'vue'
import type { CicloToqqi } from '@/api'
import { mesCurto, mesInteiro } from '@/modulos/decisoes/foco'
import { moedaCurta, moedaInteira } from '@/utils/formatos'

const props = defineProps<{ ciclo: CicloToqqi }>()

const nps = computed(() => {
  const meses = (props.ciclo.nps ?? []).filter((m): m is { mes: string; nps: number; total: number } => m.nps !== null && m.total > 0)
  if (meses.length < 2) return null
  const a = meses[0]!
  const b = meses.at(-1)!
  const titulo = b.nps === a.nps ? `Está em ${b.nps}, igual a ${mesInteiro(a.mes)}` : `${b.nps > a.nps ? 'Subiu' : 'Caiu'} de ${a.nps} para ${b.nps} desde ${mesInteiro(a.mes)}`
  // o NPS vai de -100 a 100: as colunas saem do zero, para cima ou para baixo
  const piso = Math.min(0, ...meses.map((m) => m.nps))
  const topo = Math.max(0, ...meses.map((m) => m.nps))
  const alcance = topo - piso || 1
  return { titulo, barras: meses.map((m) => ({ rotulo: mesCurto(m.mes), dica: `${mesInteiro(m.mes)}: ${m.nps}`, altura: Math.max(3, (100 * Math.abs(m.nps)) / alcance), base: (100 * (Math.min(m.nps, 0) - piso)) / alcance, abaixo: m.nps < 0 })), zero: (-100 * piso) / alcance }
})
const motivos = computed(() => {
  const l = props.ciclo.entender?.motivos ?? []
  return l.length ? { titulo: `${l[0]!.rotulo} pesa ${l[0]!.pct}%`, linhas: l } : null
})
const volta = computed(() => {
  const r = props.ciclo.resultado
  if (!r?.valor) return null
  const topo = Math.max(...r.por_mes.map((m) => m.valor), 1)
  return {
    titulo: `${moedaInteira(r.valor)} por mês`,
    barras: r.por_mes.map((m) => ({ rotulo: mesCurto(m.mes), dica: `${mesInteiro(m.mes)}: ${moedaCurta(m.valor)}`, altura: (100 * m.valor) / topo, base: 0, abaixo: false })),
    zero: 0,
  }
})
const colunas = computed(() => [
  { chave: 'nps', nome: 'NPS por mês', dado: nps.value, para: '/painel', acao: 'Entender por quê' },
  { chave: 'volta', nome: 'Compraram de novo com o Toqqi', dado: volta.value, para: '/resultado', acao: 'Ver o resultado' },
])
</script>

<template>
  <section v-if="nps || motivos || volta" class="flex flex-col gap-5 border-t border-borda pt-7" aria-labelledby="t-pulso" data-pulso>
    <h2 id="t-pulso" class="text-lg font-bold text-texto">Como anda o negócio</h2>
    <div class="grid gap-8 sm:grid-cols-2 lg:grid-cols-3 lg:gap-12">
      <template v-for="(c, i) in colunas" :key="c.chave">
        <RouterLink v-if="i === 1 && motivos" to="/relatorios/temas" class="group flex flex-col gap-2.5" data-pulso-motivos>
          <span class="text-sm text-texto-suave">Do que os clientes reclamam</span>
          <strong class="text-lg leading-snug text-texto">{{ motivos.titulo }}</strong>
          <span class="flex h-20 flex-col justify-around" role="img" :aria-label="motivos.linhas.map((m) => `${m.rotulo}: ${m.pct}%`).join('; ')">
            <span v-for="(m, k) in motivos.linhas" :key="m.chave" class="grid grid-cols-[7.5rem_minmax(0,1fr)_2.25rem] items-center gap-2 text-xs text-texto-suave">
              <span class="truncate">{{ m.rotulo }}</span>
              <span class="h-2 rounded-r" :class="k ? 'bg-borda-forte' : 'bg-marca-forte'" :style="{ width: `${Math.max(m.pct, 2)}%` }" />
              <span class="text-right tabular-nums" :class="k ? '' : 'font-bold text-texto'">{{ m.pct }}%</span>
            </span>
          </span>
          <span class="text-sm font-bold text-marca-texto group-hover:underline">Ver o que dizem</span>
        </RouterLink>
        <RouterLink v-if="c.dado" :to="c.para" class="group flex flex-col gap-2.5" :data-pulso-item="c.chave">
          <span class="text-sm text-texto-suave">{{ c.nome }}</span>
          <strong class="text-lg leading-snug tabular-nums text-texto">{{ c.dado.titulo }}</strong>
          <span role="img" :aria-label="c.dado.barras.map((b) => b.dica).join('; ')">
            <span class="relative flex h-16 gap-1.5">
              <span class="absolute inset-x-0 border-t border-borda-forte" :style="{ bottom: `${c.dado.zero}%` }" />
              <span v-for="(b, k) in c.dado.barras" :key="b.rotulo" class="relative max-w-9 flex-1" :title="b.dica"><span class="absolute inset-x-0" :class="[k === c.dado.barras.length - 1 ? 'bg-marca-forte' : 'bg-borda-forte', b.abaixo ? 'rounded-b' : 'rounded-t']" :style="{ height: `${b.altura}%`, bottom: `${b.base}%` }" /></span>
            </span>
            <span class="mt-1 flex gap-1.5 text-xs text-texto-suave" aria-hidden="true"><span v-for="b in c.dado.barras" :key="b.rotulo" class="max-w-9 flex-1 text-center">{{ b.rotulo }}</span></span>
          </span>
          <span class="text-sm font-bold text-marca-texto group-hover:underline">{{ c.acao }}</span>
        </RouterLink>
      </template>
    </div>
  </section>
</template>
