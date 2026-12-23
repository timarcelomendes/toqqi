<script setup lang="ts" generic="T extends string | number">
// Uma palavra da frase que se troca no lugar ("[Carla] dá um toque em Marcos [hoje]"). No computador, abre uma lista laranja
// ali mesmo (setas, Enter e Esc funcionam); no celular, a lista do próprio aparelho. Com uma opção só, é texto comum.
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
/** Perto da beirada da janela, a lista abre para o outro lado. */
const paraEsquerda = ref(false)
const LARGURA_LISTA = 230

async function abrir() {
  marcada.value = Math.max(0, props.opcoes.findIndex((o) => o.valor === valor.value))
  paraEsquerda.value = (raiz.value?.getBoundingClientRect().left ?? 0) + LARGURA_LISTA > window.innerWidth
  aberta.value = true
  await nextTick()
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
const fora = (e: MouseEvent) => !raiz.value?.contains(e.target as Node) && fechar(false)
watch(aberta, (v) => (v ? document.addEventListener('mousedown', fora) : document.removeEventListener('mousedown', fora)))
onBeforeUnmount(() => document.removeEventListener('mousedown', fora))

const trocar = (e: Event) => escolher((e.target as HTMLSelectElement).selectedIndex)
</script>

<template>
  <span v-if="opcoes.length < 2 || desabilitado">{{ texto }}</span>
  <span v-else-if="deToque" class="palavra relative inline-block">
    <span aria-hidden="true">{{ texto }}</span>
    <select class="absolute inset-0 size-full cursor-pointer opacity-0" :aria-label="rotulo" :value="valor" @change="trocar">
      <option v-for="o in opcoes" :key="o.valor" :value="o.valor">{{ o.rotulo }}</option>
    </select>
  </span>
  <span v-else ref="raiz" class="relative inline-block">
    <button ref="botao" type="button" class="palavra" aria-haspopup="listbox" :aria-expanded="aberta" :aria-label="`${rotulo}: ${texto}. Trocar`" @click="aberta ? fechar() : abrir()" @keydown.down.prevent="abrir">{{ texto }}</button>
    <span
      v-if="aberta"
      ref="lista"
      role="listbox"
      tabindex="-1"
      :aria-label="rotulo"
      :aria-activedescendant="`${id}-${marcada}`"
      class="chega absolute top-[1.5em] z-40 flex max-h-80 min-w-48 flex-col overflow-y-auto rounded-[22px] bg-[var(--coral)] p-2 text-left text-[17px] font-semibold leading-6 tracking-normal text-[var(--tinta)] shadow-[0_0_0_5px_var(--dia)] !outline-none"
      :class="paraEsquerda ? '-right-3.5' : '-left-3.5'"
      @keydown="teclar"
    >
      <span
        v-for="(o, i) in opcoes"
        :id="`${id}-${i}`"
        :key="o.valor"
        role="option"
        :aria-selected="o.valor === valor"
        class="flex min-h-11 shrink-0 cursor-pointer items-center whitespace-nowrap rounded-[14px] px-3.5"
        :class="i === marcada ? 'bg-[var(--tinta)] text-[var(--luz)]' : ''"
        @mousemove="marcada = i"
        @click="escolher(i)"
      >{{ o.rotulo }}</span>
    </span>
  </span>
</template>
