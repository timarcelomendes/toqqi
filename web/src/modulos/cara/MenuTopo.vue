<script setup lang="ts">
// O alto da tela: a marca, os lugares (no computador), a demonstração (para a equipe Toqqi) ou os dias do teste, procurar e a
// conta. O lugar em que se está sorri.
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { useSessaoStore } from '@/stores/sessao'
import { seloDoTeste } from '@/modulos/assinatura/logica'
import LogoToqqi from './LogoToqqi.vue'
import MenuConta from './MenuConta.vue'
import type { IdLugar, Lugar } from './lugares'

defineProps<{ lugares: Lugar[]; aqui: IdLugar | null }>()
defineEmits<{ procurar: [] }>()
const sessao = useSessaoStore()
const naDemonstracao = computed(() => !!sessao.conta?.demonstracao)
const teste = computed(() => (sessao.superadmin || naDemonstracao.value ? null : seloDoTeste(sessao.conta, sessao.pode('assinatura.gerenciar'), new Date())))
const saindo = ref(false)
async function sairDaDemo() {
  saindo.value = true
  await sessao.sairDaDemonstracao()
}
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
      <button v-if="naDemonstracao" type="button" class="selo cheio" title="Esta é a demonstração: a empresa é inventada e nada sai de verdade" :disabled="saindo" data-sair-demo @click="sairDaDemo">Sair da demo</button>
      <!-- a página carrega de novo: nada da conta de verdade fica na memória da demonstração -->
      <a v-else-if="sessao.superadmin" href="/demonstracao" class="selo" title="Uma empresa inventada, para testar e mostrar o Toqqi" data-ver-demo>Ver demo</a>
      <component :is="teste.link ? RouterLink : 'p'" v-if="teste" v-bind="teste.link ? { to: '/assinatura', 'aria-label': teste.convite ? `${teste.texto}. ${teste.convite}` : teste.texto } : {}" class="selo" :title="teste.titulo" data-selo-teste>
        {{ teste.curto }}<span v-if="teste.convite" class="convite">{{ teste.convite }}</span>
      </component>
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
.selo { position: relative; display: flex; align-items: center; height: 36px; padding: 0 16px; border-radius: 999px; background: var(--nevoa); font-size: 14.5px; font-weight: 600; white-space: nowrap; cursor: pointer; transition: background 0.2s, opacity 0.2s; }
p.selo { cursor: default; }
/* o alvo do toque, maior do que o desenho */
.selo::after { content: ''; position: absolute; inset: -4px 0; }
a.selo:hover { background: var(--risco); }
.cheio { background: var(--tinta); color: var(--fundo); }
.cheio:hover { opacity: 0.85; }
.convite { margin-left: 10px; font-weight: 700; text-decoration: underline; text-decoration-thickness: 1.5px; text-underline-offset: 3px; }
@media (max-width: 1339.98px) { .convite { display: none; } }
/* sem lugar para o menu no meio exato: ele fica entre a marca e o resto */
@media (max-width: 1119.98px) { .menu { position: static; gap: 0; transform: none; } .c-topo { padding: 0 24px; } }
@media (max-width: 859.98px) { .menu { font-size: 14.5px; } .menu a { padding: 0 8px; } .selo { padding: 0 12px; font-size: 13.5px; } }
@media (max-width: 719.98px) {
  .c-topo { height: 64px; padding: 0 12px 0 20px; }
  .menu { display: none; }
  .selo { height: 34px; padding: 0 13px; font-size: 13.5px; }
}
@media (max-width: 719.98px) and (max-height: 760px) { .c-topo { height: 58px; } }
</style>
