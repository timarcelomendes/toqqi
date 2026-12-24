<script setup lang="ts">
// O alto de cada tela de acesso. Quem recebe é a carinha do AcessoLayout; por isso, sem ícone.
defineProps<{ titulo: string; descricao?: string; /** Não deu certo: a carinha fica triste. */ triste?: boolean }>()
</script>

<template>
  <div class="mb-7" data-cabecalho :data-triste="triste || undefined">
    <h1 class="text-2xl font-bold tracking-tight text-texto">{{ titulo }}</h1>
    <p v-if="descricao" class="mt-1.5 text-[0.95rem] leading-relaxed text-texto-suave">{{ descricao }}</p>
    <slot />
  </div>
</template>
