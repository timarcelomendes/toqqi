<script setup lang="ts">
// Depois do toque de quem fala com o cliente: a conversa de novo ou o número para ligar (frases.paraAbrir).
defineProps<{ abrir: { para: string; rotulo: string } }>()
</script>

<template>
  <a :href="abrir.para" v-bind="abrir.para.startsWith('tel:') ? {} : { target: '_blank', rel: 'noopener noreferrer' }" class="c-liga whitespace-nowrap" data-abrir>{{ abrir.rotulo }}</a>
</template>
