<script setup lang="ts">
// O que ele disse, ou o que as compras mostram. Fala comprida vem cortada, com "Ler tudo".
import { computed, ref } from 'vue'
import { cortar } from './frases'

const props = defineProps<{ texto: string }>()
const tudo = ref(false)
const curto = computed(() => cortar(props.texto))
const letra = computed(() => (props.texto.length > 220 ? 'longa' : props.texto.length > 130 ? 'media' : ''))
</script>

<template>
  <p class="c-fala" :class="letra" data-fala>{{ tudo || !curto ? texto : curto }} <button v-if="curto && !tudo" type="button" class="c-liga whitespace-nowrap" @click="tudo = true">Ler tudo</button></p>
</template>

<style scoped>
.media { font-size: 18.5px; line-height: 27px; }
.longa { font-size: 17px; line-height: 26px; }
</style>
