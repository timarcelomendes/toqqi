<script setup lang="ts" generic="T extends string | number">
// Uma palavra da frase que se troca no lugar ("[Carla] manda [hoje], pelo [WhatsApp]"). No computador, abre uma lista ali
// mesmo (setas, Enter e Esc funcionam); no celular, a lista do próprio aparelho. Com uma opção só, é texto comum.
import { computed, nextTick, onBeforeUnmount, ref, useId, watch } from 'vue'

const props = defineProps<{ rotulo: string; opcoes: { valor: T; rotulo: string }[]; desabilitado?: boolean }>()
const valor = defineModel<T>({ required: true })
const id = useId()
const texto = computed(() => props.opcoes.find((o) => o.valor === valor.value)?.rotulo ?? '')
const deToque = typeof window !== 'undefined' && !!window.matchMedia?.('(pointer: coarse)').matches

const aberta = ref(false)
const raiz = ref<HTMLElement | null>(null)
const botao = ref<HTMLButtonElement | null>(null)
const lista = ref<HTMLElement | null>(null)
const marcada = ref(0)
/** Para cima, por cima da mensagem; sem espaço (perto do alto da tela), para baixo. */
const paraBaixo = ref(false)
/** Quanto andar para o lado para caber na tela. */
const desvio = ref(0)

async function abrir() {
  marcada.value = Math.max(0, props.opcoes.findIndex((o) => o.valor === valor.value))
  paraBaixo.value = false
  desvio.value = 0
  aberta.value = true
  await nextTick()
  const r = lista.value?.getBoundingClientRect()
  if (r) {
    paraBaixo.value = r.top < 84
    desvio.value = r.left < 12 ? 12 - r.left : r.right > window.innerWidth - 12 ? window.innerWidth - 12 - r.right : 0
  }
  lista.value?.focus({ preventScroll: true })
}
function fechar(devolver = true) {
  aberta.value = false
  if (devolver) botao.value?.focus({ preventScroll: true })
}
function escolher(i: number) {
  const o = props.opcoes[i]
  if (o) valor.value = o.valor
  fechar()
}
function teclar(e: KeyboardEvent) {
  const n = props.opcoes.length
  if (e.key === 'ArrowDown') marcada.value = (marcada.value + 1) % n
  else if (e.key === 'ArrowUp') marcada.value = (marcada.value - 1 + n) % n
  else if (e.key === 'Home') marcada.value = 0
  else if (e.key === 'End') marcada.value = n - 1
  else if (e.key === 'Enter' || e.key === ' ') escolher(marcada.value)
  else if (e.key === 'Escape') fechar()
  else if (e.key === 'Tab') return fechar(false)
  else return
  e.preventDefault()
  e.stopPropagation()
}
watch(marcada, (i) => document.getElementById(`${id}-${i}`)?.scrollIntoView?.({ block: 'nearest' }), { flush: 'post' })
const fora = (e: MouseEvent) => !raiz.value?.contains(e.target as Node) && fechar(false)
watch(aberta, (v) => (v ? document.addEventListener('mousedown', fora) : document.removeEventListener('mousedown', fora)))
onBeforeUnmount(() => document.removeEventListener('mousedown', fora))

const trocar = (e: Event) => escolher((e.target as HTMLSelectElement).selectedIndex)
</script>

<template>
  <span v-if="opcoes.length < 2 || desabilitado" class="text-[var(--tinta)]">{{ texto }}</span>
  <span v-else-if="deToque" class="c-palavra relative inline-block">
    <span aria-hidden="true">{{ texto }}</span>
    <select class="absolute inset-x-0 -top-2.5 h-[calc(100%+20px)] w-full cursor-pointer opacity-0" :aria-label="rotulo" :value="valor" @change="trocar">
      <option v-for="o in opcoes" :key="o.valor" :value="o.valor">{{ o.rotulo }}</option>
    </select>
  </span>
  <span v-else ref="raiz" class="relative inline-block">
    <button ref="botao" type="button" class="c-palavra" aria-haspopup="listbox" :aria-expanded="aberta" :aria-label="`${rotulo}: ${texto}. Trocar`" @click="aberta ? fechar() : abrir()" @keydown.down.prevent="abrir">{{ texto }}</button>
    <span v-if="aberta" class="lugar" :class="paraBaixo ? 'top-[calc(100%+8px)]' : 'bottom-[calc(100%+8px)]'" :style="{ marginLeft: `${desvio}px` }">
      <span ref="lista" role="listbox" tabindex="-1" class="lista" :aria-label="rotulo" :aria-activedescendant="`${id}-${marcada}`" @keydown="teclar">
        <span v-for="(o, i) in opcoes" :id="`${id}-${i}`" :key="o.valor" role="option" :aria-selected="o.valor === valor" class="opcao" :class="{ marcada: i === marcada, escolhida: o.valor === valor }" @mousemove="marcada = i" @click="escolher(i)">{{ o.rotulo }}</span>
      </span>
    </span>
  </span>
</template>

<style scoped>
.lugar { position: absolute; left: 50%; z-index: 9; transform: translateX(-50%); }
.lista { display: flex; flex-direction: column; min-width: 176px; max-height: 320px; padding: 8px; overflow-y: auto; border-radius: 22px; background: var(--lista); box-shadow: var(--sobe); font-size: 16px; line-height: 25px; letter-spacing: normal; animation: brota 0.2s ease-out; outline: none !important; }
.opcao { display: flex; flex: none; align-items: center; min-height: 44px; padding: 0 16px; border-radius: 14px; white-space: nowrap; font-weight: 600; color: var(--tinta); cursor: pointer; }
.marcada { background: var(--nevoa); }
.dark .marcada { background: #3a3336; }
.escolhida { font-weight: 700; }
.escolhida::after { content: ''; width: 8px; height: 8px; margin-left: auto; border-radius: 50%; background: var(--coral); }
@keyframes brota { from { opacity: 0; transform: translateY(6px); } }
</style>
