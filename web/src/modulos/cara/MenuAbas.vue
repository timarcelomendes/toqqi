<script setup lang="ts">
// No celular, os lugares ficam embaixo, ao alcance do polegar.
import type { IdLugar, Lugar } from './lugares'

defineProps<{ lugares: Lugar[]; aqui: IdLugar | null }>()
</script>

<template>
  <nav class="c-abas" aria-label="Toqqi" data-barra-fixa :style="{ gridTemplateColumns: `repeat(${lugares.length}, 1fr)` }">
    <RouterLink v-for="l in lugares" :key="l.id" :to="l.para" :class="{ aqui: l.id === aqui }" :aria-current="l.id === aqui ? 'page' : undefined" :data-aba="l.id">
      <svg aria-hidden="true" width="26" height="26" viewBox="0 0 26 26" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path :d="l.icone" /></svg>
      {{ l.nome }}
    </RouterLink>
  </nav>
</template>

<style scoped>
.c-abas { position: fixed; inset: auto 0 0; z-index: 30; display: none; height: var(--abas); padding: 0 6px env(safe-area-inset-bottom); background: var(--fundo); color: var(--sombra); font-size: 12px; line-height: 16px; font-weight: 600; }
.c-abas a { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px; }
.c-abas .aqui { color: var(--tinta); font-weight: 700; }
.c-abas .aqui svg { color: var(--coral); }
@media (max-width: 719.98px) { .c-abas { display: grid; } }
@media print { .c-abas { display: none; } }
</style>
