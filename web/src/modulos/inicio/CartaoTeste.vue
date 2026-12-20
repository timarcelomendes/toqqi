<script setup lang="ts">
// Início, durante o teste grátis e antes de assinar: quanto falta, o plano do teste e o caminho para os planos.
// Só para quem cuida da assinatura; nos últimos dias quem avisa é a faixa do topo (AvisoCobranca), então o cartão sai.
import { computed } from 'vue'
import { Sparkles } from 'lucide-vue-next'
import { useSessaoStore } from '@/stores/sessao'
import { cartaoDoTeste } from '@/modulos/assinatura/logica'
import Botao from '@/components/ui/Botao.vue'

const sessao = useSessaoStore()
const cartao = computed(() => cartaoDoTeste(sessao.conta, sessao.pode('assinatura.gerenciar')))
</script>

<template>
  <section
    v-if="cartao"
    class="mt-8 flex flex-col gap-3 rounded-cartao border border-borda bg-superficie-2/60 px-4 py-3 sm:flex-row sm:items-center sm:gap-4"
    aria-labelledby="cartao-teste-titulo"
    data-cartao-teste
  >
    <Sparkles class="hidden size-4 shrink-0 text-marca-texto sm:block" aria-hidden="true" />
    <div class="min-w-0 flex-1 text-sm">
      <h2 id="cartao-teste-titulo" class="inline font-semibold text-texto">Teste grátis até {{ cartao.data }}.</h2>{{ ' ' }}
      <p class="inline text-texto-suave">
        <template v-if="cartao.plano !== '—'">Plano {{ cartao.plano }} com tudo liberado. </template>
        Assinar agora não encurta o teste: a primeira fatura vence no último dia dele.
      </p>
    </div>
    <Botao para="/assinatura" variante="secundario" tamanho="sm" class="self-start sm:self-auto">Ver planos</Botao>
  </section>
</template>
