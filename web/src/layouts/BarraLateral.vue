<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { MessageSquareHeart, PanelLeftClose, PanelLeftOpen } from 'lucide-vue-next'
import { useSessaoStore } from '@/stores/sessao'
import { useMenuLateral } from '@/composables/menuLateral'
import { textoPedidos, usarPedidosAcesso } from '@/composables/pedidosAcesso'
import { textoDecisoes, usarDecisoes } from '@/composables/decisoes'
import { usarFeedback } from '@/composables/feedback'
import { textoAtencao, textoNovidades } from '@/modulos/feedback/logica'
import logo from '@/assets/logo.svg'
import Marca from '@/components/app/Marca.vue'
import { usarCiclo } from '@/composables/ciclo'
import { filtrarSecoes, itemAtivo, navegacaoRodape, paginaAtiva, type ItemNavegacao, type SecaoVisivel } from './navegacao'

/** `recolhivel`: barra fixa do computador, que pode ficar só com os ícones. A gaveta do celular fica sempre aberta. */
const props = withDefaults(defineProps<{ recolhivel?: boolean }>(), { recolhivel: false })
defineEmits<{ navegou: [] }>()
const sessao = useSessaoStore()
const rota = useRoute()
const { recolhido, alternar } = useMenuLateral()
const compacto = computed(() => props.recolhivel && recolhido.value)

/** Ativo também nas páginas de dentro (ex.: /contatos/123 marca Contatos). */
function ativoNa(i: ItemNavegacao, isActive: boolean) {
  return itemAtivo(i, rota.path, rota.query, isActive)
}

// 22/12/2026: o ciclo do Toqqi e os clientes (as páginas de cada uma viram abas no topo da tela, AbasSecao); Configurações e
// Plataforma embaixo.
const visiveis = computed(() => filtrarSecoes(sessao.pode, sessao.superadmin, sessao.admin))
const principais = computed(() => visiveis.value.filter((s) => !s.rodape))
const embaixo = computed(() => visiveis.value.filter((s) => s.rodape))
function secaoAtiva(s: SecaoVisivel) {
  return paginaAtiva(s, rota.path, rota.query) !== null
}
/** A seção abre na primeira página que a pessoa pode ver. */
function destino(s: SecaoVisivel) {
  return s.visiveis[0]?.para ?? '/inicio'
}

// Pedidos de acesso esperando aprovação: o número ao lado de Equipe (relido a cada troca de página, no máximo a cada 60 s).
const pedidos = usarPedidosAcesso()
// Feedback: as respostas novas da equipe Toqqi (botão "Feedback", para todos) e, para a equipe, os feedbacks que pedem
// atenção (ao lado de Plataforma). Mesmo ritmo dos pedidos de acesso.
const feedback = usarFeedback()
// 0036: as decisões do Toqqi esperando aceite (ao lado de Decisões), no mesmo ritmo.
const decisoes = usarDecisoes()
// 0038: o número de cada etapa do ciclo, embaixo do nome.
const ciclo = usarCiclo()
watch(
  () => rota.fullPath,
  () => {
    void pedidos.atualizar(sessao.pode('equipe.gerenciar'))
    if (sessao.pode('decisoes.aceitar')) void decisoes.atualizar()
    void ciclo.atualizar()
    void feedback.atualizarNovidades()
    void feedback.atualizarAtencao(sessao.superadmin)
  },
  { immediate: true },
)
function contagem(i: ItemNavegacao): number {
  if (i.contador === 'pedidosAcesso') return pedidos.total.value
  if (i.contador === 'feedbackPlataforma') return feedback.atencao.value
  if (i.contador === 'decisoes') return decisoes.resumo.value?.pendentes ?? 0
  return 0
}
/** O número da seção: a soma das páginas (decisões no Início, pedidos de acesso em Configurações). */
function contagemSecao(s: SecaoVisivel): number {
  return s.visiveis.reduce((t, i) => t + contagem(i), 0)
}
function textoContagemSecao(s: SecaoVisivel): string {
  return s.visiveis.filter((i) => contagem(i) > 0).map(textoContagem).join(', ')
}
function textoContagem(i: ItemNavegacao): string {
  const n = contagem(i)
  if (i.contador === 'decisoes') return textoDecisoes(n)
  return i.contador === 'feedbackPlataforma' ? textoAtencao(n) : textoPedidos(n)
}

function classes(ativo: boolean) {
  return [
    'group relative flex items-center rounded-xl py-2.5 text-sm font-semibold transition-colors',
    compacto.value ? 'justify-center px-0' : 'gap-3 px-3',
    ativo ? 'bg-marca-suave text-marca-texto' : 'text-texto-suave hover:bg-superficie-2 hover:text-texto',
  ]
}
function chave(i: ItemNavegacao) {
  return i.para
}
// Dica ao lado do ícone, com o menu recolhido (aparece ao passar o mouse ou ao chegar pelo teclado).
const classeDica =
  'pointer-events-none absolute left-full top-1/2 z-10 ml-3 -translate-y-1/2 whitespace-nowrap rounded-lg bg-texto px-2.5 py-1.5 ' +
  'text-xs font-semibold text-superficie opacity-0 shadow-lg transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100'
</script>

<template>
  <div class="flex h-full flex-col">
    <div class="flex h-16 shrink-0 items-center" :class="compacto ? 'justify-center px-3' : 'px-5'">
      <RouterLink v-if="compacto" to="/inicio" class="rounded-lg" aria-label="Toqqi, início">
        <img :src="logo" alt="" aria-hidden="true" class="size-9" />
      </RouterLink>
      <RouterLink v-else to="/inicio" class="rounded-lg" aria-label="Toqqi, início" @click="$emit('navegou')"><Marca /></RouterLink>
    </div>
    <nav
      id="menu-lateral"
      aria-label="Menu principal"
      class="flex flex-1 flex-col gap-4 px-3 pb-4 pt-2"
      :class="compacto ? 'overflow-visible' : 'overflow-y-auto'"
    >
      <ul class="flex flex-col gap-0.5" data-grupo-menu="principal">
        <li v-for="(sec, i) in principais" :key="sec.rotulo" class="relative" :class="!sec.etapa && principais[i - 1]?.etapa ? 'mt-3 border-t border-borda pt-3' : ''">
          <!-- a linha que liga uma etapa do ciclo à seguinte -->
          <span v-if="sec.etapa && principais[i + 1]?.etapa" class="absolute -bottom-2.5 z-[1] h-4 w-px bg-borda-forte" :class="compacto ? 'left-1/2' : 'left-[1.375rem]'" aria-hidden="true" />
          <RouterLink v-slot="{ href, navigate }" :to="destino(sec)" custom>
            <a :href="href" :class="classes(secaoAtiva(sec))" :aria-current="secaoAtiva(sec) ? 'page' : undefined" data-secao-menu @click="(e) => { navigate(e); $emit('navegou') }">
              <component :is="sec.icone" class="size-5 shrink-0" aria-hidden="true" />
              <span :class="compacto ? 'sr-only' : 'flex-1'">
                {{ sec.rotulo }}<span v-if="contagemSecao(sec) > 0" class="sr-only">, {{ textoContagemSecao(sec) }}</span>
                <span v-if="!compacto && sec.etapa && ciclo.textos.value[sec.etapa]" class="block text-xs font-medium tabular-nums text-texto-suave" :data-numero-ciclo="sec.etapa">{{ ciclo.textos.value[sec.etapa] }}</span>
              </span>
              <span
                v-if="contagemSecao(sec) > 0 && !compacto"
                class="min-w-5 rounded-full bg-marca-forte px-1.5 text-center text-xs font-bold text-white"
                aria-hidden="true"
                data-contador-menu
              >{{ contagemSecao(sec) }}</span>
              <span
                v-else-if="contagemSecao(sec) > 0"
                class="absolute right-2 top-1.5 size-2 rounded-full bg-marca-forte ring-2 ring-superficie"
                aria-hidden="true"
                data-contador-menu
              />
              <span v-if="compacto" aria-hidden="true" :class="classeDica">{{ sec.rotulo }}<template v-if="contagemSecao(sec) > 0"> · {{ textoContagemSecao(sec) }}</template></span>
            </a>
          </RouterLink>
        </li>
      </ul>
      <ul v-if="embaixo.length" class="mt-auto flex flex-col gap-0.5" data-grupo-menu="ajustes">
        <li v-for="sec in embaixo" :key="sec.rotulo">
          <RouterLink v-slot="{ href, navigate }" :to="destino(sec)" custom>
            <a :href="href" :class="classes(secaoAtiva(sec))" :aria-current="secaoAtiva(sec) ? 'page' : undefined" data-secao-menu @click="(e) => { navigate(e); $emit('navegou') }">
              <component :is="sec.icone" class="size-5 shrink-0" aria-hidden="true" />
              <span :class="compacto ? 'sr-only' : 'flex-1'">
                {{ sec.rotulo }}<span v-if="contagemSecao(sec) > 0" class="sr-only">, {{ textoContagemSecao(sec) }}</span>
              </span>
              <span
                v-if="contagemSecao(sec) > 0 && !compacto"
                class="min-w-5 rounded-full bg-marca-forte px-1.5 text-center text-xs font-bold text-white"
                aria-hidden="true"
                data-contador-menu
              >{{ contagemSecao(sec) }}</span>
              <span
                v-else-if="contagemSecao(sec) > 0"
                class="absolute right-2 top-1.5 size-2 rounded-full bg-marca-forte ring-2 ring-superficie"
                aria-hidden="true"
                data-contador-menu
              />
              <span v-if="compacto" aria-hidden="true" :class="classeDica">{{ sec.rotulo }}<template v-if="contagemSecao(sec) > 0"> · {{ textoContagemSecao(sec) }}</template></span>
            </a>
          </RouterLink>
        </li>
      </ul>
    </nav>
    <div class="flex shrink-0 flex-col gap-0.5 border-t border-borda p-3">
      <!-- Ajuda (etapa 5b): também na gaveta do celular, que não tem o botão de recolher. -->
      <RouterLink v-for="item in navegacaoRodape" :key="chave(item)" v-slot="{ href, navigate, isActive }" :to="item.para" custom>
        <a :href="href" :class="classes(ativoNa(item, isActive))" :aria-current="ativoNa(item, isActive) ? 'page' : undefined" @click="(e) => { navigate(e); $emit('navegou') }">
          <component :is="item.icone" class="size-5 shrink-0" aria-hidden="true" />
          <span :class="compacto ? 'sr-only' : 'flex-1'">{{ item.rotulo }}</span>
          <span v-if="compacto" aria-hidden="true" :class="classeDica">{{ item.rotulo }}</span>
        </a>
      </RouterLink>
      <!-- Feedback: abre a janela por cima da tela atual (leva o caminho e o título dela). -->
      <button type="button" :class="classes(false)" class="w-full" data-botao-feedback @click="feedback.abrir(); $emit('navegou')">
        <MessageSquareHeart class="size-5 shrink-0" aria-hidden="true" />
        <span :class="compacto ? 'sr-only' : 'flex-1 text-left'">
          Feedback<span v-if="feedback.novidades.value > 0" class="sr-only">, {{ textoNovidades(feedback.novidades.value) }}</span>
        </span>
        <span
          v-if="feedback.novidades.value > 0 && !compacto"
          class="min-w-5 rounded-full bg-marca-forte px-1.5 text-center text-xs font-bold text-white"
          aria-hidden="true"
          data-contador-feedback
        >{{ feedback.novidades.value }}</span>
        <span
          v-else-if="feedback.novidades.value > 0"
          class="absolute right-2 top-1.5 size-2 rounded-full bg-marca-forte ring-2 ring-superficie"
          aria-hidden="true"
          data-contador-feedback
        />
        <span v-if="compacto" aria-hidden="true" :class="classeDica">
          Feedback<template v-if="feedback.novidades.value > 0"> · {{ textoNovidades(feedback.novidades.value) }}</template>
        </span>
      </button>
      <button
        v-if="recolhivel"
        type="button"
        :class="classes(false)"
        class="w-full"
        aria-controls="menu-lateral"
        :aria-expanded="!compacto"
        @click="alternar"
      >
        <PanelLeftOpen v-if="compacto" class="size-5 shrink-0" aria-hidden="true" />
        <PanelLeftClose v-else class="size-5 shrink-0" aria-hidden="true" />
        <span :class="compacto ? 'sr-only' : 'flex-1 text-left'">{{ compacto ? 'Expandir menu' : 'Recolher menu' }}</span>
        <span v-if="compacto" aria-hidden="true" :class="classeDica">Expandir menu</span>
      </button>
    </div>
  </div>
</template>
