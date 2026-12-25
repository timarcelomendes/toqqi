<script setup lang="ts">
// O título de cada tela de acesso. Vai para embaixo da carinha do AcessoLayout; fora dele (Aceite), fica onde está.
import { inject, ref } from 'vue'
import { RECEPCAO } from '@/layouts/recepcao'

defineProps<{ titulo: string; descricao?: string; /** Não deu certo: a carinha fica triste. */ triste?: boolean }>()
const lugar = inject(RECEPCAO, ref(null))
</script>

<template>
  <Teleport :to="lugar" :disabled="!lugar">
    <div class="mb-7" data-cabecalho :data-triste="triste || undefined">
      <h1 class="text-2xl font-bold tracking-tight text-texto">{{ titulo }}</h1>
      <p v-if="descricao" class="mt-1.5 text-[0.95rem] leading-relaxed text-texto-suave">{{ descricao }}</p>
      <slot />
    </div>
  </Teleport>
</template>
