<script setup lang="ts">
// Ajustar antes de aceitar (0036): o canal (entre os que servem para o contato), a mensagem, o assunto do e-mail e,
// se quiser, o que mudou como Regra da casa (o Toqqi passa a escrever assim). Aceitar daqui já aceita a decisão.
import { computed, reactive, ref, watch } from 'vue'
import { decisoesApi, type CanalDecisao, type Decisao } from '@/api'
import { useFormulario } from '@/composables/formulario'
import Alerta from '@/components/ui/Alerta.vue'
import AreaTexto from '@/components/ui/AreaTexto.vue'
import Botao from '@/components/ui/Botao.vue'
import BotoesSegmentados from '@/components/ui/BotoesSegmentados.vue'
import Campo from '@/components/ui/Campo.vue'
import CaixaSelecao from '@/components/ui/CaixaSelecao.vue'
import Modal from '@/components/ui/Modal.vue'
import { MAX_TEXTO, ROTULOS_CANAL, validarAjuste } from './logica'

const props = defineProps<{ decisao: Decisao }>()
const aberto = defineModel<boolean>('aberto', { default: false })
const emit = defineEmits<{ aceita: [Decisao] }>()

const { enviando, erroGeral, erros, executar, limpar } = useFormulario()
const locais = reactive<Record<string, string | undefined>>({})
const canal = ref<CanalDecisao>(props.decisao.canal)
const texto = ref('')
const assunto = ref('')
const editado = ref(false)
const guardar = ref(false)
const regra = ref('')

watch(aberto, (v) => {
  if (!v) return
  limpar()
  for (const k of Object.keys(locais)) delete locais[k]
  canal.value = props.decisao.canal
  texto.value = props.decisao.texto ?? ''
  assunto.value = props.decisao.assunto ?? ''
  editado.value = false
  guardar.value = false
  regra.value = ''
})

const opcoesCanal = computed(() =>
  (props.decisao.canais.length ? props.decisao.canais : [{ valor: props.decisao.canal, rotulo: props.decisao.canal_rotulo }]).map((c) => ({
    valor: c.valor,
    rotulo: ROTULOS_CANAL[c.valor],
  })),
)
const trocouCanal = computed(() => canal.value !== props.decisao.canal)
/** Trocou de canal sem mexer no texto: o Toqqi usa a mensagem pronta do canal novo. */
const textoDoCanalNovo = computed(() => trocouCanal.value && !editado.value)
const rotuloTexto = computed(() => (canal.value === 'ligacao' ? 'Roteiro da ligação' : 'Mensagem'))
const erro = (c: string) => locais[c] ?? erros[c] ?? null

function aoEditar(v: string) {
  texto.value = v
  editado.value = true
}

async function aceitar() {
  for (const k of Object.keys(locais)) delete locais[k]
  if (!textoDoCanalNovo.value) Object.assign(locais, validarAjuste(canal.value, texto.value))
  if (guardar.value && regra.value.trim().length < 3) locais.regra = 'Escreva a regra (pelo menos 3 letras).'
  if (Object.values(locais).some(Boolean)) return
  const r = await executar(() =>
    decisoesApi.aceitar(props.decisao.id, {
      canal: trocouCanal.value ? canal.value : undefined,
      texto: textoDoCanalNovo.value ? undefined : texto.value.trim(),
      assunto: canal.value === 'email' ? assunto.value.trim() || undefined : undefined,
      regra: guardar.value ? regra.value.trim() : undefined,
    }),
  )
  if (!r) return
  emit('aceita', r)
  aberto.value = false
}
</script>

<template>
  <Modal
    v-model:aberto="aberto"
    titulo="Ajustar e aceitar"
    :descricao="decisao.titulo"
    tamanho="lg"
    :bloqueado="enviando"
  >
    <form :id="`form-ajustar-${decisao.id}`" class="flex flex-col gap-4" novalidate data-modal-ajustar @submit.prevent="aceitar">
      <Alerta v-if="erroGeral && !Object.keys(erros).length" tom="erro">{{ erroGeral }}</Alerta>
      <div v-if="opcoesCanal.length > 1">
        <BotoesSegmentados v-model="canal" :opcoes="opcoesCanal" rotulo="Por onde falar com o cliente" />
        <p v-if="erro('canal')" class="mt-1.5 text-sm text-erro">{{ erro('canal') }}</p>
      </div>
      <Alerta v-if="textoDoCanalNovo" tom="info" data-texto-canal-novo>
        Ao trocar para {{ ROTULOS_CANAL[canal].toLowerCase() }}, o Toqqi usa a mensagem pronta desse canal. Se quiser, escreva a sua abaixo.
      </Alerta>
      <Campo
        v-if="canal === 'email'"
        v-model="assunto"
        rotulo="Assunto do e-mail"
        opcional
        maxlength="150"
        :erro="erro('assunto')"
        data-campo-assunto
      />
      <AreaTexto
        :model-value="texto"
        :rotulo="rotuloTexto"
        :linhas="canal === 'email' ? 9 : 6"
        :maximo="MAX_TEXTO"
        contador
        :erro="erro('texto')"
        :dica="canal === 'ligacao' ? 'Só para quem vai ligar: o cliente não recebe este texto.' : 'O cliente recebe exatamente este texto.'"
        data-campo-texto
        @update:model-value="aoEditar"
      />
      <div class="rounded-xl border border-borda p-3.5">
        <CaixaSelecao
          v-model="guardar"
          rotulo="Guardar o que mudei como regra da casa"
          descricao="O Toqqi passa a seguir essa regra nas próximas decisões."
        />
        <AreaTexto
          v-if="guardar"
          v-model="regra"
          class="mt-3"
          rotulo="Regra"
          :linhas="2"
          :maximo="300"
          :erro="erro('regra')"
          dica="Ex.: No e-mail, sempre ofereça uma ligação."
          data-campo-regra
        />
      </div>
    </form>
    <template #rodape>
      <Botao variante="secundario" :desabilitado="enviando" @click="aberto = false">Cancelar</Botao>
      <Botao tipo="submit" :form="`form-ajustar-${decisao.id}`" :carregando="enviando" data-aceitar-ajustes>Aceitar com os ajustes</Botao>
    </template>
  </Modal>
</template>
