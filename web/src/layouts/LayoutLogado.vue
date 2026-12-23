<script setup lang="ts">
// Qual cara a área logada tem: a de sempre (AppLayout) ou a nova (CaraLayout), por enquanto só na conta de demonstração.
import { defineAsyncComponent } from 'vue'
import { useSessaoStore } from '@/stores/sessao'
import AppLayout from './AppLayout.vue'

const CaraLayout = defineAsyncComponent(() => import('@/modulos/cara/CaraLayout.vue'))
const sessao = useSessaoStore()
</script>

<template>
  <CaraLayout v-if="sessao.novoVisual" />
  <AppLayout v-else />
</template>
