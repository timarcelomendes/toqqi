<script setup lang="ts">
// No celular, em cima: a marca, procurar e a conta. Os lugares ficam embaixo (MenuPolegar).
import { useSessaoStore } from '@/stores/sessao'
import LogoRitmo from './LogoRitmo.vue'
import MenuConta from './MenuConta.vue'
import MenuPolegar from './MenuPolegar.vue'

defineProps<{ noite: boolean; canto?: string }>()
const sessao = useSessaoStore()
</script>

<template>
  <header class="menu-ritmo absolute inset-x-0 top-0 z-30 flex h-[68px] items-center gap-1 pl-6 pr-4 print:hidden" :class="noite ? 'text-[var(--lua)]' : 'text-[var(--sombra)]'">
    <RouterLink to="/inicio" class="rounded" aria-label="Toqqi, hoje"><LogoRitmo :noite="noite" /></RouterLink>
    <p class="flex-1 pr-1 text-right text-sm" data-canto>{{ canto }}</p>
    <RouterLink v-if="sessao.pode('contatos.ver')" to="/procurar" class="flex size-11 items-center justify-center rounded-full" aria-label="Procurar">
      <svg aria-hidden="true" width="20" height="20" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="7.6" cy="7.6" r="5.6" /><path d="M12 12l4.4 4.4" /></svg>
    </RouterLink>
    <MenuConta :noite="noite" />
  </header>
  <MenuPolegar />
</template>
