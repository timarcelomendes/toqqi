<script setup lang="ts">
// Um cliente, cara a cara: como ele está agora (e o toque, se pede um), os últimos seis meses, a conversa e com quem falar.
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ApiError, decisoesApi, mensagemDoErro, type AceitarDecisao, type Decisao, type MotivoRecusa } from '@/api'
import { avisar } from '@/composables/avisos'
import BarrasMeses from './BarrasMeses.vue'
import Conversa from './Conversa.vue'
import Esperando from './Esperando.vue'
import FalaCliente from './FalaCliente.vue'
import FichaCliente from './FichaCliente.vue'
import LinkAbrir from './LinkAbrir.vue'
import Roda from './Roda.vue'
import Toque from './Toque.vue'
import { cenaDoCliente, cenaDoToque, contatoDe, pelo, seisMeses, type QuemFala } from './frases'
import { conversa } from './historia'
import { humorDaDecisao, humorDoCliente } from './humor'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { usarDia } from './usarDia'

const props = defineProps<{ empresaId: number | null }>()
const router = useRouter()
const r = usarDia()
const { historias, equipe, batendo, acabou, podeDesfazer } = r

// ---- ler ----
const naoExiste = ref(false)
const erro = ref<string | null>(null)
async function ler() {
  naoExiste.value = props.empresaId === null
  erro.value = null
  if (props.empresaId === null) return
  try {
    const h = await r.lerCliente(props.empresaId)
    document.title = `${h.cliente.nome} · Toqqi`
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) naoExiste.value = true
    else erro.value = mensagemDoErro(e)
  }
}
onMounted(ler)
const h = computed(() => (props.empresaId === null ? null : (historias.value[props.empresaId] ?? null)))
const meses = computed(() => (h.value ? seisMeses(h.value.cliente, h.value.hoje) : null))
const falas = computed(() => (h.value ? conversa(h.value, h.value.decisao?.resposta_id ?? null) : []))

// ---- a cena ----
const cliente = computed(() => h.value?.cliente ?? null)
const decisao = computed(() => h.value?.decisao ?? null)
const cena = computed(() => (h.value && cliente.value ? (decisao.value ? cenaDoToque(decisao.value, cliente.value.por_mes, h.value.hoje) : cenaDoCliente(h.value)) : null))
const tocadoHoje = computed(() => cliente.value?.toques[0] === 0 || cliente.value?.marcado === 0)
const roda = computed(() => (cliente.value ? [{ chave: cliente.value.id, nome: cliente.value.nome, humor: decisao.value ? humorDaDecisao(decisao.value) : humorDoCliente(cliente.value.situacao, cliente.value.respostas[0]), calma: !decisao.value, dado: tocadoHoje.value }] : []))

// ---- o toque: o que espera ou um por conta própria ----
const abriu = ref(false)
const contatoId = ref<number | null>(null)
const pronto = computed(() => h.value?.prontos.find((p) => p.contato?.id === contatoId.value) ?? h.value?.prontos[0] ?? null)
const toque = computed(() => decisao.value ?? (abriu.value ? pronto.value : null))
const carinha = ref<InstanceType<typeof Roda> | null>(null)
const focar = ref(false)
/** Do clique até a história nova chegar: a cena não volta atrás no meio do caminho. */
const dando = ref(false)
function abrirToque(e: MouseEvent) {
  focar.value = e.detail === 0 // pelo teclado
  abriu.value = true
}
async function dar(corpo: AceitarDecisao, quem: QuemFala, botao: DOMRect) {
  const t = toque.value
  if (!t || props.empresaId === null) return
  dando.value = true
  carinha.value?.tocar(botao)
  try {
    await (await r.dar(t, corpo, quem, t.id === null && t.contato ? { empresaId: props.empresaId, contatoId: t.contato.id } : undefined)).relida
    abriu.value = false
  } finally {
    dando.value = false
  }
}
async function recusar(motivo: MotivoRecusa) {
  if (decisao.value) await r.recusar(decisao.value, motivo)
}
function adiar() {
  if (!decisao.value) return void (abriu.value = false)
  r.adiar(decisao.value)
  voltar()
}
async function desfazer(d?: Decisao) {
  try {
    if (d) await decisoesApi.desfazer(d.id)
    else await r.desfazer()
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  }
  await ler()
}

/** De onde se veio; quem abriu pelo endereço vai para Clientes. */
function voltar() {
  if (window.history.state?.back) router.back()
  else void router.push('/clientes')
}
const voz = computed(() => (acabou.value && acabou.value.decisao.empresa?.id === props.empresaId ? acabou.value : null))
</script>

<template>
  <div class="c" data-cliente :aria-busy="!h && !erro && !naoExiste">
    <div class="c-coluna">
      <div class="voz">
        <button type="button" class="volta" :class="{ canto: voz }" aria-label="Voltar" @click="voltar">
          <svg aria-hidden="true" width="8" height="14" viewBox="0 0 8 14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M6.8 1.4L1.4 7l5.4 5.6" /></svg><span v-if="!voz">Voltar</span>
        </button>
        <p role="status" data-voz>
          <template v-if="voz">
            {{ voz.texto }}
            <LinkAbrir v-if="voz.abrir" :abrir="voz.abrir" />{{ ' ' }}
            <button v-if="podeDesfazer" type="button" class="c-liga" data-desfazer @click="desfazer()">Desfazer</button>
          </template>
        </p>
      </div>

      <template v-if="h && cliente && cena">
        <Roda ref="carinha" sozinha :itens="roda" :vez="0" :batendo="batendo !== null || dando" />
        <div :key="`${decisao?.id ?? 0}-${abriu}`" class="c-chega" data-cena>
          <h1 class="c-t1 nome" data-titulo>{{ cliente.nome }}</h1>
          <p v-if="cena.sub" class="c-sub">{{ cena.sub }}</p>
          <FalaCliente :texto="cena.fala" />
          <p v-if="h.marcado && !decisao && !voz" class="c-leg" data-marcado>
            <template v-if="h.marcado.canal === 'email'">Sai um e-mail para {{ contatoDe(h.marcado) }}.</template>
            <template v-else>{{ h.marcado.responsavel ? primeiroNome(h.marcado.responsavel.nome) : 'Você' }} fala com {{ contatoDe(h.marcado) }}, {{ pelo(h.marcado.canal) }}.</template>
            {{ ' ' }}<button v-if="h.marcado.pode_desfazer" type="button" class="c-liga" data-desfazer-marcado @click="desfazer(h.marcado)">Desfazer</button>
          </p>
          <p v-else-if="cena.leg" class="c-leg" data-leg>{{ cena.leg }}</p>
          <Toque
            v-if="toque"
            :toque="toque"
            :outros="decisao ? undefined : h.prontos"
            :equipe="equipe"
            :batendo="batendo !== null || dando"
            :focar="focar"
            :dar-toque="dar"
            :recusar-toque="decisao ? recusar : undefined"
            @adiar="adiar"
            @contato="(i: number) => (contatoId = i)"
          />
          <button v-else-if="pronto" type="button" class="c-botao c-leve mt-[26px]" data-abrir-toque @click="abrirToque">Dar um toque</button>
        </div>
      </template>
      <Esperando v-else-if="!erro && !naoExiste" />
      <p v-else-if="naoExiste" class="c-t1 pt-16" data-titulo>Não achei esse cliente.</p>
      <p v-else-if="erro" role="alert" class="c-fala pt-16">{{ erro }} <button type="button" class="c-liga" @click="ler">Tentar de novo</button></p>
    </div>

    <template v-if="h">
      <section v-if="meses" class="c-coluna pt-[72px]" aria-labelledby="seis-meses" data-seis-meses>
        <h2 id="seis-meses" class="c-t2">Os últimos seis meses</h2>
        <p class="c-sub mb-[26px]">{{ meses.resumo }}</p>
        <BarrasMeses :meses="meses" />
      </section>
      <section v-if="falas.some((f) => f.lado !== 'meio')" class="c-coluna" :class="meses ? 'pt-10' : 'pt-[72px]'" aria-label="A conversa">
        <h2 v-if="!meses" class="c-t2 mb-7">O que já conversamos</h2>
        <Conversa :falas="falas" />
      </section>
      <FichaCliente class="c-coluna pt-[72px]" :historia="h" @mudou="ler" />
    </template>
  </div>
</template>

<style scoped>
.voz { position: relative; min-height: 35px; padding-top: 10px; color: var(--sombra); }
.voz p:empty { display: none; }
.volta { display: inline-flex; align-items: center; gap: 8px; font-weight: 600; transition: color 0.2s; }
.volta:hover { color: var(--tinta); }
.volta::before { content: ''; position: absolute; inset: 0 auto auto 50%; width: 120px; height: 44px; transform: translateX(-50%); }
.canto { position: absolute; left: -4px; top: 0; justify-content: center; width: 32px; height: 44px; }
.canto::before { content: none; }
.canto + p { padding: 0 30px; }
.nome { margin-top: 20px; }
@media (max-width: 719.98px) and (max-height: 760px) {
  .voz { min-height: 29px; padding-top: 4px; }
  .nome { margin-top: 12px; }
}
</style>
