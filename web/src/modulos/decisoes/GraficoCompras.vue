<script setup lang="ts">
// 0038: o gráfico do porquê. As compras do cliente por mês, a linha do normal dele e, no mês atual, o que falta para o
// que ele costuma ter comprado até este dia (tracejado). Uma cor só chama a atenção: a do mês atual, quando está abaixo.
import { computed } from 'vue'
import type { GraficoCompras } from '@/api'
import { moedaCurta } from '@/utils/formatos'
import { lerCompras } from './foco'

const props = defineProps<{ grafico: GraficoCompras; empresa: string }>()
const g = computed(() => lerCompras(props.grafico))
const descricao = computed(() => `Compras por mês. ${g.value.colunas.map((c) => c.dica).join('; ')}. Normal: ${moedaCurta(props.grafico.normal)} por mês.`)
</script>

<template>
  <figure class="flex flex-col gap-2" data-grafico-compras>
    <figcaption class="text-sm font-semibold text-texto-suave">Compras de {{ empresa }}, por mês</figcaption>
    <div role="img" :aria-label="descricao" class="pr-20 pt-7 sm:pr-24">
      <div class="relative flex h-44 items-end gap-2 border-b border-borda-forte sm:gap-3.5">
        <div class="absolute inset-x-0 border-t border-dashed border-texto-fraco" :style="{ bottom: `${g.normal}%` }" aria-hidden="true">
          <span class="absolute left-full top-0 ml-2 -translate-y-1/2 whitespace-nowrap text-xs leading-tight text-texto-suave">normal<br />{{ moedaCurta(grafico.normal) }}</span>
        </div>
        <div v-for="c in g.colunas" :key="c.mes" class="group relative flex h-full min-w-0 flex-1 flex-col items-center justify-end">
          <span class="pointer-events-none absolute bottom-full z-10 mb-1 hidden whitespace-nowrap rounded-md bg-texto px-2 py-1 text-xs text-superficie group-hover:block">{{ c.dica }}</span>
          <div v-if="c.falta" class="mb-0.5 w-full max-w-14 rounded-t border-[1.5px] border-b-0 border-dashed border-marca-forte bg-marca-suave" :style="{ height: `${c.falta}%` }" />
          <div
            class="w-full max-w-14 transition-[height] duration-300 motion-reduce:transition-none"
            :class="[c.atual && g.abaixo ? 'bg-marca-forte' : 'bg-borda-forte', c.falta ? '' : 'rounded-t']"
            :style="{ height: `${c.altura}%`, minHeight: c.valor > 0 ? '3px' : '0' }"
          />
        </div>
      </div>
      <div class="mt-1.5 flex gap-2 sm:gap-3.5" aria-hidden="true">
        <span v-for="c in g.colunas" :key="c.mes" class="flex-1 text-center text-xs" :class="c.atual ? 'font-bold text-texto' : 'text-texto-suave'">{{ c.rotulo }}</span>
      </div>
    </div>
    <p class="text-sm text-texto-suave" data-frase-compras>{{ g.frase }}</p>
  </figure>
</template>
