<script setup lang="ts">
// Quem está usando: as configurações, a ajuda, o tema e sair. O nome da empresa (e se é a demonstração) fica aqui.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { Building2, CircleQuestionMark, LogOut, MessageSquareHeart, Moon, Settings, Sun, UserRound } from 'lucide-vue-next'
import { usarFeedback } from '@/composables/feedback'
import { useTema } from '@/composables/tema'
import { useAssistenteStore } from '@/stores/assistente'
import { useSessaoStore } from '@/stores/sessao'
import { filtrarConfiguracoes } from '@/layouts/navegacao'
import { seloDoTeste } from '@/modulos/assinatura/logica'
import { iniciais } from '@/utils/rotulos'
import IconeToqqiAI from '@/components/app/IconeToqqiAI.vue'
import ItemMenu from '@/components/app/ItemMenu.vue'
import MenuSuspenso from '@/components/ui/MenuSuspenso.vue'

const sessao = useSessaoStore()
const assistente = useAssistenteStore()
const router = useRouter()
const feedback = usarFeedback()
const { tema, alternar } = useTema()
const teste = computed(() => seloDoTeste(sessao.conta, sessao.pode('assinatura.gerenciar'), new Date()))
const configuracoes = computed(() => filtrarConfiguracoes(sessao.pode, sessao.admin)[0]?.paginas[0]?.para)

async function sair() {
  await sessao.sair()
  void router.push({ name: 'entrar' })
}
</script>

<template>
  <MenuSuspenso rotulo="Sua conta">
    <template #gatilho="{ props }">
      <button type="button" v-bind="props" class="grid size-11 cursor-pointer place-items-center rounded-full bg-[var(--nevoa)] text-sm font-bold max-[719px]:size-[38px]" data-menu-conta>{{ iniciais(sessao.usuario?.nome) }}</button>
    </template>
    <div class="border-b border-borda px-3 pb-2.5 pt-1.5 text-sm text-texto" role="none">
      <p class="truncate font-bold">{{ sessao.usuario?.nome }}</p>
      <p class="truncate text-texto-suave">{{ sessao.conta?.nome }}</p>
      <p v-if="sessao.conta?.demonstracao" class="mt-1 max-w-60 text-texto-suave" data-aviso-demonstracao>Demonstração: a empresa é inventada e nenhum <span class="whitespace-nowrap">e-mail</span> sai de verdade.</p>
      <p v-if="teste" class="mt-1 text-texto-suave">{{ teste.texto }}</p>
    </div>
    <div class="pt-1.5" role="none">
      <ItemMenu para="/minha-conta" :icone="UserRound">Minha conta</ItemMenu>
      <ItemMenu v-if="configuracoes" :para="configuracoes" :icone="Settings">Configurações</ItemMenu>
      <ItemMenu v-if="assistente.visivel" :icone="IconeToqqiAI" @click="assistente.abrir()">Perguntar ao ToqqiAI</ItemMenu>
      <ItemMenu para="/ajuda" :icone="CircleQuestionMark">Ajuda</ItemMenu>
      <ItemMenu :icone="MessageSquareHeart" @click="feedback.abrir()">Enviar feedback</ItemMenu>
      <ItemMenu :icone="tema === 'escuro' ? Sun : Moon" @click="alternar">{{ tema === 'escuro' ? 'Tema claro' : 'Tema escuro' }}</ItemMenu>
      <ItemMenu v-if="sessao.superadmin" para="/plataforma" :icone="Building2">Plataforma</ItemMenu>
      <ItemMenu :icone="LogOut" perigo @click="sair">Sair</ItemMenu>
    </div>
  </MenuSuspenso>
</template>
