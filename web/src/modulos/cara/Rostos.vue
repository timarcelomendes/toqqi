<script setup lang="ts">
// Uma fila de carinhas em que cada uma é um cliente, maior quanto mais compra. Tocar numa a escolhe (v-model) ou, com
// `leva`, abre a tela dela.
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import Cara from './Cara.vue'
import type { Humor } from './humor'
import { raioDe } from './turma'
import { usarCelular } from './usarCelular'

export interface Rosto {
  id: number
  nome: string
  humor: Humor
  valor: number | null
  /** O tamanho, quando a mesma régua vale para mais de uma fila. */
  lado?: number
}
const props = withDefaults(defineProps<{ rostos: Rosto[]; laranja?: boolean; leva?: (id: number) => string; rotulo: string; menor?: number; maior?: number }>(), { menor: 22, maior: 36 })
const escolhido = defineModel<number | null>({ default: null })
const celular = usarCelular()
const CABEM = computed(() => (celular.value ? 18 : 30))
const todos = ref(false)
const lista = computed(() => {
  const raio = raioDe(props.rostos.map((r) => r.valor), props.menor, props.maior)
  // cortar um só não vale a pena
  const quem = todos.value || props.rostos.length <= CABEM.value + 1 ? props.rostos : props.rostos.slice(0, CABEM.value)
  return quem.map((r) => ({ ...r, lado: r.lado ?? Math.round(raio(r.valor) * 2) }))
})
</script>

<template>
  <div class="fila" role="group" :aria-label="rotulo" data-rostos>
    <component
      :is="leva ? RouterLink : 'button'"
      v-for="r in lista"
      :key="r.id"
      v-bind="leva ? { to: leva(r.id) } : { type: 'button', 'aria-pressed': escolhido === r.id }"
      class="um"
      :aria-label="r.nome"
      :title="r.nome"
      :data-rosto="r.nome"
      @click="leva || (escolhido = r.id)"
    ><Cara :humor="r.humor" :laranja="laranja" :lado="r.lado" :semente="r.id" /></component>
    <button v-if="lista.length < rostos.length" type="button" class="mais" @click="todos = true">mais {{ (rostos.length - lista.length).toLocaleString('pt-BR') }}</button>
  </div>
</template>

<style scoped>
.fila { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 10px; }
.um { display: grid; place-items: center; min-width: 44px; min-height: 44px; border-radius: 50% !important; transition: transform 0.25s var(--anda); }
.um:hover { transform: scale(1.06); }
.um[aria-pressed='true'] :deep(.rosto) { border-radius: 50%; box-shadow: 0 0 0 4px var(--fundo), 0 0 0 6.5px var(--tinta); }
.mais { min-height: 44px; padding: 0 16px; border-radius: 999px; background: var(--nevoa); font-size: 14.5px; font-weight: 600; }
</style>
