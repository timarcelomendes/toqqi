<script setup lang="ts">
// Quem está usando: as configurações, a ajuda, o tema e sair. O nome da empresa (e se é a demonstração) fica aqui. O que
// chegou para a pessoa (pedido de acesso, resposta a um feedback) vem primeiro, e um ponto nas iniciais avisa.
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Building2, CircleQuestionMark, LogOut, MessageSquareHeart, MessageSquareReply, Moon, RotateCcw, Settings, Sun, UserRound, UserRoundPlus } from 'lucide-vue-next'
import { usarFeedback } from '@/composables/feedback'
import { textoPedidos, usarPedidosAcesso } from '@/composables/pedidosAcesso'
import { useTema } from '@/composables/tema'
import { useAssistenteStore } from '@/stores/assistente'
import { useSessaoStore } from '@/stores/sessao'
import { filtrarConfiguracoes } from '@/layouts/navegacao'
import { seloDoTeste } from '@/modulos/assinatura/logica'
import { textoAtencao } from '@/modulos/feedback/logica'
import { iniciais } from '@/utils/rotulos'
import IconeToqqiAI from '@/components/app/IconeToqqiAI.vue'
import ItemMenu from '@/components/app/ItemMenu.vue'
import MenuSuspenso from '@/components/ui/MenuSuspenso.vue'

const sessao = useSessaoStore()
const assistente = useAssistenteStore()
const rota = useRoute()
const router = useRouter()
const feedback = usarFeedback()
const pedidos = usarPedidosAcesso()
const { tema, alternar } = useTema()
const teste = computed(() => seloDoTeste(sessao.conta, sessao.pode('assinatura.gerenciar'), new Date()))
const configuracoes = computed(() => filtrarConfiguracoes(sessao.pode, sessao.admin)[0]?.paginas[0]?.para)

// relidos a cada troca de página, no máximo a cada 60 s
watch(
  () => rota.path,
  () => {
    void pedidos.atualizar(sessao.pode('equipe.gerenciar'))
    void feedback.atualizarNovidades()
    void feedback.atualizarAtencao(sessao.superadmin)
  },
  { immediate: true },
)
const respostas = computed(() => (feedback.novidades.value === 1 ? '1 resposta ao seu feedback' : `${feedback.novidades.value} respostas aos seus feedbacks`))
const chegou = computed(() => [pedidos.total.value && textoPedidos(pedidos.total.value), feedback.novidades.value && respostas.value, feedback.atencao.value && textoAtencao(feedback.atencao.value)].filter(Boolean).join(', '))

async function sair() {
  await sessao.sair()
  void router.push({ name: 'entrar' })
}
</script>

<template>
  <MenuSuspenso :rotulo="chegou ? `Sua conta: ${chegou}` : 'Sua conta'">
    <template #gatilho="{ props }">
      <button type="button" v-bind="props" class="relative grid size-11 cursor-pointer place-items-center rounded-full bg-[var(--nevoa)] text-sm font-bold max-[719px]:size-[38px]" data-menu-conta>
        {{ iniciais(sessao.usuario?.nome) }}<i v-if="chegou" class="absolute -right-px top-px size-3 rounded-full bg-[var(--tinta)] shadow-[0_0_0_3px_var(--fundo)]" aria-hidden="true" data-chegou />
      </button>
    </template>
    <div class="border-b border-borda px-3 pb-2.5 pt-1.5 text-sm text-texto" role="none">
      <p class="truncate font-bold">{{ sessao.usuario?.nome }}</p>
      <p class="truncate text-texto-suave">{{ sessao.conta?.nome }}</p>
      <p v-if="sessao.conta?.demonstracao" class="mt-1 max-w-60 text-texto-suave" data-aviso-demonstracao>Demonstração: a empresa é inventada e nenhum <span class="whitespace-nowrap">e-mail</span> sai de verdade.</p>
      <p v-if="teste" class="mt-1 text-texto-suave">{{ teste.texto }}</p>
    </div>
    <div v-if="pedidos.total.value || feedback.novidades.value" class="border-b border-borda py-1.5" role="none">
      <ItemMenu v-if="pedidos.total.value" para="/equipe" :icone="UserRoundPlus" data-pedidos><strong>{{ textoPedidos(pedidos.total.value) }}</strong></ItemMenu>
      <ItemMenu v-if="feedback.novidades.value" para="/feedback" :icone="MessageSquareReply" data-respostas-feedback><strong>{{ respostas }}</strong></ItemMenu>
    </div>
    <div class="pt-1.5" role="none">
      <ItemMenu para="/minha-conta" :icone="UserRound">Minha conta</ItemMenu>
      <ItemMenu v-if="configuracoes" :para="configuracoes" :icone="Settings">Configurações</ItemMenu>
      <ItemMenu v-if="assistente.visivel" :icone="IconeToqqiAI" @click="assistente.abrir()">Perguntar ao ToqqiAI</ItemMenu>
      <ItemMenu para="/ajuda" :icone="CircleQuestionMark">Ajuda</ItemMenu>
      <ItemMenu :icone="MessageSquareHeart" @click="feedback.abrir()">Enviar feedback</ItemMenu>
      <ItemMenu :icone="tema === 'escuro' ? Sun : Moon" @click="alternar">{{ tema === 'escuro' ? 'Tema claro' : 'Tema escuro' }}</ItemMenu>
      <ItemMenu v-if="sessao.superadmin" para="/plataforma" :icone="Building2">Plataforma<span v-if="feedback.atencao.value" class="ml-auto font-bold tabular-nums"><span aria-hidden="true">{{ feedback.atencao.value }}</span><span class="sr-only">, {{ textoAtencao(feedback.atencao.value) }}</span></span></ItemMenu>
      <ItemMenu v-if="sessao.conta?.demonstracao" :icone="RotateCcw" data-recomecar-demo @click="sessao.sairDaDemonstracao('/demonstracao?recomecar=1')">Recomeçar a demo</ItemMenu>
      <ItemMenu v-if="sessao.conta?.demonstracao" :icone="LogOut" @click="sessao.sairDaDemonstracao()">Sair da demo</ItemMenu>
      <ItemMenu v-else :icone="LogOut" perigo @click="sair">Sair</ItemMenu>
    </div>
  </MenuSuspenso>
</template>
