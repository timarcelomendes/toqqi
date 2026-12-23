<script setup lang="ts">
// No celular, o que acabou de acontecer sobe para o alto da tela (o passado fica em cima), com o "Desfazer" enquanto ainda dá.
import LinkAbrir from './LinkAbrir.vue'

defineProps<{ texto: string; abrir?: { para: string; rotulo: string } | null; podeDesfazer: boolean }>()
defineEmits<{ desfazer: [] }>()
</script>

<template>
  <div class="desce fixed inset-x-3 top-[calc(8px+env(safe-area-inset-top))] z-40 flex min-h-[52px] items-center gap-3 rounded-[26px] bg-[var(--luz)] py-1 pl-5 pr-3 text-[15px] font-semibold leading-5 text-[var(--tinta)] shadow-[0_0_0_4px_var(--noite)]" role="status" data-aviso-toque>
    <p class="min-w-0 flex-1 py-1.5">{{ texto }}</p>
    <LinkAbrir v-if="abrir" :abrir="abrir" class="flex min-h-11 shrink-0 items-center rounded-full bg-[var(--coral)] px-4 font-bold" />
    <button v-if="podeDesfazer" type="button" class="palavra min-h-11 shrink-0 px-2 font-bold decoration-2" data-desfazer @click="$emit('desfazer')">Desfazer</button>
  </div>
</template>
