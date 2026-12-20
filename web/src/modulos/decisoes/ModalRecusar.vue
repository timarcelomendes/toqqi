<script setup lang="ts">
// Recusar com o motivo (0036), em um toque; opcional: um detalhe e o porquê como Regra da casa, para o Toqqi aprender.
import { reactive, ref, useId, watch } from 'vue'
import { decisoesApi, type Decisao, type MotivoRecusa } from '@/api'
import { useFormulario } from '@/composables/formulario'
import Alerta from '@/components/ui/Alerta.vue'
import AreaTexto from '@/components/ui/AreaTexto.vue'
import Botao from '@/components/ui/Botao.vue'
import Campo from '@/components/ui/Campo.vue'
import CaixaSelecao from '@/components/ui/CaixaSelecao.vue'
import Modal from '@/components/ui/Modal.vue'
import { MOTIVOS_RECUSA } from './logica'

const props = defineProps<{ decisao: Decisao }>()
const aberto = defineModel<boolean>('aberto', { default: false })
const emit = defineEmits<{ recusada: [Decisao] }>()

const { enviando, erroGeral, erros, executar, limpar } = useFormulario()
const locais = reactive<Record<string, string | undefined>>({})
const motivo = ref<MotivoRecusa | null>(null)
const detalhe = ref('')
const guardar = ref(false)
const regra = ref('')
const nome = `motivo-${useId()}`

watch(aberto, (v) => {
  if (!v) return
  limpar()
  for (const k of Object.keys(locais)) delete locais[k]
  motivo.value = null
  detalhe.value = ''
  guardar.value = false
  regra.value = ''
})

const erro = (c: string) => locais[c] ?? erros[c] ?? null

async function recusar() {
  for (const k of Object.keys(locais)) delete locais[k]
  if (!motivo.value) locais.motivo = 'Escolha o motivo.'
  if (guardar.value && regra.value.trim().length < 3) locais.regra = 'Escreva a regra (pelo menos 3 letras).'
  if (Object.values(locais).some(Boolean)) return
  const r = await executar(() =>
    decisoesApi.recusar(props.decisao.id, {
      motivo: motivo.value!,
      detalhe: detalhe.value.trim() || null,
      regra: guardar.value ? regra.value.trim() : undefined,
    }),
  )
  if (!r) return
  emit('recusada', r)
  aberto.value = false
}
</script>

<template>
  <Modal v-model:aberto="aberto" titulo="Recusar a decisão" :descricao="decisao.titulo" :bloqueado="enviando">
    <form :id="`form-recusar-${decisao.id}`" class="flex flex-col gap-4" novalidate data-modal-recusar @submit.prevent="recusar">
      <Alerta v-if="erroGeral && !Object.keys(erros).length" tom="erro">{{ erroGeral }}</Alerta>
      <fieldset>
        <legend class="text-sm font-semibold text-texto">Por quê?</legend>
        <div class="mt-2 grid gap-2 sm:grid-cols-2" role="radiogroup" :aria-invalid="erro('motivo') ? 'true' : undefined">
          <label
            v-for="m in MOTIVOS_RECUSA"
            :key="m.valor"
            class="flex min-h-11 cursor-pointer items-center gap-2.5 rounded-xl border px-3 py-2 text-sm transition-colors"
            :class="motivo === m.valor ? 'border-marca bg-marca-suave text-texto' : 'border-borda hover:bg-superficie-2'"
            :data-motivo="m.valor"
          >
            <input v-model="motivo" type="radio" :name="nome" :value="m.valor" class="size-4 accent-[var(--t-marca-forte)]" />
            {{ m.rotulo }}
          </label>
        </div>
        <p v-if="erro('motivo')" class="mt-1.5 text-sm font-medium text-erro">{{ erro('motivo') }}</p>
      </fieldset>
      <Campo v-model="detalhe" rotulo="Detalhe" opcional maxlength="300" :erro="erro('detalhe')" />
      <div class="rounded-xl border border-borda p-3.5">
        <CaixaSelecao
          v-model="guardar"
          rotulo="Guardar como regra da casa"
          descricao="Para o Toqqi decidir diferente nas próximas vezes."
        />
        <AreaTexto
          v-if="guardar"
          v-model="regra"
          class="mt-3"
          rotulo="Regra"
          :linhas="2"
          :maximo="300"
          :erro="erro('regra')"
          dica="Ex.: Contas acima de R$ 10 mil, o gestor liga pessoalmente."
          data-campo-regra
        />
      </div>
    </form>
    <template #rodape>
      <Botao variante="secundario" :desabilitado="enviando" @click="aberto = false">Cancelar</Botao>
      <Botao tipo="submit" variante="perigo-suave" :form="`form-recusar-${decisao.id}`" :carregando="enviando" data-confirmar-recusa>
        Recusar
      </Botao>
    </template>
  </Modal>
</template>
