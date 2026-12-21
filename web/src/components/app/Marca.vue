<script setup lang="ts">
// 21/12/2026: o nome sozinho, o mesmo arquivo do topo do site (public/marca), no claro e no escuro. O quadradinho
// (assets/logo.svg) fica para os lugares pequenos: o menu recolhido, o ícone da aba e o do celular. Os dois juntos
// repetiam o sorriso do "qq" (pedido do Marcelo).
withDefaults(defineProps<{ tamanho?: 'sm' | 'md' | 'lg' }>(), { tamanho: 'md' })
</script>

<template>
  <span class="inline-flex items-center" role="img" aria-label="toqqi" data-marca-nome>
    <img src="/marca/toqqi-logo.svg" alt="" aria-hidden="true" class="block w-auto dark:hidden" :class="{ sm: 'h-6', md: 'h-[30px]', lg: 'h-10' }[tamanho]" />
    <img src="/marca/toqqi-logo-escuro.svg" alt="" aria-hidden="true" class="hidden w-auto dark:block" :class="{ sm: 'h-6', md: 'h-[30px]', lg: 'h-10' }[tamanho]" />
  </span>
</template>
