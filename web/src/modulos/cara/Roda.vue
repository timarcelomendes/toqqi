<script setup lang="ts">
// As carinhas do dia, em fila: no meio e em laranja, quem está em cena; à esquerda, os já vistos; à direita, quem espera. Ao
// dar um toque, uma bolinha sai do botão, voa até a carinha e ela sente. No fim do dia, sobra o Toqqi, piscando.
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import Cara from './Cara.vue'
import type { Humor } from './humor'
import { usarCelular } from './usarCelular'

export interface NaRoda {
  chave: number | string
  nome: string
  humor: Humor
  /** Em cena sem pedir toque (a tela do cliente): cinza. */
  calma?: boolean
  /** Já recebeu o toque de hoje. */
  dado?: boolean
  /** Ficou para depois ou não precisa. */
  apagada?: boolean
}
/** `abre`: tocar em quem está em cena leva à tela dele. `sozinha`: a tela de um cliente só, sem nada para tocar. */
const props = defineProps<{ itens: NaRoda[]; vez: number; fim?: boolean; batendo?: boolean; abre?: boolean; sozinha?: boolean }>()
defineEmits<{ escolher: [i: number]; abrir: [] }>()

const celular = usarCelular()
const PERTO = computed(() => (celular.value ? { primeira: 96, passo: 55, cabem: 3 } : { primeira: 106, passo: 60, cabem: 5 }))
const lista = computed(() =>
  props.itens.map((it, i) => {
    const n = i - props.vez
    const { primeira, passo, cabem } = PERTO.value
    const some = props.fim || Math.abs(n) > cabem
    const x = props.fim ? 0 : n && Math.sign(n) * (primeira + (Math.abs(n) - 1) * passo)
    const escala = n || props.fim ? (props.fim ? 0.2 : 0.46) : 1
    return { ...it, i, meio: !n && !props.fim, some, estilo: { transform: `translateX(${x}px) scale(${escala})`, opacity: some ? 0 : n && it.apagada ? 0.45 : 1 } }
  }),
)

// ---- a bolinha que voa do botão até a carinha ----
const roda = ref<HTMLElement | null>(null)
const voando = ref<{ x: string; y: string } | null>(null)
const sentiu = ref(false)
let espera: ReturnType<typeof setTimeout> | undefined
/** `botao`: de onde ela sai. */
function tocar(botao: DOMRect) {
  const r = roda.value?.getBoundingClientRect()
  if (!r) return
  // em tela baixa a fila encolhe (zoom): as medidas da tela voltam para as dela
  const z = r.height / 104 || 1
  voando.value = { x: `${(botao.left + botao.width / 2 - r.left - r.width / 2) / z - 43}px`, y: `${(botao.top + botao.height / 2 - r.top) / z - 17}px` }
  clearTimeout(espera)
  espera = setTimeout(() => {
    voando.value = null
    sentiu.value = true
  }, 400)
}
watch([() => props.vez, () => props.batendo], () => {
  if (props.batendo) return
  clearTimeout(espera)
  voando.value = null
  sentiu.value = false
})
onBeforeUnmount(() => clearTimeout(espera))
defineExpose({ tocar })
</script>

<template>
  <div ref="roda" class="roda" data-roda>
    <component
      :is="sozinha ? 'div' : 'button'"
      v-for="it in lista"
      :key="it.chave"
      class="lugar"
      v-bind="sozinha ? {} : { type: 'button', disabled: it.meio && !abre, 'aria-label': it.meio ? `Abrir ${it.nome}` : it.nome }"
      :style="it.estilo"
      :inert="it.some"
      :data-na-roda="it.nome"
      :data-em-cena="it.meio ? '' : undefined"
      @click="sozinha || (it.meio ? $emit('abrir') : $emit('escolher', it.i))"
    >
      <span class="block" :class="{ sente: it.meio && sentiu }"><Cara :humor="it.humor" :laranja="it.meio && !it.calma" :semente="Number(it.chave) || 0" /></span>
      <i class="c-ponto" :style="{ opacity: it.dado || (it.meio && sentiu) ? 1 : 0 }" />
    </component>
    <div class="lugar" :style="{ transform: `scale(${fim ? 1 : 0.2})`, opacity: fim ? 1 : 0 }" :data-fim="fim ? '' : undefined"><Cara humor="pisca" laranja /></div>
    <span v-if="voando" class="voa" aria-hidden="true" :style="{ '--de': voando.x }"><i :style="{ '--de': voando.y }" /></span>
  </div>
</template>

<style scoped>
.roda { position: relative; height: 104px; margin-top: clamp(14px, 2.6vh, 30px); }
.lugar { position: absolute; left: 50%; top: 0; width: 104px; height: 104px; margin-left: -52px; border-radius: 50%; transition: transform 0.65s var(--anda), opacity 0.4s; }
div.lugar { pointer-events: none; }
.sente { animation: sente 0.5s ease-out; }
.sente :deep(.olhos) { animation: pisca-ja 0.5s !important; }
@keyframes sente { 28% { transform: translateX(-7px) scale(0.93, 1.03); } 62% { transform: translateX(3px) scale(1.03, 0.98); } }
@keyframes pisca-ja { 0%, 55%, 100% { transform: none; } 22%, 38% { transform: scaleY(0.08); } }
.voa { position: absolute; left: calc(50% + 32px); top: 6px; animation: voa-x 0.42s cubic-bezier(0.2, 0.6, 0.4, 1) both; }
.voa i { display: block; width: 22px; height: 22px; border-radius: 50%; background: var(--coral); animation: voa-y 0.42s cubic-bezier(0.5, 0, 0.6, 1) both; }
@keyframes voa-x { from { transform: translateX(var(--de)); } }
@keyframes voa-y { from { transform: translateY(var(--de)); } }
@media (max-width: 719.98px) { .roda { margin-top: 12px; } }
@media (max-width: 719.98px) and (max-height: 760px) { .roda { zoom: 0.8; } }
</style>
