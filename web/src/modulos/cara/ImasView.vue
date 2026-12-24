<script setup lang="ts">
// O ímã de cada cliente (docs/api-imas.md): ele aponta a câmera, escolhe uma carinha e o recado chega em Hoje. Imprimir
// todos ou um só, copiar o link (para gravar num adesivo NFC) e trocar o código de um ímã que sumiu.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { imasApi, mensagemDoErro, type ClienteDoIma, type Imas } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import Esperando from './Esperando.vue'
import Ima from './Ima.vue'
import Volta from './Volta.vue'
import { diasAtras, noDia, plural } from './frases'
import { desenharQr, type Qr } from './qr'

const rota = useRoute()
const sessao = useSessaoStore()
const r = shallowRef<Imas | null>(null)
const erro = ref<string | null>(null)
const faz = computed(() => sessao.pode('decisoes.aceitar') && sessao.pode('contatos.ver'))
async function ler() {
  erro.value = null
  try {
    const lido = await imasApi.listar()
    // na primeira visita, cada cliente ganha o código dele
    r.value = faz.value && lido.clientes.some((c) => !c.codigo) ? await imasApi.fazer() : lido
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}
onMounted(ler)

const clientes = computed(() => (r.value?.clientes ?? []).filter((c) => c.codigo))
const escolhido = ref<number | null>(Number(rota.query.cliente) || null)
const aMostra = computed(() => clientes.value.find((c) => c.id === escolhido.value) ?? clientes.value[0] ?? null)
const linkDe = (c: ClienteDoIma) => `${window.location.origin}/t/${c.codigo}`
const qr = shallowRef<Qr | null>(null)
watch(() => aMostra.value && linkDe(aMostra.value), async (link) => (qr.value = link ? await desenharQr(link) : null), { immediate: true })

// ---- a lista, com busca ----
const CABEM = 8
const busca = ref('')
const todos = ref(false)
const semAcento = (s: string) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase()
const achados = computed(() => {
  const q = semAcento(busca.value.trim())
  // quem já tocou vem primeiro, do mais novo ao mais antigo
  return clientes.value.filter((c) => !q || semAcento(c.nome).includes(q)).sort((a, b) => (b.ultimo ?? '').localeCompare(a.ultimo ?? ''))
})
const mostra = computed(() => (todos.value ? achados.value : achados.value.slice(0, CABEM)))
const hoje = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
const quando = (c: ClienteDoIma) => (c.ultimo ? `tocou ${noDia(hoje, diasAtras(hoje, c.ultimo))}` : 'ainda não tocou')
const previa = ref<HTMLElement | null>(null)
function mostrar(c: ClienteDoIma) {
  escolhido.value = c.id
  trocando.value = false
  previa.value?.scrollIntoView?.({ behavior: 'smooth', block: 'center' })
}

// ---- imprimir: a folha só existe nessa hora ----
const folha = shallowRef<{ cliente: ClienteDoIma; qr: Qr }[]>([])
const preparando = ref(false)
async function imprimir(quem: ClienteDoIma[]) {
  if (preparando.value) return
  preparando.value = true
  try {
    folha.value = await Promise.all(quem.map(async (c) => ({ cliente: c, qr: await desenharQr(linkDe(c)) })))
    document.documentElement.classList.add('so-imas')
    await nextTick()
    window.print()
  } finally {
    preparando.value = false
  }
}
const depoisDeImprimir = () => {
  document.documentElement.classList.remove('so-imas')
  folha.value = []
}
onMounted(() => window.addEventListener('afterprint', depoisDeImprimir))
onBeforeUnmount(() => {
  window.removeEventListener('afterprint', depoisDeImprimir)
  document.documentElement.classList.remove('so-imas')
})

// ---- este ímã ----
async function copiar(c: ClienteDoIma) {
  try {
    await navigator.clipboard.writeText(linkDe(c))
    avisar.sucesso('Link copiado.')
  } catch {
    avisar.erro(`Copie daqui: ${linkDe(c)}`)
  }
}
const trocando = ref(false)
async function trocar(c: ClienteDoIma) {
  try {
    const { codigo } = await imasApi.trocar(c.id)
    r.value = { ...r.value!, clientes: r.value!.clientes.map((x) => (x.id === c.id ? { ...x, codigo } : x)) }
    avisar.sucesso('Código novo. O ímã antigo não vale mais.')
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  }
  trocando.value = false
}
</script>

<template>
  <div class="c" data-imas>
    <div class="c-coluna">
      <Volta para="/clientes" />
      <h1 class="c-t1 mt-7" data-titulo>Um ímã para cada cliente</h1>
      <p class="c-fala">Ele aponta a câmera, escolhe uma carinha e você fica sabendo na hora, sem esperar a pesquisa.</p>

      <template v-if="r && aMostra">
        <div ref="previa" class="previa"><Ima :conta="r.conta" :cliente="aMostra.nome" :qr="qr" /></div>
        <p class="mt-8"><button type="button" class="c-botao" :disabled="preparando" data-imprimir @click="imprimir(clientes)">{{ clientes.length === 1 ? 'Imprimir' : `Imprimir os ${clientes.length.toLocaleString('pt-BR')}` }}</button></p>
        <p class="acoes">
          <button v-if="clientes.length > 1" type="button" :disabled="preparando" data-imprimir-um @click="imprimir([aMostra])">Só este</button>
          <a :href="linkDe(aMostra)" target="_blank" rel="noopener" data-experimentar>Experimentar</a>
          <button type="button" data-copiar @click="copiar(aMostra)">Copiar o link</button>
          <template v-if="faz">
            <button v-if="!trocando" type="button" data-trocar @click="trocando = true">O ímã sumiu</button>
            <button v-else type="button" class="!text-[var(--tinta)]" data-trocar-sim @click="trocar(aMostra)">Trocar o código</button>
          </template>
        </p>
        <p class="c-leg !mt-3">Cabem oito por folha A4. Num adesivo NFC, basta encostar: grave nele o link do cliente.</p>

        <section v-if="clientes.length > 1" class="pt-16" aria-labelledby="um-por-um">
          <h2 id="um-por-um" class="c-t2">Um por um</h2>
          <label v-if="clientes.length > CABEM" class="busca">
            <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="var(--sombra)" stroke-width="2.2" stroke-linecap="round"><circle cx="8.8" cy="8.8" r="6.3" /><path d="M13.6 13.6L18 18" /></svg>
            <input v-model="busca" type="search" aria-label="Procurar um cliente" placeholder="Procurar" autocomplete="off" />
          </label>
          <ul class="mt-5 text-left" data-lista>
            <li v-for="c in mostra" :key="c.id">
              <button type="button" class="linha" :aria-pressed="c.id === aMostra.id" @click="mostrar(c)"><span class="min-w-0 font-bold [overflow-wrap:anywhere]">{{ c.nome }}</span><span class="flex-none text-[14.5px] text-[var(--sombra)]">{{ quando(c) }}</span></button>
            </li>
          </ul>
          <p v-if="!achados.length" class="mt-4 text-[var(--sombra)]" role="status">Não achei ninguém com esse nome.</p>
          <button v-if="mostra.length < achados.length" type="button" class="c-liga mt-4 min-h-11" @click="todos = true">Ver os {{ achados.length.toLocaleString('pt-BR') }}</button>
        </section>
        <p v-if="r.sem_contato" class="c-leg !mt-8">{{ r.sem_contato === 1 ? 'Um cliente ficou' : `${r.sem_contato.toLocaleString('pt-BR')} clientes ficaram` }} de fora: falta {{ plural(r.sem_contato, 'um contato dele', 'um contato deles') }}.</p>
      </template>
      <template v-else-if="r">
        <p class="c-leg !mt-6">Antes, preciso conhecer os seus clientes, com um contato de cada um.</p>
        <p class="mt-7"><RouterLink v-if="sessao.pode('importacao.usar')" to="/contatos/importar" class="c-botao c-leve">Trazer uma planilha</RouterLink></p>
      </template>
      <Esperando v-else-if="!erro" />
      <p v-else role="alert" class="c-fala pt-10">{{ erro }} <button type="button" class="c-liga" @click="ler">Tentar de novo</button></p>
    </div>
    <Teleport to="body">
      <div v-if="folha.length && r" class="folha-de-imas" aria-hidden="true"><Ima v-for="f in folha" :key="f.cliente.id" :conta="r.conta" :cliente="f.cliente.nome" :qr="f.qr" /></div>
    </Teleport>
  </div>
</template>

<style scoped>
.previa { --ima: min(100vw - 40px, 420px); display: flex; justify-content: center; margin-top: 34px; }
.previa .ima { box-shadow: 0 0 0 1px rgb(28 23 25 / 0.07), 0 18px 44px rgb(28 23 25 / 0.12); }
.acoes { display: flex; flex-wrap: wrap; justify-content: center; gap: 0 28px; margin-top: 10px; font-size: 14.5px; font-weight: 600; color: var(--sombra); }
.acoes > * { display: inline-flex; align-items: center; min-height: 44px; transition: color 0.2s; }
.acoes > :hover { color: var(--tinta); }
.busca { display: flex; align-items: center; gap: 12px; width: min(100%, 420px); height: 54px; margin: 18px auto 0; padding: 0 22px; border-radius: 999px; background: var(--nevoa); }
.busca:focus-within { box-shadow: 0 0 0 2.5px var(--coral); }
.busca input { flex: 1; min-width: 0; height: 100%; background: none; font: inherit; outline: none !important; }
.busca input::placeholder { color: var(--sombra); opacity: 1; }
.linha { display: flex; align-items: center; justify-content: space-between; gap: 18px; width: 100%; min-height: 48px; padding: 8px 14px; border-radius: 16px !important; text-align: left; transition: background 0.2s; }
.linha:hover, .linha[aria-pressed='true'] { background: var(--nevoa); }
</style>
<style>
/* a folha: só no papel, e só ela */
.folha-de-imas { display: none; page: imas; }
@page imas { size: A4; margin: 10mm; }
@media print {
  .so-imas body > :not(.folha-de-imas) { display: none !important; }
  .so-imas, .so-imas body { background: #fff !important; }
  .so-imas .folha-de-imas { --ima: 95mm; display: grid; grid-template-columns: 95mm 95mm; justify-content: center; gap: 2mm 0; }
  .so-imas .folha-de-imas .ima { border-radius: 0; break-inside: avoid; outline: 0.2mm dashed #d3cbc9; outline-offset: -0.2mm; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
  .so-imas .folha-de-imas .rosto .olhos { animation: none; }
}
</style>
