<script setup lang="ts">
// A cara da área logada: a nova (CaraLayout) ou a de sempre (AppLayout), que fica aqui só para poder voltar.
import { defineAsyncComponent } from 'vue'
import CaraLayout from '@/modulos/cara/CaraLayout.vue'
import { useSessaoStore } from '@/stores/sessao'

const AppLayout = defineAsyncComponent(() => import('./AppLayout.vue'))
const sessao = useSessaoStore()
</script>

<template>
  <CaraLayout v-if="sessao.novoVisual" />
  <AppLayout v-else />
</template>
