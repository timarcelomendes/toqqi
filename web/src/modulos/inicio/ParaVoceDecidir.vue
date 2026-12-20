<script setup lang="ts">
// Início (0036): as decisões do Toqqi que esperam o aceite de quem está logado, as de maior valor em jogo primeiro
// (até 2, lado a lado no computador), com os mesmos botões da tela de Decisões. Some quando não há nenhuma.
import { computed, onMounted } from 'vue'
import { ArrowRight } from 'lucide-vue-next'
import type { Decisao } from '@/api'
import { usarDecisoes } from '@/composables/decisoes'
import { formatarMoeda, plural } from '@/utils/formatos'
import CartaoDecisao from '@/modulos/decisoes/CartaoDecisao.vue'

const { resumo, atualizar } = usarDecisoes()
const cartoes = computed(() => (resumo.value?.proximas ?? []).slice(0, 2))

onMounted(() => void atualizar(true))

function aoAtualizar(d: Decisao) {
  if (resumo.value) {
    resumo.value = {
      ...resumo.value,
      proximas: resumo.value.proximas.map((x) => (x.id === d.id ? d : x)),
    }
  }
  setTimeout(() => void atualizar(true), 1500) // deixa o "Aceita" à vista um instante antes de a lista andar
}
</script>

<template>
  <section
    v-if="resumo && (resumo.pendentes || resumo.proximas.some((d) => d.situacao !== 'pendente'))"
    class="rounded-cartao border border-marca/25 bg-marca-suave/40 p-4 sm:p-5"
    aria-labelledby="t-para-voce-decidir"
    data-para-voce-decidir
  >
    <header class="mb-4 flex flex-wrap items-end justify-between gap-x-4 gap-y-1">
      <div>
        <h2 id="t-para-voce-decidir" class="text-lg font-bold text-texto">Para você decidir</h2>
        <p class="text-sm text-texto-suave">
          {{ plural(resumo.pendentes, 'decisão do Toqqi espera', 'decisões do Toqqi esperam') }} o seu aceite<template v-if="resumo.valor_em_jogo">,
            com <span class="font-semibold text-texto">{{ formatarMoeda(resumo.valor_em_jogo) }}/mês</span> em jogo</template>.
        </p>
      </div>
      <RouterLink to="/decisoes" class="link inline-flex min-h-11 items-center gap-1 text-sm sm:min-h-0" data-ver-todas>
        {{ resumo.pendentes > cartoes.length ? `Ver todas (${resumo.pendentes})` : 'Abrir Decisões' }} <ArrowRight class="size-4" aria-hidden="true" />
      </RouterLink>
    </header>
    <div class="grid items-start gap-3" :class="cartoes.length > 1 ? 'lg:grid-cols-2' : ''">
      <CartaoDecisao v-for="d in cartoes" :key="d.id" :decisao="d" compacto @atualizada="aoAtualizar" />
    </div>
  </section>
</template>
