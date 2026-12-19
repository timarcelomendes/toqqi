<script setup lang="ts">
// 19/12/2026: quando sai a pesquisa da nota (Bling) ou do pedido faturado (Omie). No e-commerce a nota é emitida
// antes de o cliente receber: com alguns dias, ele avalia com o produto na mão. Salva ao escolher.
import Selecao from '@/components/ui/Selecao.vue'
import { OPCOES_DIAS_APOS_NOTA } from './logicaCrm'

defineProps<{ desabilitado?: boolean; evento: string }>()
const dias = defineModel<number>({ required: true })
const emit = defineEmits<{ escolher: [dias: number] }>()

function escolher(v: number | '') {
  const n = Number(v) || 0
  dias.value = n
  emit('escolher', n)
}
</script>

<template>
  <Selecao
    :model-value="dias"
    rotulo="Quando enviar a pesquisa"
    :opcoes="OPCOES_DIAS_APOS_NOTA"
    :desabilitado="desabilitado"
    :dica="`Vende pela internet? A ${evento} sai antes de o cliente receber: escolha alguns dias para ele avaliar com o produto na mão.`"
    data-dias-apos-nota
    @update:model-value="escolher"
  />
</template>
