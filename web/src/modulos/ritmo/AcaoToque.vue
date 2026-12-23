<script setup lang="ts">
// O toque da vez: o botão laranja em cima da costura (é a próxima bolinha da linha), a frase com quem, quando e por onde, e a
// mensagem que vai, tudo trocável ali. O que a tela mostra é o que sai. Serve à fila, ao toque por conta própria e aos dois
// tamanhos de tela (`celular`).
import { computed, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { mensagemDoErro, type AceitarDecisao, type CanalDecisao, type Decisao, type MotivoRecusa, type QuandoDecisao, type ToquePronto } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { corpoDoAceite, opcoesQuando, textoPronto, trocarNome } from '@/modulos/decisoes/foco'
import { MAX_TEXTO, primeiroNome, validarAjuste } from '@/modulos/decisoes/logica'
import { CANAL, contatoDe, MOTIVOS, oQueAcontece, paraLigar, type QuemFala } from './frases'
import Palavra from './Palavra.vue'
import { usarAltura } from './usarTela'
import type { Pessoa } from './usarRitmo'

const props = defineProps<{
  toque: Decisao | ToquePronto
  /** Os toques prontos do mesmo cliente, um por contato (só no toque por conta própria). */
  outros?: ToquePronto[]
  equipe: Pessoa[]
  batendo: boolean
  celular?: boolean
  /** No celular, dentro de uma página que rola (a linha do cliente), e não preso à costura. */
  noFluxo?: boolean
  /** Na linha do cliente, "Agora não" é só sair dela. */
  semAdiar?: boolean
  /** Entra depois que as outras linhas saíram. */
  espera?: boolean
  /** Veio depois de outro toque dado pelo teclado: o foco continua no botão. */
  focar?: boolean
  darToque: (corpo: AceitarDecisao, quem: QuemFala) => Promise<unknown>
  recusarToque?: (motivo: MotivoRecusa) => Promise<unknown>
}>()
const emit = defineEmits<{ adiar: []; contato: [id: number]; altura: [px: number] }>()
const sessao = useSessaoStore()
const id = useId()
const d = computed(() => props.toque)
const botao = ref<HTMLButtonElement | null>(null)
const { altura, medir } = usarAltura()
watch(altura, (px) => emit('altura', px))

// ---- as escolhas da frase ----
const VOCE = 0
const quem = ref<number>(VOCE)
const quando = ref<QuandoDecisao>('agora')
const canal = ref<CanalDecisao>('whatsapp')
const texto = ref('')
const assunto = ref('')
const erro = ref<string | null>(null)
const perguntando = ref(false)

const pessoas = computed(() => {
  const r = d.value.responsavel
  const lista = props.equipe.map((p) => ({ ...p, avisado: p.tem_email || (p.id === r?.id && r.tem_teams) }))
  if (r && !lista.some((p) => p.id === r.id)) lista.unshift({ id: r.id, nome: r.nome, tem_email: r.tem_email, avisado: r.tem_email || r.tem_teams })
  return lista
})
const pessoa = computed(() => pessoas.value.find((p) => p.id === quem.value) ?? null)
/** O primeiro nome; o nome inteiro quando duas pessoas têm o mesmo primeiro nome. */
const opcoesQuem = computed(() => {
  const curtos = pessoas.value.map((p) => primeiroNome(p.nome))
  const lista = pessoas.value.map((p, i) => ({ valor: p.id, rotulo: curtos.filter((c) => c === curtos[i]).length > 1 ? p.nome : curtos[i]! }))
  return d.value.responsavel ? lista : [{ valor: VOCE, rotulo: 'Você' }, ...lista]
})
const quemFala = computed<QuemFala>(() => ({
  nome: pessoa.value ? primeiroNome(pessoa.value.nome) : '',
  // sem e-mail ninguém avisa a pessoa: a conversa abre aqui
  eu: !pessoa.value || !pessoa.value.avisado || pessoa.value.nome === sessao.usuario?.nome,
}))
const canais = computed(() => (d.value.canais.length ? d.value.canais : [{ valor: d.value.canal }]).map((c) => ({ valor: c.valor, rotulo: CANAL[c.valor] })))
const contatos = computed(() => (props.outros ?? []).flatMap((t) => (t.contato ? [{ valor: t.contato.id, rotulo: primeiroNome(t.contato.nome) }] : [])))
const contato = computed({ get: () => d.value.contato?.id ?? 0, set: (v: number) => emit('contato', v) })
const travado = computed(() => props.batendo || !d.value.pode_aceitar)
/** As ferramentas de texto já feitas pedem uma decisão; o toque pronto é uma, sem número. */
const comoDecisao = computed(() => d.value as Decisao)

function escrever() {
  texto.value = trocarNome(textoPronto(comoDecisao.value, canal.value), d.value.responsavel?.nome, pessoa.value?.nome)
  assunto.value = (canal.value === d.value.canal ? d.value.assunto : null) ?? d.value.mensagens?.[canal.value]?.assunto ?? ''
  erro.value = null
}
// uma fonte por item: reler a fila troca o objeto, e isso não pode apagar o que a pessoa escreveu
watch(
  [() => d.value.id, () => d.value.contato?.id],
  () => {
    quem.value = d.value.responsavel?.id ?? VOCE
    quando.value = 'agora'
    canal.value = d.value.canal
    perguntando.value = false
    escrever()
  },
  { immediate: true },
)
// a mensagem sob medida ficou pronta: troca, se a pessoa ainda não mexeu
watch(
  () => d.value.texto,
  (_, antes) => {
    if (texto.value === antes) escrever()
  },
)
watch(canal, escrever)
watch(quem, (novo, antigo) => {
  const nome = (i: number) => pessoas.value.find((p) => p.id === i)?.nome
  texto.value = trocarNome(texto.value, nome(antigo), nome(novo))
})

// ---- a mensagem cresce com o texto, até caber na tela ----
const caixa = ref<HTMLTextAreaElement | null>(null)
function ajustar() {
  const el = caixa.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.max(props.celular ? 66 : 46, Math.min(el.scrollHeight, 340))}px`
}
watch(texto, ajustar, { flush: 'post' })
onMounted(() => {
  ajustar()
  void document.fonts?.ready.then(ajustar)
  window.addEventListener('resize', ajustar)
  if (props.focar) botao.value?.focus({ preventScroll: true })
})
onBeforeUnmount(() => window.removeEventListener('resize', ajustar))

/** Quem fala é quem dá o toque: a conversa abre no próprio toque (depois, o navegador não deixaria); no celular, a ligação. */
const conversa = computed(() => {
  if (quando.value !== 'agora' || !quemFala.value.eu) return null
  if (canal.value === 'whatsapp') return d.value.celular ? `https://wa.me/${d.value.celular}?text=${encodeURIComponent(texto.value.trim())}` : null
  return canal.value === 'ligacao' && props.celular && d.value.contato?.telefone ? paraLigar(d.value.contato.telefone) : null
})

async function dar() {
  if (travado.value) return
  erro.value = validarAjuste(canal.value, texto.value).texto ?? null
  if (erro.value) return caixa.value?.focus()
  if (conversa.value) window.open(conversa.value, conversa.value.startsWith('tel:') ? '_self' : '_blank', 'noopener')
  const corpo = corpoDoAceite(comoDecisao.value, { responsavelId: quem.value || null, quando: quando.value, canal: canal.value, texto: texto.value, assunto: assunto.value })
  try {
    await props.darToque(corpo, quemFala.value)
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}
async function recusar(motivo: MotivoRecusa) {
  try {
    await props.recusarToque?.(motivo)
  } catch (e) {
    erro.value = mensagemDoErro(e)
    perguntando.value = false
  }
}
</script>

<template>
  <div data-toque>
    <!-- a onda do toque -->
    <div v-if="batendo" aria-hidden="true">
      <i v-for="n in 2" :key="n" class="onda absolute box-border rounded-full border-[5px] border-[var(--coral)]" :class="celular ? 'bola-celular' : 'bola'" :style="n === 2 ? 'animation-delay: .18s' : ''" />
    </div>
    <button
      v-if="d.pode_aceitar"
      ref="botao"
      type="button"
      class="absolute z-[3] flex items-center justify-center whitespace-pre-line rounded-full bg-[var(--coral)] !text-center font-bold tracking-[-0.02em] text-[var(--tinta)] transition-transform duration-200 enabled:hover:scale-105 enabled:active:scale-95"
      :class="celular ? 'bola-celular text-[19px] leading-[22px]' : 'bola text-xl leading-[23px]'"
      :aria-disabled="batendo ? 'true' : undefined"
      :aria-describedby="`${id}-o-que`"
      data-dar-toque
      @click="dar"
    >{{ batendo ? 'Toque\ndado' : 'Dar\no toque' }}</button>

    <div :ref="medir" class="chega" :class="[!celular ? 'texto' : noFluxo ? 'px-6 pt-6' : 'texto-celular', batendo ? 'pointer-events-none' : '']" :style="espera ? 'animation-delay: .28s' : ''">
      <template v-if="!perguntando">
        <p class="text-pretty tracking-[-0.02em]" :class="celular ? 'pr-[104px] text-[22px] leading-[31px]' : 'text-[27px] leading-[1.4]'" data-frase>
          <Palavra v-model="quem" rotulo="Quem fala com o cliente" :opcoes="opcoesQuem" :desabilitado="!d.pode_aceitar" /> dá um toque em
          <Palavra v-if="contatos.length > 1" v-model="contato" rotulo="Com quem falar" :opcoes="contatos" :desabilitado="!d.pode_aceitar" /><template v-else>{{ contatoDe(d) }}</template>{{ ' ' }}<span class="whitespace-nowrap"><Palavra v-model="quando" rotulo="Quando" :opcoes="opcoesQuando()" :desabilitado="!d.pode_aceitar" />,</span> por
          <span class="whitespace-nowrap"><Palavra v-model="canal" rotulo="Por onde falar" :opcoes="canais" :desabilitado="!d.pode_aceitar" />.</span>
        </p>
        <label v-if="canal === 'email'" class="mt-2.5 flex items-baseline gap-2 text-[15px] text-[var(--sombra)]">
          Assunto
          <input v-model="assunto" type="text" maxlength="150" class="min-w-0 flex-1 bg-transparent font-bold text-[var(--tinta)]" :disabled="travado" data-assunto />
        </label>
        <label class="mt-2.5 block">
          <span class="sr-only">{{ canal === 'ligacao' ? 'O roteiro da ligação' : 'A mensagem que vai' }}</span>
          <textarea
            ref="caixa"
            v-model="texto"
            :maxlength="MAX_TEXTO"
            :disabled="travado"
            :aria-invalid="erro ? 'true' : undefined"
            :aria-describedby="erro ? `${id}-erro` : undefined"
            class="block w-full resize-none bg-transparent text-[15px] leading-[23px] text-[var(--sombra)] focus:text-[var(--tinta)] disabled:opacity-100"
            data-mensagem
          />
        </label>
        <p v-if="erro" :id="`${id}-erro`" role="alert" class="mt-2 text-[15px] font-bold text-erro">{{ erro }}</p>
        <p :id="`${id}-o-que`" class="mt-1.5 text-sm leading-5 text-[var(--sombra)]" data-o-que-acontece>
          <template v-if="!d.pode_aceitar">Só quem dá os toques pode dar este.</template>
          <template v-else-if="'recente' in d && d.recente">{{ contatoDe(d) }} recebeu uma mensagem há pouco: agora, só por telefone.</template>
          <template v-else>{{ oQueAcontece(d, canal, quemFala) }}<template v-if="d.escrevendo"> Estou escrevendo uma mensagem sob medida; até lá, vale esta.</template></template>
        </p>
        <p v-if="d.pode_aceitar && recusarToque" class="mt-1 flex gap-7 text-[15px] font-bold">
          <button v-if="!semAdiar" type="button" class="min-h-11" :disabled="batendo" data-adiar @click="emit('adiar')">Agora não</button>
          <button type="button" class="min-h-11" :disabled="batendo" data-nao-precisa @click="perguntando = true">Não precisa</button>
        </p>
      </template>
      <div v-else data-motivos @keydown.esc="perguntando = false">
        <p class="tracking-[-0.02em]" :class="celular ? 'pr-[104px] text-[22px] leading-[31px]' : 'text-[27px] leading-[1.4]'">Não precisa, porque…</p>
        <!-- no celular, por cima dos anéis das próximas compras, que ficam ao lado da frase -->
        <ul class="mt-3 grid grid-cols-2 gap-x-6 text-[17px] font-semibold" :class="celular ? 'relative bg-[var(--dia)]' : ''">
          <li v-for="m in MOTIVOS" :key="m.valor"><button type="button" class="palavra min-h-11 decoration-2" :data-motivo="m.valor" @click="recusar(m.valor)">{{ m.curto }}</button></li>
        </ul>
        <button type="button" class="mt-2 min-h-11 text-[15px] font-bold" @click="perguntando = false">Voltar</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.bola { left: calc(var(--s) - 60px); top: var(--bola-topo); width: 120px; height: 120px; }
.texto { position: absolute; z-index: 2; left: calc(var(--s) + 36px); right: 48px; top: var(--texto-topo); max-width: 580px; }
.bola-celular { right: 18px; top: calc(var(--s) - 56px); width: 112px; height: 112px; }
.texto-celular { position: absolute; left: 24px; right: 24px; top: calc(var(--s) + 24px); }
</style>
