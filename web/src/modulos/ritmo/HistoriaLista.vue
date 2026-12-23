<script setup lang="ts">
// O que aconteceu com o cliente, do mais novo ao mais antigo: o que ele disse (a boca) e os toques (a bolinha laranja).
import { computed, ref } from 'vue'
import type { HistoriaCliente } from '@/api'
import BocaNota from './BocaNota.vue'
import { eventos } from './historia'

const props = defineProps<{ historia: HistoriaCliente }>()
const POUCOS = 8
const todos = ref(false)
const itens = computed(() => eventos(props.historia))
const mostra = computed(() => (todos.value || itens.value.length <= POUCOS + 2 ? itens.value : itens.value.slice(0, POUCOS)))
</script>

<template>
  <ol class="flex flex-col gap-[22px] text-[var(--luz)]" aria-label="O que aconteceu" data-historia>
    <li v-for="h in mostra" :key="h.chave" class="flex items-start gap-[22px]">
      <span class="grid h-[30px] w-11 shrink-0 place-items-center">
        <BocaNota v-if="h.nota !== null" :nota="h.nota" :largura="44" />
        <i v-else aria-hidden="true" class="box-border size-6 rounded-full" :class="h.toque ? 'bg-[var(--coral)]' : 'border-2 border-[var(--lua)]'" />
      </span>
      <span class="min-w-0">
        <span class="block text-pretty text-xl leading-[29px] tracking-[-0.01em]">{{ h.texto }}</span>
        <span class="mt-0.5 block text-sm leading-[21px] text-[var(--lua)]">{{ h.quem }}</span>
      </span>
    </li>
    <li v-if="mostra.length < itens.length" class="pl-[66px]"><button type="button" class="palavra na-noite min-h-11 text-[17px] decoration-2" @click="todos = true">Mais {{ itens.length - mostra.length }} de antes</button></li>
    <li v-if="!itens.length" class="text-xl leading-[29px] text-[var(--lua)]">Ele ainda não respondeu nenhuma pesquisa.</li>
  </ol>
</template>
