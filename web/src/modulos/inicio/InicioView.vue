<script setup lang="ts">
// Início: o Painel para quem tem painel.ver; para os outros, a tela de boas-vindas. No teste grátis, antes de
// assinar, quem cuida da assinatura vê também o cartão com os dias que faltam (CartaoTeste). Etapa 5h: sem nenhuma
// resposta, o painel vira o "Comece por aqui"; no modo exemplo, a faixa fica no topo, acima de tudo.
import { defineAsyncComponent } from 'vue'
import { useSessaoStore } from '@/stores/sessao'
import Carregando from '@/components/ui/Carregando.vue'
import BoasVindas from './BoasVindas.vue'
import CartaoTeste from './CartaoTeste.vue'
import FaixaExemplo from './FaixaExemplo.vue'
import ParaVoceDecidir from './ParaVoceDecidir.vue'
import { usarModoExemplo } from './modoExemplo'

const PainelView = defineAsyncComponent({
  loader: () => import('@/modulos/painel/PainelView.vue'),
  loadingComponent: Carregando,
  delay: 150,
})
const sessao = useSessaoStore()
const { ativo: modoExemplo, desligar: sairDoExemplo } = usarModoExemplo()
</script>

<template>
  <div>
    <FaixaExemplo v-if="modoExemplo && sessao.pode('painel.ver')" @voltar="sairDoExemplo" />
    <PainelView v-if="sessao.pode('painel.ver')" />
    <template v-else>
      <!-- 0036: sem o painel, quem recebeu decisões delegadas (o responsável da conta) as vê aqui -->
      <ParaVoceDecidir class="mb-6" />
      <BoasVindas />
    </template>
    <!-- 20/12/2026: no fim da página e numa linha só. O selo do topo já mostra os dias; o começo do Início fica para o
         que a pessoa veio fazer. -->
    <CartaoTeste />
  </div>
</template>
