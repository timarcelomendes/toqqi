<script setup lang="ts">
// O alto da tela: a marca, os lugares (no computador), procurar e a conta. O lugar em que se está sorri.
import { useSessaoStore } from '@/stores/sessao'
import LogoToqqi from './LogoToqqi.vue'
import MenuConta from './MenuConta.vue'
import type { IdLugar, Lugar } from './lugares'

defineProps<{ lugares: Lugar[]; aqui: IdLugar | null }>()
defineEmits<{ procurar: [] }>()
const sessao = useSessaoStore()
</script>

<template>
  <header class="c-topo">
    <RouterLink to="/inicio" aria-label="Toqqi, hoje"><LogoToqqi /></RouterLink>
    <nav class="menu" aria-label="Toqqi">
      <RouterLink v-for="l in lugares" :key="l.id" :to="l.para" :class="{ aqui: l.id === aqui }" :aria-current="l.id === aqui ? 'page' : undefined" :data-lugar="l.id">
        {{ l.nome }}
        <svg v-if="l.id === aqui" class="sorriso" aria-hidden="true" width="20" height="9" viewBox="0 0 20 9"><path d="M2 2Q10 9 18 2" fill="none" stroke="var(--coral)" stroke-width="3" stroke-linecap="round" /></svg>
      </RouterLink>
    </nav>
    <div class="flex items-center gap-2.5">
      <button v-if="sessao.pode('contatos.ver')" type="button" class="grid size-11 cursor-pointer place-items-center rounded-full" aria-label="Procurar um cliente" title="Procurar um cliente (/)" data-procurar @click="$emit('procurar')">
        <svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="8.8" cy="8.8" r="6.3" /><path d="M13.6 13.6L18 18" /></svg>
      </button>
      <MenuConta />
    </div>
  </header>
</template>

<style scoped>
.c-topo { position: sticky; top: 0; z-index: 30; display: flex; align-items: center; justify-content: space-between; height: 72px; padding: 0 40px; background: var(--fundo); color: var(--tinta); }
.menu { position: absolute; left: 50%; display: flex; gap: 12px; transform: translateX(-50%); font-size: 15.5px; font-weight: 600; color: var(--sombra); }
.menu a { position: relative; display: flex; align-items: center; min-height: 44px; padding: 0 12px; white-space: nowrap; transition: color 0.2s; }
.menu a:hover { color: var(--tinta); }
.menu .aqui { color: var(--tinta); font-weight: 700; }
.sorriso { position: absolute; left: 50%; bottom: -2px; margin-left: -10px; }
@media (max-width: 859.98px) { .menu { gap: 0; } .c-topo { padding: 0 24px; } }
@media (max-width: 719.98px) { .c-topo { height: 64px; padding: 0 12px 0 20px; } .menu { display: none; } }
@media (max-width: 719.98px) and (max-height: 760px) { .c-topo { height: 58px; } }
</style>
