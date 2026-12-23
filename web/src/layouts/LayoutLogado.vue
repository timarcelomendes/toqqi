<script setup lang="ts">
// Qual cara a área logada tem: a de sempre (AppLayout) ou a nova (RitmoLayout), por enquanto só na conta de demonstração.
import { defineAsyncComponent } from 'vue'
import { useSessaoStore } from '@/stores/sessao'
import AppLayout from './AppLayout.vue'

const RitmoLayout = defineAsyncComponent(() => import('@/modulos/ritmo/RitmoLayout.vue'))
const sessao = useSessaoStore()
</script>

<template>
  <RitmoLayout v-if="sessao.novoVisual" />
  <AppLayout v-else />
</template>
