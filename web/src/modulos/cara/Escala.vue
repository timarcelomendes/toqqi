<script setup lang="ts">
// As notas da pergunta, para experimentar: a de baixo do mouse ou a que se tocou. Quem usa mostra a carinha dela.
import { computed, ref, watch } from 'vue'

const props = defineProps<{ tipo: string }>()
/** A nota à mostra. */
const nota = defineModel<number | null>({ required: true })
const curta = computed(() => props.tipo === 'csat')
const escala = computed(() => (curta.value ? [1, 2, 3, 4, 5] : Array.from({ length: 11 }, (_, i) => i)))
const tocada = ref(0)
watch(curta, (v) => (nota.value = tocada.value = v ? 5 : 9), { immediate: true })
</script>

<template>
  <div class="escala" :class="{ curta }" role="group" aria-label="Experimente uma nota" @mouseleave="nota = tocada">
    <button v-for="n in escala" :key="n" type="button" :class="{ foi: n === nota }" :aria-pressed="n === nota" :data-nota="n" @click="nota = tocada = n" @mouseenter="nota = n">{{ n }}</button>
  </div>
</template>

<style scoped>
.escala { display: flex; justify-content: space-between; width: min(100%, 528px); margin-inline: auto; }
.curta { width: min(100%, 270px); }
.escala button { flex: 1; max-width: 46px; height: 46px; border-radius: 50%; font-weight: 600; color: var(--sombra); transition: background 0.2s, color 0.2s; }
.escala button:hover { background: var(--nevoa); color: var(--tinta); }
.escala .foi, .escala .foi:hover { background: var(--marcada, var(--tinta)); color: var(--marcada-texto, var(--fundo)); }
@media (max-width: 719.98px) { .escala:not(.curta) button { height: 34px; font-size: 15px; } }
</style>
