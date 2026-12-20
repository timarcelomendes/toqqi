<script setup lang="ts">
// Uma decisão do Toqqi (0036): o que fazer, o porquê, o valor em jogo, a mensagem, o que acontece ao aceitar e os três
// botões (Aceitar, Ajustar, Recusar). Tomada: a situação e o resultado. `compacto`: o cartão do Início (sem a
// alternativa e com a mensagem recolhida).
import { computed, ref } from 'vue'
import { ArrowRight, CircleAlert, MessageCircle, Mail, Phone, Sparkles } from 'lucide-vue-next'
import { decisoesApi, mensagemDoErro, type Decisao } from '@/api'
import { avisar } from '@/composables/avisos'
import { formatarMoeda } from '@/utils/formatos'
import Botao from '@/components/ui/Botao.vue'
import BotaoCopiar from '@/components/ui/BotaoCopiar.vue'
import Etiqueta from '@/components/ui/Etiqueta.vue'
import ModalAjustar from './ModalAjustar.vue'
import ModalRecusar from './ModalRecusar.vue'
import { aoAceitar, quando, recuperada, resultadoTexto, situacaoTexto } from './logica'

const props = withDefaults(defineProps<{ decisao: Decisao; compacto?: boolean }>(), { compacto: false })
const emit = defineEmits<{ atualizada: [Decisao] }>()

const aceitando = ref(false)
const ajustarAberto = ref(false)
const recusarAberto = ref(false)
const verMensagem = ref(!props.compacto)

const d = computed(() => props.decisao)
const pendente = computed(() => d.value.situacao === 'pendente')
const icone = computed(() => ({ whatsapp: MessageCircle, email: Mail, ligacao: Phone })[d.value.canal])
const rotuloTexto = computed(() => ({ whatsapp: 'Mensagem no WhatsApp', email: 'E-mail ao cliente', ligacao: 'Roteiro da ligação' })[d.value.canal])
const tomEtiqueta = computed(() => (d.value.camada === 'cliente' ? 'erro' : d.value.camada === 'semana' ? 'info' : 'marca'))
const resultado = computed(() => resultadoTexto(d.value))

async function aceitar() {
  if (aceitando.value) return
  aceitando.value = true
  try {
    const r = await decisoesApi.aceitar(d.value.id)
    avisar.sucesso(r.situacao === 'falhou' ? `A decisão não saiu: ${r.erro}` : 'Decisão aceita.')
    emit('atualizada', r)
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  } finally {
    aceitando.value = false
  }
}

function aoAjustar(r: Decisao) {
  avisar.sucesso(r.situacao === 'falhou' ? `A decisão não saiu: ${r.erro}` : 'Decisão aceita com os ajustes.')
  emit('atualizada', r)
}

function aoRecusar(r: Decisao) {
  avisar.info('Decisão recusada. O Toqqi guarda o motivo para decidir melhor.')
  emit('atualizada', r)
}
</script>

<template>
  <article
    class="flex flex-col gap-3 rounded-cartao border border-borda bg-superficie p-4 shadow-cartao sm:p-5"
    :aria-labelledby="`decisao-${d.id}-titulo`"
    :data-decisao="d.id"
    :data-situacao="d.situacao"
  >
    <div class="flex flex-wrap items-center justify-between gap-x-3 gap-y-1.5">
      <div class="flex flex-wrap items-center gap-2">
        <Etiqueta :tom="tomEtiqueta">{{ d.camada_rotulo }}</Etiqueta>
        <span class="text-xs text-texto-fraco">{{ d.tipo_rotulo }}</span>
      </div>
      <p v-if="d.valor_em_jogo" class="text-sm text-texto-suave" data-valor-em-jogo>
        <span class="font-semibold tabular-nums text-texto">{{ formatarMoeda(d.valor_em_jogo) }}</span>/mês em jogo
      </p>
    </div>

    <h3 :id="`decisao-${d.id}-titulo`" class="text-base font-bold leading-snug text-texto">{{ d.titulo }}</h3>

    <div>
      <p class="text-xs font-semibold text-texto-fraco">Por quê</p>
      <p class="mt-0.5 text-sm text-texto-suave" data-porque>{{ d.porque }}</p>
    </div>

    <div v-if="d.texto" class="rounded-xl bg-superficie-2 px-3.5 py-3">
      <div class="flex items-center justify-between gap-2">
        <p class="flex items-center gap-1.5 text-xs font-semibold text-texto-fraco">
          <component :is="icone" class="size-3.5" aria-hidden="true" />
          {{ rotuloTexto }}
          <span v-if="d.texto_origem === 'ia'" class="inline-flex items-center gap-1 font-normal">
            · <Sparkles class="size-3" aria-hidden="true" /> {{ d.canal === 'email' ? 'escrito' : 'escrita' }} pela IA
          </span>
        </p>
        <button
          v-if="compacto"
          type="button"
          class="text-xs font-semibold text-marca-texto hover:underline"
          :aria-expanded="verMensagem"
          @click="verMensagem = !verMensagem"
        >
          {{ verMensagem ? 'Esconder' : 'Ver' }}
        </button>
      </div>
      <template v-if="verMensagem">
        <p v-if="d.assunto && d.canal === 'email'" class="mt-2 text-sm text-texto"><span class="text-texto-fraco">Assunto:</span> {{ d.assunto }}</p>
        <p class="mt-2 whitespace-pre-line text-sm text-texto" data-texto>{{ d.texto }}</p>
        <p v-if="d.escrevendo" class="mt-2 text-xs text-texto-fraco">A IA está escrevendo uma mensagem sob medida; até lá, vale esta.</p>
      </template>
    </div>

    <p v-if="d.alternativa && !compacto && pendente" class="text-xs text-texto-fraco" data-alternativa>
      <span class="font-semibold">Outra opção que o Toqqi pesou:</span> {{ d.alternativa }}
    </p>

    <template v-if="pendente">
      <p class="text-sm text-texto"><span class="font-semibold">Ao aceitar:</span> {{ aoAceitar(d) }}</p>
      <div class="flex flex-wrap items-center gap-2 pt-1">
        <template v-if="d.pode_aceitar">
          <Botao :carregando="aceitando" data-aceitar @click="aceitar">Aceitar</Botao>
          <Botao variante="secundario" :desabilitado="aceitando" data-ajustar @click="ajustarAberto = true">Ajustar</Botao>
          <Botao variante="fantasma" :desabilitado="aceitando" data-recusar @click="recusarAberto = true">Recusar</Botao>
        </template>
        <p v-else class="text-sm text-texto-fraco">Só quem aceita as decisões do Toqqi pode decidir esta.</p>
        <span class="ml-auto text-xs text-texto-fraco" data-prazo>Vale até {{ quando(d.expira_em) }}</span>
      </div>
    </template>

    <template v-else>
      <p class="flex items-start gap-1.5 text-sm" :class="d.situacao === 'falhou' ? 'text-erro' : 'text-texto-suave'" data-situacao-texto>
        <CircleAlert v-if="d.situacao === 'falhou'" class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        {{ situacaoTexto(d) }}
      </p>
      <p
        v-if="resultado"
        class="text-sm font-semibold"
        :class="recuperada(d) ? 'text-sucesso' : 'text-texto-suave'"
        data-resultado
      >
        {{ resultado }}
      </p>
      <div v-if="d.link_whatsapp || d.acao_id" class="flex flex-wrap gap-2">
        <Botao v-if="d.link_whatsapp" :href="d.link_whatsapp" tamanho="sm" data-abrir-whatsapp>
          <MessageCircle class="size-4" aria-hidden="true" /> Abrir no WhatsApp
        </Botao>
        <BotaoCopiar v-if="d.link_whatsapp && d.texto" :texto="d.texto" rotulo="Copiar mensagem" tamanho="sm" />
        <Botao v-if="d.acao_id" variante="fantasma" tamanho="sm" :para="`/planos-de-acao/${d.acao_id}`">
          Ver o plano de ação <ArrowRight class="size-3.5" aria-hidden="true" />
        </Botao>
      </div>
    </template>

    <ModalAjustar v-if="d.pode_aceitar" v-model:aberto="ajustarAberto" :decisao="d" @aceita="aoAjustar" />
    <ModalRecusar v-if="d.pode_aceitar" v-model:aberto="recusarAberto" :decisao="d" @recusada="aoRecusar" />
  </article>
</template>
