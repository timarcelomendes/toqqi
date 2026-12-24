<script setup lang="ts">
// Hoje, cara a cara (docs/cara-a-cara.md): um cliente por vez, com o motivo, a mensagem pronta e um botão. Embaixo, a turma
// toda. Quando acaba, "Tudo em dia".
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { mensagemDoErro, type AceitarDecisao, type Decisao, type MotivoRecusa } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import Esperando from './Esperando.vue'
import FalaCliente from './FalaCliente.vue'
import LinkAbrir from './LinkAbrir.vue'
import MaisDetalhes from './MaisDetalhes.vue'
import Roda from './Roda.vue'
import Toque from './Toque.vue'
import Turma from './Turma.vue'
import { cenaDoToque, dosOutros, maiuscula, nomeDe, plural, porExtenso, saudacao, type QuemFala } from './frases'
import { humorDaDecisao } from './humor'
import { aContar, avisos, oQueFalta } from './oQueFalta'
import { usarCaraNova } from './usarCaraNova'
import { usarDia } from './usarDia'

const sessao = useSessaoStore()
const router = useRouter()
const r = usarDia()
const { carteira, hoje, fila, faltam, vez, dia, adiados, equipe, pausado, chegou, pronto, erro, batendo, acabou, podeDesfazer } = r
/** De quanto em quanto tempo a tela aberta espia se alguém chamou pelo ímã. */
const ESPIA_MS = 30_000
let relogio: ReturnType<typeof setInterval> | undefined
const espiar = () => document.visibilityState === 'visible' && void r.espiar()
onMounted(() => {
  document.title = 'Hoje · Toqqi'
  void r.carregar()
  relogio = setInterval(espiar, ESPIA_MS)
  document.addEventListener('visibilitychange', espiar)
})
onBeforeUnmount(() => {
  clearInterval(relogio)
  document.removeEventListener('visibilitychange', espiar)
})

// ---- quem está em cena ----
const lugar = computed(() => dia.value.findIndex((x) => x.decisao.id === vez.value?.id))
const daVez = computed(() => dia.value[lugar.value] ?? null)
const cena = computed(() => (daVez.value ? cenaDoToque(daVez.value.decisao, daVez.value.cliente.por_mes, hoje.value) : null))
const roda = computed(() => dia.value.map((x) => ({ chave: x.decisao.id, nome: x.cliente.nome, humor: humorDaDecisao(x.decisao), dado: x.estado === 'dado', apagada: x.estado === 'depois' || x.estado === 'nao' })))
const abreCliente = computed(() => !!daVez.value && daVez.value.cliente.id > 0 && sessao.pode('contatos.ver'))
const verCliente = (id: number) => id > 0 && sessao.pode('contatos.ver') && void router.push(`/contatos/empresas/${id}`)
function escolher(i: number) {
  const x = dia.value[i]
  if (!x) return
  if (x.estado === 'espera' || x.estado === 'depois') r.abrir(x.decisao.id)
  else verCliente(x.cliente.id)
}

// ---- dar, deixar para depois, não precisa ----
const raiz = ref<HTMLElement | null>(null)
const vozEl = ref<HTMLElement | null>(null)
const carinhas = ref<InstanceType<typeof Roda> | null>(null)
const focar = ref(false)
/** Pelo teclado, o foco segue para o próximo toque ou, sem mais nenhum, para o que acabou de acontecer. */
async function seguir() {
  if (!focar.value) return
  await nextTick()
  if (!vez.value) vozEl.value?.focus({ preventScroll: true })
}
async function dar(corpo: AceitarDecisao, quem: QuemFala, botao: DOMRect) {
  if (!vez.value) return
  focar.value = !!raiz.value?.querySelector('[data-dar-toque]:focus-visible')
  carinhas.value?.tocar(botao)
  await r.dar(vez.value, corpo, quem)
  await seguir()
}
function adiar(d: Decisao) {
  focar.value = !!raiz.value?.querySelector('[data-adiar]:focus-visible')
  r.adiar(d)
  void seguir()
}
async function recusar(motivo: MotivoRecusa) {
  if (!vez.value) return
  focar.value = !!raiz.value?.querySelector('[data-motivo]:focus-visible')
  await r.recusar(vez.value, motivo)
  await seguir()
}
async function desfazer() {
  try {
    await r.desfazer()
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
    void r.carregar()
  }
}
// a cena começa do alto a cada cliente (no celular, a anterior pode ter deixado a página rolada)
watch(() => vez.value?.id, (novo, antes) => antes !== undefined && novo !== antes && window.scrollY > 40 && window.scrollTo({ top: 0, behavior: 'smooth' }))

// ---- o que o Toqqi diz ----
const { novidade, entendi } = usarCaraNova()
/** Alguém acabou de chamar, e não é o toque que está em cena. */
const chamou = computed(() => (chegou.value && !podeDesfazer.value && batendo.value === null ? chegou.value : null))
const voz = computed(() => {
  if (chamou.value) return `${nomeDe(chamou.value)} acabou de chamar.`
  if (acabou.value) return acabou.value.texto
  if (!pronto.value) return ''
  if (!vez.value) return dia.value.length || !decide.value ? '' : saudacao(sessao.usuario?.nome)
  const n = faltam.value
  const comecou = dia.value.length > fila.value.length
  return comecou ? `${plural(n, 'Falta', 'Faltam')} ${porExtenso(n)}.` : `${saudacao(sessao.usuario?.nome)} ${n === 1 ? 'É só um hoje.' : `São ${porExtenso(n)} hoje.`}`
})
const fim = computed(() => pronto.value && !vez.value)
/** Quem só acompanha: os toques são de outras pessoas. */
const decide = computed(() => sessao.pode('decisoes.aceitar'))
const falta = computed(() => (fim.value && !dia.value.length ? oQueFalta(carteira.value, pausado.value, sessao) : null))
/** A notícia que falta contar: no meio da tela quando o dia acabou, em voz baixa enquanto há toques. */
const contar = computed(() => (falta.value ? null : aContar(carteira.value)))
const notas = computed(() => (falta.value ? [] : [...(contar.value && !fim.value ? [contar.value] : []), ...avisos(carteira.value, sessao)]))

// ---- a turma ----
const naFila = computed(() => new Set(dia.value.map((x) => x.cliente.id)))
const turma = computed(() => (carteira.value?.clientes ?? []).filter((c) => fim.value || !naFila.value.has(c.id)))
const legendaDaTurma = computed(() => {
  const c = carteira.value
  if (!c?.total) return ''
  if (!fim.value) return dosOutros(c, naFila.value)
  return (!decide.value && dosOutros(c, new Set(), true)) || (c.total === 1 ? 'Seu cliente.' : `Seus ${c.total.toLocaleString('pt-BR')} clientes.`)
})
</script>

<template>
  <div ref="raiz" class="c" data-hoje :aria-busy="!pronto && !erro">
    <div class="c-coluna">
      <p v-if="novidade && !acabou" class="voz" data-cara-nova>
        Estou de cara nova. <RouterLink to="/ajuda/primeiros-passos#onde-fica-cada-coisa" class="c-liga" @click="entendi">O que mudou?</RouterLink><button type="button" class="c-liga ml-3" data-entendi @click="entendi">Entendi</button>
      </p>
      <p v-else ref="vozEl" class="voz" role="status" tabindex="-1" data-voz>
        {{ voz }}
        <button v-if="chamou && chamou.id !== vez?.id" type="button" class="c-liga" data-ver-quem-chamou @click="r.abrir(chamou.id)">Ver agora</button>
        <template v-else-if="acabou && !chamou">
          <LinkAbrir v-if="acabou.abrir" :abrir="acabou.abrir" />{{ ' ' }}
          <button v-if="podeDesfazer" type="button" class="c-liga" data-desfazer @click="desfazer">Desfazer</button>
        </template>
      </p>

      <Roda v-if="pronto" ref="carinhas" :itens="roda" :vez="lugar" :fim="fim" :batendo="batendo !== null" :abre="abreCliente" @escolher="escolher" @abrir="verCliente(daVez!.cliente.id)" />

      <div v-if="vez && daVez && cena" :key="`toque-${vez.id}`" class="c-chega" data-cena>
        <h1 class="c-t1 nome" data-titulo>{{ daVez.cliente.nome }}</h1>
        <p v-if="cena.sub" class="c-sub">{{ cena.sub }}</p>
        <FalaCliente :texto="cena.fala" />
        <p v-if="cena.leg" class="c-leg" data-leg>{{ cena.leg }}</p>
        <Toque :toque="vez" :equipe="equipe" :batendo="batendo !== null" :focar="focar" :dar-toque="dar" :recusar-toque="recusar" @adiar="adiar(vez)" />
      </div>

      <div v-else-if="falta" class="c-chega" data-cena data-falta>
        <h1 class="c-t1 nome" data-titulo>{{ falta.titulo }}</h1>
        <p class="c-fala">{{ falta.fala }}</p>
        <p v-if="falta.passo" class="mt-7"><RouterLink :to="falta.passo.para" class="c-botao">{{ falta.passo.rotulo }}</RouterLink></p>
        <p v-if="falta.outro" class="mt-5"><RouterLink :to="falta.outro.para" class="c-palavra">{{ falta.outro.rotulo }}</RouterLink></p>
      </div>

      <div v-else-if="fim && !decide && !dia.length" class="c-chega" data-cena>
        <h1 class="c-t1 nome" data-titulo>{{ saudacao(sessao.usuario?.nome) }}</h1>
        <p class="c-fala">Nada espera por você hoje.</p>
      </div>

      <div v-else-if="fim" class="c-chega" data-cena>
        <h1 class="c-t1 nome" data-titulo>Tudo em dia</h1>
        <p class="c-fala">{{ dia.length ? 'Amanhã eu olho de novo.' : 'Ninguém precisa de um toque hoje. Amanhã eu olho de novo.' }}</p>
        <template v-if="contar">
          <p class="c-fala">{{ contar.texto }}</p>
          <p class="mt-7"><RouterLink :to="contar.passo!.para" class="c-botao c-leve" data-continuar-contando>Continuar contando</RouterLink></p>
        </template>
        <p v-if="adiados.length" class="c-leg">{{ maiuscula(porExtenso(adiados.length)) }} {{ plural(adiados.length, 'ficou', 'ficaram') }} para amanhã. <button type="button" class="c-liga" data-ver-adiado @click="r.abrir(adiados[0]!.id)">Ver agora</button></p>
      </div>

      <Esperando v-else-if="!erro" />
      <p v-else role="alert" class="c-fala pt-16">{{ erro }} <button type="button" class="c-liga" @click="r.carregar()">Tentar de novo</button></p>
    </div>

    <section v-if="pronto && (turma.length || notas.length)" class="c-coluna turma" :class="{ fim }" aria-label="Os seus clientes">
      <Turma :clientes="turma" :tocado="r.tocado" />
      <p v-if="legendaDaTurma" class="mt-7 text-balance text-[var(--sombra)]" data-turma-legenda>{{ legendaDaTurma }}</p>
      <p v-for="n in notas" :key="n.texto" class="c-leg" data-nota-do-dia>{{ n.texto }}{{ ' ' }}<RouterLink v-if="n.passo" :to="n.passo.para" class="c-liga">{{ n.passo.rotulo }}</RouterLink></p>
    </section>
    <MaisDetalhes v-if="pronto" lugar="hoje" />
  </div>
</template>

<style scoped>
.voz { min-height: 35px; padding-top: 10px; color: var(--sombra); outline: none; }
.nome { margin-top: 20px; }
.turma { padding-top: clamp(48px, 9vh, 96px); }
.fim { padding-top: 64px; }
@media (max-width: 719.98px) and (max-height: 760px) {
  .voz { min-height: 29px; padding-top: 4px; }
  .nome { margin-top: 12px; }
}
</style>
