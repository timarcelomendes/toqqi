<script setup lang="ts">
// 0039: a faixa da conta de demonstração, para ninguém confundir a empresa inventada com um cliente.
import { MonitorPlay } from 'lucide-vue-next'
</script>

<template>
  <section class="border-b border-borda bg-superficie-2" aria-label="Demonstração" data-aviso-demonstracao>
    <p class="mx-auto flex w-full max-w-6xl items-start gap-2 px-4 py-2 text-sm text-texto-suave sm:items-center sm:px-6 lg:px-10">
      <MonitorPlay class="mt-0.5 size-4 shrink-0 sm:mt-0" aria-hidden="true" />
      <span><strong class="font-semibold text-texto">Demonstração.</strong> Empresa inventada: nenhum e-mail sai de verdade.</span>
    </p>
  </section>
</template>
