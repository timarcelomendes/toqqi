<script setup lang="ts">
// Enquanto os dados não chegam: uma carinha calma, só se demorar um pouco.
import Cara from './Cara.vue'
</script>

<template>
  <div class="esperando" role="status" data-esperando>
    <Cara class="mx-auto" :humor="0.5" :semente="4" />
    <span class="sr-only">Carregando</span>
  </div>
</template>

<style scoped>
.esperando { margin-top: clamp(14px, 2.6vh, 30px); animation: aparece 0.4s 0.35s ease-out backwards; }
@keyframes aparece { from { opacity: 0; } }
</style>
