<script setup lang="ts" generic="T extends string | number">
// 0038: um pedaço de frase que se troca no lugar ("[Carla] fala [hoje] com o Marcos, pelo [WhatsApp]"). Por baixo é um
// <select> de verdade, transparente por cima do texto: teclado, leitor de tela e a lista do celular funcionam sozinhos.
// Com uma opção só, é texto comum.
import { computed } from 'vue'

const props = defineProps<{ rotulo: string; opcoes: { valor: T; rotulo: string }[]; desabilitado?: boolean }>()
const valor = defineModel<T>({ required: true })
const texto = computed(() => props.opcoes.find((o) => o.valor === valor.value)?.rotulo ?? '')

function trocar(e: Event) {
  const o = props.opcoes[(e.target as HTMLSelectElement).selectedIndex]
  if (o) valor.value = o.valor
}
</script>

<template>
  <span v-if="opcoes.length < 2">{{ texto }}</span>
  <span
    v-else
    class="relative inline-block rounded-t-sm border-b-2 border-marca bg-marca-suave px-px leading-snug transition-colors hover:bg-marca/20 has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-foco"
  >
    <span aria-hidden="true">{{ texto }}</span>
    <select
      class="absolute inset-0 size-full cursor-pointer text-base opacity-0 disabled:cursor-not-allowed"
      :aria-label="rotulo"
      :disabled="desabilitado"
      :value="valor"
      @change="trocar"
    >
      <option v-for="o in opcoes" :key="o.valor" :value="o.valor">{{ o.rotulo }}</option>
    </select>
  </span>
</template>
