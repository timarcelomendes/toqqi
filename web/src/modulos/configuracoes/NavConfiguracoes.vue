<script setup lang="ts">
// Seções de Configurações (Empresa, Segurança, Envios, Planos de ação, Crescimento, IA e, só para o administrador,
// Dados da conta), mostradas conforme o perfil.
import { computed } from 'vue'
import { Building2, ClipboardList, DatabaseBackup, Scale, Send, ShieldCheck, Sparkles, Sprout } from 'lucide-vue-next'
import { useSessaoStore } from '@/stores/sessao'

const sessao = useSessaoStore()
const secoes = computed(() =>
  [
    { rotulo: 'Empresa', para: '/configuracoes/empresa', icone: Building2, pode: sessao.pode('configuracoes.gerenciar') },
    { rotulo: 'Segurança', para: '/configuracoes/seguranca', icone: ShieldCheck, pode: sessao.pode('configuracoes.gerenciar') },
    { rotulo: 'Envios', para: '/configuracoes/envios', icone: Send, pode: sessao.pode('envios.ver') },
    { rotulo: 'Planos de ação', para: '/configuracoes/acoes', icone: ClipboardList, pode: sessao.pode('acoes.ver') },
    // 0036: o Toqqi decide, o gestor dá o aceite
    { rotulo: 'Toqqi decide', para: '/configuracoes/decisoes', icone: Scale, pode: sessao.pode('decisoes.aceitar') },
    {
      rotulo: 'Crescimento',
      para: '/configuracoes/crescimento',
      icone: Sprout,
      pode: sessao.pode('configuracoes.gerenciar') || sessao.pode('crescimento.ver'),
    },
    { rotulo: 'IA', para: '/configuracoes/ia', icone: Sparkles, pode: sessao.pode('configuracoes.gerenciar') },
    // Etapa 5f: exportar todos os dados e a Zona de risco (a rota é só do administrador).
    { rotulo: 'Dados da conta', para: '/configuracoes/dados-da-conta', icone: DatabaseBackup, pode: sessao.admin },
  ].filter((s) => s.pode),
)
</script>

<template>
  <nav aria-label="Seções de configurações" class="mb-5 flex flex-wrap items-center gap-1.5">
    <span class="mr-1 text-sm text-texto-fraco">Configurações:</span>
    <RouterLink
      v-for="s in secoes"
      :key="s.para"
      v-slot="{ href, navigate, isActive }"
      :to="s.para"
      custom
    >
      <a
        :href="href"
        :aria-current="isActive ? 'page' : undefined"
        class="inline-flex h-10 items-center gap-1.5 rounded-xl px-3 text-sm font-semibold transition-colors"
        :class="isActive ? 'bg-marca-suave text-marca-texto' : 'text-texto-suave hover:bg-superficie-2 hover:text-texto'"
        @click="navigate"
      >
        <component :is="s.icone" class="size-4" aria-hidden="true" /> {{ s.rotulo }}
      </a>
    </RouterLink>
  </nav>
</template>
