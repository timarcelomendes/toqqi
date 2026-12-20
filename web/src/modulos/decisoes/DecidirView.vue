<script setup lang="ts">
// 0037: aceitar pelo e-mail, sem entrar. O link de cada decisão do e-mail "Para você decidir" abre esta página: ela
// mostra a decisão (o porquê e a mensagem inteira) e só aceita no botão (abrir o link não aceita nada). Ajustar e
// recusar ficam na tela de decisões, com login.
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { CircleAlert, CircleCheck, Mail, MessageCircle, Phone } from 'lucide-vue-next'
import { decisoesApi, mensagemDoErro, type DecisaoPeloLink } from '@/api'
import { formatarMoeda } from '@/utils/formatos'
import Botao from '@/components/ui/Botao.vue'
import Carregando from '@/components/ui/Carregando.vue'
import { aoAceitar, primeiroNome, quando, situacaoTexto } from './logica'

const rota = useRoute()
const token = computed(() => String(rota.params.token ?? ''))
const dados = ref<DecisaoPeloLink | null>(null)
const carregando = ref(true)
const aceitando = ref(false)
const erro = ref<string | null>(null)
const erroAceite = ref<string | null>(null)
const acabouDeAceitar = ref(false)

const d = computed(() => dados.value?.decisao ?? null)
const pendente = computed(() => d.value?.situacao === 'pendente')
const icone = computed(() => (d.value ? { whatsapp: MessageCircle, email: Mail, ligacao: Phone }[d.value.canal] : Mail))
const rotuloTexto = computed(() =>
  d.value ? { whatsapp: 'Mensagem no WhatsApp', email: 'E-mail ao cliente', ligacao: 'Roteiro da ligação' }[d.value.canal] : '',
)
/** Logo depois do aceite: o que aconteceu, numa frase (sem repetir quem aceitou). */
const textoAceito = computed(() => {
  const x = d.value
  if (!x || x.situacao === 'falhou') return x ? situacaoTexto(x) : ''
  if (x.situacao === 'aceita') {
    return x.executar_em ? `Pronto. O e-mail sai ${quando(x.executar_em)}, quando abre o horário de envios.` : 'Pronto. O e-mail está saindo.'
  }
  const resp = x.responsavel
  const avisado = !!resp && (resp.tem_email || resp.tem_teams)
  if (x.canal === 'email') return 'Pronto. O e-mail saiu.'
  if (x.canal === 'whatsapp') {
    return avisado ? `Pronto. ${primeiroNome(resp!.nome)} recebeu a mensagem pronta para mandar do WhatsApp.` : 'Pronto. Abra o WhatsApp para mandar a mensagem.'
  }
  return avisado ? `Pronto. ${primeiroNome(resp!.nome)} recebeu o roteiro e o telefone para ligar.` : 'Pronto. O roteiro está no Toqqi.'
})
const abrirNoToqqi = computed(() => (d.value ? `/decisoes?abrir=${d.value.id}` : '/decisoes'))

onMounted(async () => {
  try {
    dados.value = await decisoesApi.abrirLink(token.value)
  } catch (e) {
    erro.value = mensagemDoErro(e)
  } finally {
    carregando.value = false
  }
})

async function aceitar() {
  if (aceitando.value) return
  aceitando.value = true
  erroAceite.value = null
  try {
    dados.value = await decisoesApi.aceitarLink(token.value)
    acabouDeAceitar.value = true
  } catch (e) {
    erroAceite.value = mensagemDoErro(e)
  } finally {
    aceitando.value = false
  }
}
</script>

<template>
  <div class="flex flex-col gap-4" data-decidir>
    <Carregando v-if="carregando" rotulo="Abrindo a decisão" />

    <template v-else-if="erro || !d">
      <h1 class="text-xl font-bold text-texto">Link sem validade</h1>
      <p class="text-sm text-texto-suave" data-erro-link>{{ erro ?? 'Este link não vale mais.' }}</p>
      <Botao para="/decisoes" class="self-start">Entrar no Toqqi</Botao>
    </template>

    <template v-else>
      <div>
        <p class="text-sm text-texto-suave">{{ dados!.usuario ? `${dados!.usuario}, o` : 'O' }} Toqqi decidiu na {{ dados!.conta }}:</p>
        <h1 class="mt-1 text-xl font-bold leading-snug text-texto" data-titulo>{{ d.titulo }}</h1>
        <p v-if="d.valor_em_jogo" class="mt-1 text-sm text-texto-suave">
          <span class="font-semibold tabular-nums text-texto">{{ formatarMoeda(d.valor_em_jogo) }}</span>/mês em jogo
        </p>
      </div>

      <div>
        <p class="text-xs font-semibold text-texto-fraco">Por quê</p>
        <p class="mt-0.5 text-sm text-texto-suave">{{ d.porque }}</p>
      </div>

      <div v-if="d.texto" class="rounded-xl bg-superficie-2 px-3.5 py-3">
        <p class="flex items-center gap-1.5 text-xs font-semibold text-texto-fraco">
          <component :is="icone" class="size-3.5" aria-hidden="true" /> {{ rotuloTexto }}
        </p>
        <p v-if="d.assunto && d.canal === 'email'" class="mt-2 text-sm text-texto"><span class="text-texto-fraco">Assunto:</span> {{ d.assunto }}</p>
        <p class="mt-2 whitespace-pre-line text-sm text-texto" data-texto>{{ d.texto }}</p>
      </div>

      <template v-if="pendente">
        <p class="text-sm text-texto"><span class="font-semibold">Ao aceitar:</span> {{ aoAceitar(d) }}</p>
        <p v-if="erroAceite" class="flex items-start gap-1.5 text-sm text-erro" role="alert">
          <CircleAlert class="mt-0.5 size-4 shrink-0" aria-hidden="true" /> {{ erroAceite }}
        </p>
        <template v-if="d.pode_aceitar">
          <Botao :carregando="aceitando" class="w-full" data-aceitar @click="aceitar">Aceitar e seguir</Botao>
          <p class="text-center text-sm text-texto-suave">
            Quer mudar a mensagem ou recusar?
            <a :href="abrirNoToqqi" class="font-semibold text-marca-texto hover:underline">Abrir no Toqqi</a>
          </p>
        </template>
        <p v-else class="text-sm text-texto-fraco">Seu perfil não pode aceitar esta decisão.</p>
        <p class="text-center text-xs text-texto-fraco">Vale até {{ quando(d.expira_em) }}</p>
      </template>

      <template v-else>
        <p
          class="flex items-start gap-1.5 text-sm font-semibold"
          :class="d.situacao === 'falhou' ? 'text-erro' : acabouDeAceitar ? 'text-sucesso' : 'text-texto'"
          role="status"
          data-situacao-texto
        >
          <CircleAlert v-if="d.situacao === 'falhou'" class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <CircleCheck v-else-if="acabouDeAceitar" class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          {{ acabouDeAceitar ? textoAceito : situacaoTexto(d) }}
        </p>
        <div class="flex flex-wrap gap-2">
          <Botao v-if="d.link_whatsapp" :href="d.link_whatsapp" data-abrir-whatsapp>
            <MessageCircle class="size-4" aria-hidden="true" /> Abrir no WhatsApp
          </Botao>
          <Botao :para="abrirNoToqqi" variante="secundario">Ver no Toqqi</Botao>
        </div>
      </template>
    </template>
  </div>
</template>
