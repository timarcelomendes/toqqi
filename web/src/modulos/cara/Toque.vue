<script setup lang="ts">
// O toque: a mensagem que vai (dá para escrever nela), a frase com quem, quando e por onde (cada palavra se troca ali) e o
// botão. O que a tela mostra é o que sai. Serve à fila de hoje e ao toque por conta própria, na tela do cliente.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useId, watch } from 'vue'
import { mensagemDoErro, type AceitarDecisao, type CanalDecisao, type Decisao, type MotivoRecusa, type QuandoDecisao, type ToquePronto } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { corpoDoAceite, opcoesQuando, textoPronto, trocarNome } from '@/modulos/decisoes/foco'
import { MAX_TEXTO, primeiroNome, validarAjuste } from '@/modulos/decisoes/logica'
import { CANAL, contatoDe, MOTIVOS, paraLigar, type QuemFala } from './frases'
import Palavra from './Palavra.vue'
import { usarCelular } from './usarCelular'
import type { Pessoa } from './usarDia'

const props = defineProps<{
  toque: Decisao | ToquePronto
  /** Os toques prontos do mesmo cliente, um por contato (só no toque por conta própria). */
  outros?: ToquePronto[]
  equipe: Pessoa[]
  batendo: boolean
  /** Veio depois de outro toque dado pelo teclado: o foco continua no botão. */
  focar?: boolean
  darToque: (corpo: AceitarDecisao, quem: QuemFala, botao: DOMRect) => Promise<unknown>
  recusarToque?: (motivo: MotivoRecusa) => Promise<unknown>
}>()
const emit = defineEmits<{ adiar: []; contato: [id: number] }>()
const sessao = useSessaoStore()
const celular = usarCelular()
const id = useId()
const d = computed(() => props.toque)
const botao = ref<HTMLButtonElement | null>(null)

// ---- as escolhas da frase ----
const EU_MESMO = 0
const quem = ref<number>(EU_MESMO)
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
const souEu = (nome: string) => nome === sessao.usuario?.nome
/** O primeiro nome; o nome inteiro quando duas pessoas têm o mesmo primeiro nome. */
const nomes = computed(() => {
  const curtos = pessoas.value.map((p) => primeiroNome(p.nome))
  return pessoas.value.map((p, i) => ({ valor: p.id, rotulo: curtos.filter((c) => c === curtos[i]).length > 1 ? p.nome : curtos[i]! }))
})
/** Começo da frase: "Carla manda…"; quem está usando é "Você". */
const opcoesQuem = computed(() => {
  const lista = nomes.value.map((o, i) => (souEu(pessoas.value[i]!.nome) ? { ...o, rotulo: 'Você' } : o))
  return d.value.responsavel || lista.some((o) => o.rotulo === 'Você') ? lista : [{ valor: EU_MESMO, rotulo: 'Você' }, ...lista]
})
const quemFala = computed<QuemFala>(() => ({
  nome: pessoa.value ? primeiroNome(pessoa.value.nome) : '',
  // sem e-mail ninguém avisa a pessoa: a conversa abre aqui
  eu: !pessoa.value || !pessoa.value.avisado || souEu(pessoa.value.nome),
}))
const semAviso = computed(() => canal.value !== 'email' && !!pessoa.value && !pessoa.value.avisado && !souEu(pessoa.value.nome))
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
    const eu = d.value.responsavel ? undefined : pessoas.value.find((p) => souEu(p.nome))
    quem.value = d.value.responsavel?.id ?? eu?.id ?? EU_MESMO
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
  el.style.height = `${Math.min(el.scrollHeight, 340)}px`
}
watch([texto, canal], ajustar, { flush: 'post' })
onMounted(() => {
  ajustar()
  void document.fonts?.ready.then(ajustar)
  window.addEventListener('resize', ajustar)
  if (props.focar) botao.value?.focus({ preventScroll: true })
})
onBeforeUnmount(() => window.removeEventListener('resize', ajustar))

/** Quem fala é quem dá o toque: a conversa abre no próprio clique (depois, o navegador não deixaria); no celular, a ligação. */
const conversa = computed(() => {
  if (quando.value !== 'agora' || !quemFala.value.eu) return null
  if (canal.value === 'whatsapp') return d.value.celular ? `https://wa.me/${d.value.celular}?text=${encodeURIComponent(texto.value.trim())}` : null
  return canal.value === 'ligacao' && celular.value && d.value.contato?.telefone ? paraLigar(d.value.contato.telefone) : null
})

async function dar() {
  if (travado.value) return
  erro.value = validarAjuste(canal.value, texto.value).texto ?? null
  if (erro.value) return caixa.value?.focus()
  if (conversa.value) window.open(conversa.value, conversa.value.startsWith('tel:') ? '_self' : '_blank', 'noopener')
  const corpo = corpoDoAceite(comoDecisao.value, { responsavelId: quem.value || null, quando: quando.value, canal: canal.value, texto: texto.value, assunto: assunto.value })
  try {
    await props.darToque(corpo, quemFala.value, botao.value!.getBoundingClientRect())
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}

// ---- não precisa: por quê ----
const motivos = ref<HTMLElement | null>(null)
async function perguntar(v: boolean) {
  perguntando.value = v
  await nextTick()
  if (v) motivos.value?.querySelector('button')?.focus({ preventScroll: true })
  else ajustar()
}
async function recusar(motivo: MotivoRecusa) {
  try {
    await props.recusarToque?.(motivo)
  } catch (e) {
    erro.value = mensagemDoErro(e)
    void perguntar(false)
  }
}
</script>

<template>
  <!-- sem um elemento em volta: no celular, os botões ficam à vista enquanto a cena toda rola -->
  <div class="balao" :class="{ apagado: batendo }">
    <label v-if="canal === 'email'" class="assunto">
      <span class="sr-only">Assunto do e-mail</span>
      <input v-model="assunto" type="text" maxlength="150" placeholder="Assunto" :disabled="travado" data-assunto />
    </label>
    <textarea
      ref="caixa"
      v-model="texto"
      rows="2"
      :maxlength="MAX_TEXTO"
      :disabled="travado"
      :aria-label="canal === 'ligacao' ? 'O roteiro da ligação' : 'A mensagem que vai'"
      :aria-invalid="erro ? 'true' : undefined"
      :aria-describedby="erro ? `${id}-erro` : undefined"
      data-mensagem
    />
  </div>
  <p v-if="erro" :id="`${id}-erro`" role="alert" class="mt-3 font-bold text-erro">{{ erro }}</p>

  <template v-if="!perguntando">
    <p class="combina" data-frase>
      <template v-if="canal === 'email'">Eu mando <Palavra v-model="quando" rotulo="Quando" :opcoes="opcoesQuando()" :desabilitado="travado" /><template v-if="contatos.length > 1">{{ ' para ' }}<Palavra v-model="contato" rotulo="Com quem falar" :opcoes="contatos" :desabilitado="travado" /></template>, por
        <Palavra v-model="canal" rotulo="Por onde falar" :opcoes="canais" :desabilitado="travado" /><template v-if="pessoa">, em nome de <span class="whitespace-nowrap"><Palavra v-model="quem" rotulo="Em nome de quem" :opcoes="nomes" :desabilitado="travado" />.</span></template><template v-else>.</template></template>
      <template v-else><Palavra v-model="quem" rotulo="Quem fala com o cliente" :opcoes="opcoesQuem" :desabilitado="travado" />
        {{ canal === 'ligacao' ? 'fala' : 'manda' }} <Palavra v-model="quando" rotulo="Quando" :opcoes="opcoesQuando()" :desabilitado="travado" /><template v-if="contatos.length > 1">{{ canal === 'ligacao' ? ' com ' : ' para ' }}<Palavra v-model="contato" rotulo="Com quem falar" :opcoes="contatos" :desabilitado="travado" /></template>,
        {{ canal === 'whatsapp' ? 'pelo' : 'por' }} <span class="whitespace-nowrap"><Palavra v-model="canal" rotulo="Por onde falar" :opcoes="canais" :desabilitado="travado" />.</span></template>
    </p>
    <p v-if="!d.pode_aceitar" class="c-leg" data-nota>Só quem dá os toques pode dar este.</p>
    <p v-else-if="'recente' in d && d.recente" class="c-leg" data-nota>{{ contatoDe(d) }} recebeu uma mensagem há pouco. Agora, só por telefone.</p>
    <p v-else-if="semAviso" class="c-leg" data-nota>{{ quemFala.nome }} não tem e-mail no cadastro, então {{ canal === 'whatsapp' ? 'a conversa abre aqui' : 'o número aparece aqui' }}.</p>
    <p v-else-if="d.escrevendo" class="c-leg" data-nota>Estou escrevendo uma mensagem sob medida. Até lá, vale esta.</p>
    <div v-if="d.pode_aceitar" class="acoes">
      <button type="button" class="calmo text-right" :disabled="batendo" data-adiar @click="emit('adiar')">Agora não</button>
      <button ref="botao" type="button" class="c-botao" :aria-disabled="batendo ? 'true' : undefined" data-dar-toque @click="dar">{{ batendo ? 'Toque dado' : 'Dar um toque' }}</button>
      <button v-if="recusarToque" type="button" class="calmo text-left" :disabled="batendo" data-nao-precisa @click="perguntar(true)">Não precisa</button>
    </div>
  </template>
  <div v-else ref="motivos" class="porques" role="group" aria-label="Por que não precisa?" data-motivos @keydown.esc="perguntar(false)">
    <p>Por que não precisa?</p>
    <button v-for="m in MOTIVOS" :key="m.valor" type="button" :data-motivo="m.valor" @click="recusar(m.valor)">{{ m.rotulo }}</button>
    <button type="button" class="volta" @click="perguntar(false)">Voltar</button>
  </div>
</template>

<style scoped>
.balao { margin-top: clamp(16px, 2.6vh, 28px); padding: 18px 24px; border-radius: 28px 28px 8px; background: var(--rosa); text-align: left; transition: opacity 0.3s; }
.balao:focus-within { box-shadow: 0 0 0 2.5px var(--coral); }
.balao textarea { display: block; width: 100%; padding: 0; border: 0; background: none; color: inherit; font: inherit; line-height: 25px; resize: none; overflow: auto; outline: none !important; }
.balao textarea:disabled, .assunto input:disabled { opacity: 1; -webkit-text-fill-color: currentcolor; }
.assunto { display: block; margin-bottom: 6px; }
.assunto input { width: 100%; border: 0; background: none; font: inherit; font-weight: 700; outline: none !important; }
.combina { margin-top: 12px; color: var(--sombra); text-wrap: balance; }
/* com mensagem comprida, o botão continua à vista enquanto a cena rola */
.acoes { position: sticky; bottom: 0; z-index: 5; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 26px; margin-top: calc(clamp(14px, 2.4vh, 26px) - 12px); padding: 12px 0; background: var(--fundo); }
.calmo { min-height: 44px; font-weight: 600; color: var(--sombra); transition: color 0.2s; }
.calmo:hover { color: var(--tinta); }
.porques { display: flex; flex-wrap: wrap; justify-content: center; gap: 10px; margin-top: 12px; }
.porques p { width: 100%; margin-bottom: 8px; color: var(--sombra); }
.porques button { min-height: 44px; padding: 0 18px; border-radius: 999px; background: var(--nevoa); font-weight: 600; }
.porques .volta { background: none; color: var(--sombra); }
@media (max-width: 719.98px) {
  .balao { margin-top: 18px; padding: 16px 20px; }
  .acoes, .porques { position: sticky; bottom: calc(var(--abas) - 1px); z-index: 5; gap: 10px; margin-top: 8px; padding: 10px 0 8px; background: var(--fundo); font-size: 14.5px; white-space: nowrap; }
  .acoes .c-botao { height: 56px; padding: 0 15px; font-size: 18.7px; }
}
@media (max-width: 719.98px) and (max-height: 760px) {
  .balao { margin-top: 12px; padding: 14px 18px; }
  .combina { margin-top: 10px; }
}
</style>
