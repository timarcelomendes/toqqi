<script setup lang="ts">
// 0037: aceitar pelo e-mail, sem entrar. O link de cada decisão do e-mail "Para você decidir" abre esta página: ela
// mostra a decisão (o porquê e a mensagem inteira) e só aceita no botão (abrir o link não aceita nada). Ajustar e
// recusar ficam na tela de decisões, com login. O visual é o de Hoje (docs/cara-a-cara.md): a carinha, a mensagem, um toque.
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { decisoesApi, mensagemDoErro, type DecisaoPeloLink } from '@/api'
import { moedaInteira } from '@/utils/formatos'
import Cara from '@/modulos/cara/Cara.vue'
import Esperando from '@/modulos/cara/Esperando.vue'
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
/** "Com o seu toque, a mensagem fica pronta…" */
const depois = computed(() => (d.value ? aoAceitar(d.value).replace(/^(A|O|E) /, (m) => m.toLowerCase()) : ''))
const humor = computed(() => (erro.value || erroAceite.value || d.value?.situacao === 'falhou' ? -0.65 : acabouDeAceitar.value ? 1 : 0.4))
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
  <div class="c text-center" data-decidir>
    <Esperando v-if="carregando" />

    <template v-else-if="erro || !d">
      <Cara class="mx-auto" :humor="humor" :lado="104" laranja />
      <h1 class="c-t1 mt-6">Link sem validade</h1>
      <p class="c-fala" data-erro-link>{{ erro ?? 'Este link não vale mais.' }}</p>
      <p class="mt-7"><RouterLink to="/decisoes" class="c-botao">Entrar no Toqqi</RouterLink></p>
    </template>

    <template v-else>
      <Cara class="mx-auto" :humor="humor" :lado="104" laranja />
      <p class="mt-6 text-[var(--sombra)]">{{ dados!.usuario ? `${dados!.usuario}, o` : 'O' }} Toqqi decidiu na {{ dados!.conta }}:</p>
      <h1 class="c-t1 titulo mt-1" data-titulo>{{ d.titulo }}</h1>
      <p v-if="d.valor_em_jogo" class="mt-2 font-semibold">{{ moedaInteira(d.valor_em_jogo) }}/mês em jogo</p>
      <p class="c-leg !text-base" data-porque>{{ d.porque }}</p>

      <div v-if="d.texto" class="balao">
        <p class="sr-only">{{ rotuloTexto }}</p>
        <p v-if="d.assunto && d.canal === 'email'" class="mb-1.5 font-bold"><span class="sr-only">Assunto:</span> {{ d.assunto }}</p>
        <p class="whitespace-pre-line" data-texto>{{ d.texto }}</p>
      </div>

      <template v-if="pendente">
        <p class="mt-4 text-balance text-[var(--sombra)]">Com o seu toque, {{ depois }}</p>
        <p v-if="erroAceite" class="mt-3 font-bold text-erro" role="alert">{{ erroAceite }}</p>
        <template v-if="d.pode_aceitar">
          <p class="mt-6"><button type="button" class="c-botao" :disabled="aceitando" :aria-busy="aceitando || undefined" data-aceitar @click="aceitar">{{ aceitando ? 'Dando o toque' : 'Dar um toque' }}</button></p>
          <p class="c-leg !mt-5">
            Quer mudar a mensagem ou recusar? <a :href="abrirNoToqqi" class="c-liga">Abrir no Toqqi</a>
          </p>
        </template>
        <p v-else class="c-leg !mt-5">Seu perfil não pode aceitar esta decisão.</p>
        <p class="c-leg">Vale até {{ quando(d.expira_em) }}</p>
      </template>

      <template v-else>
        <p class="c-fala font-bold" :class="{ 'text-erro': d.situacao === 'falhou' }" role="status" data-situacao-texto>
          {{ acabouDeAceitar ? textoAceito : situacaoTexto(d) }}
        </p>
        <p v-if="d.link_whatsapp" class="mt-7"><a :href="d.link_whatsapp" target="_blank" rel="noopener noreferrer" class="c-botao" data-abrir-whatsapp>Abrir no WhatsApp</a></p>
        <p class="mt-5"><RouterLink :to="abrirNoToqqi" class="c-liga">Ver no Toqqi</RouterLink></p>
      </template>
    </template>
  </div>
</template>

<style scoped>
.titulo { font-size: 27px; line-height: 34px; }
.balao { margin-top: 24px; padding: 18px 24px; border-radius: 28px 28px 8px; background: var(--rosa); text-align: left; overflow-wrap: anywhere; }
</style>
