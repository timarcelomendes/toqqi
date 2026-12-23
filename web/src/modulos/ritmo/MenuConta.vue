<script setup lang="ts">
// Quem está usando: minha conta, ajuda, feedback e sair. O nome da empresa (e se é a demonstração) fica aqui.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { Building2, CircleQuestionMark, CreditCard, LogOut, MessageSquareHeart, UserRound } from 'lucide-vue-next'
import { usarFeedback } from '@/composables/feedback'
import { useSessaoStore } from '@/stores/sessao'
import { seloDoTeste } from '@/modulos/assinatura/logica'
import { iniciais } from '@/utils/rotulos'
import ItemMenu from '@/components/app/ItemMenu.vue'
import MenuSuspenso from '@/components/ui/MenuSuspenso.vue'

defineProps<{ noite?: boolean }>()
const sessao = useSessaoStore()
const router = useRouter()
const feedback = usarFeedback()
const teste = computed(() => seloDoTeste(sessao.conta, sessao.pode('assinatura.gerenciar'), new Date()))

async function sair() {
  await sessao.sair()
  void router.push({ name: 'entrar' })
}
</script>

<template>
  <MenuSuspenso rotulo="Sua conta">
    <template #gatilho="{ props }">
      <button
        type="button"
        v-bind="props"
        class="flex size-11 items-center justify-center rounded-full border-2 text-sm font-bold"
        :class="noite ? 'border-[var(--lua)] text-[var(--luz)]' : 'border-[var(--tinta)] text-[var(--tinta)]'"
        data-menu-conta
      >{{ iniciais(sessao.usuario?.nome) }}</button>
    </template>
    <div class="border-b border-borda px-3 pb-2.5 pt-1.5 text-sm text-texto" role="none">
      <p class="truncate font-bold">{{ sessao.usuario?.nome }}</p>
      <p class="truncate text-texto-suave">{{ sessao.conta?.nome }}</p>
      <p v-if="sessao.conta?.demonstracao" class="mt-1 max-w-60 text-texto-suave" data-aviso-demonstracao>Demonstração: a empresa é inventada e nenhum e-mail sai de verdade.</p>
      <p v-if="teste" class="mt-1 text-texto-suave">{{ teste.texto }}</p>
    </div>
    <div class="pt-1.5" role="none">
      <ItemMenu para="/minha-conta" :icone="UserRound">Minha conta</ItemMenu>
      <ItemMenu v-if="sessao.pode('assinatura.gerenciar')" para="/assinatura" :icone="CreditCard">Assinatura</ItemMenu>
      <ItemMenu para="/ajuda" :icone="CircleQuestionMark">Ajuda</ItemMenu>
      <ItemMenu :icone="MessageSquareHeart" @click="feedback.abrir()">Enviar feedback</ItemMenu>
      <ItemMenu v-if="sessao.superadmin" para="/plataforma" :icone="Building2">Plataforma</ItemMenu>
      <ItemMenu :icone="LogOut" perigo @click="sair">Sair</ItemMenu>
    </div>
  </MenuSuspenso>
</template>
