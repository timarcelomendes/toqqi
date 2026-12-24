<script setup lang="ts">
// Se alguém sair (docs/api-ritmo.md §8): quanto das compras só conhece uma pessoa da equipe, e o remédio, um cliente por vez:
// apresentar outra. Quem já saiu vira uma conversa (Contar uma notícia).
import { computed, onMounted, ref, shallowRef, watch } from 'vue'
import { decisoesApi, mensagemDoErro, pontesApi, ritmoApi, type CanalDecisao, type Decisao, type PessoaDaPonte, type Pontes } from '@/api'
import { primeiroNome } from '@/modulos/decisoes/logica'
import BalaoDeTexto from './BalaoDeTexto.vue'
import Cara from './Cara.vue'
import Esperando from './Esperando.vue'
import Palavra from './Palavra.vue'
import Rostos from './Rostos.vue'
import Volta from './Volta.vue'
import { CANAL, mil, nomesCurtos, paraLigar, quantoCompra } from './frases'
import { humorDoCliente } from './humor'
import { apresentacao, ASSUNTO_APRESENTACAO, dosClientes, soConhecem } from './pontes'
import { FOLGA_S } from './usarDia'
import { formatarTelefone } from '@/utils/validacao'

const r = shallowRef<Pontes | null>(null)
const erro = ref<string | null>(null)
async function ler() {
  erro.value = null
  try {
    r.value = await pontesApi.ver()
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}
onMounted(ler)
const pessoas = computed(() => (r.value?.pessoas ?? []).filter((p) => p.so.clientes))
const curtos = computed(() => nomesCurtos(r.value?.equipe ?? []))
const nomeDe = (p: { id: number; nome: string }) => curtos.value.get(p.id) ?? primeiroNome(p.nome)

// ---- apresentar outra pessoa ----
const aberta = ref<number | null>(null)
const clienteId = ref<number | null>(null)
const quem = ref(0)
const canal = ref<CanalDecisao>('email')
const texto = ref('')
const dando = ref(false)
const falhou = ref<string | null>(null)
const pessoa = computed(() => pessoas.value.find((p) => p.id === aberta.value) ?? null)
const cliente = computed(() => pessoa.value?.clientes.find((c) => c.id === clienteId.value) ?? null)
const outras = computed(() => (r.value?.equipe ?? []).filter((x) => x.id !== aberta.value).map((x) => ({ valor: x.id, rotulo: nomeDe(x) })))
const quemSeApresenta = computed(() => r.value?.equipe.find((x) => x.id === quem.value) ?? null)
const canais = computed(() => (cliente.value?.canais ?? []).map((x) => ({ valor: x, rotulo: CANAL[x] })))
function abrir(p: PessoaDaPonte) {
  aberta.value = p.id
  // quem mais atende, fora ela: já conhece o jeito dos clientes
  quem.value = (r.value?.pessoas.find((x) => x.id !== p.id) ?? r.value?.equipe.find((x) => x.id !== p.id))?.id ?? 0
  clienteId.value = (p.clientes.find((c) => !c.espera && c.canais.length) ?? p.clientes[0])?.id ?? null
}
watch(clienteId, () => (canal.value = cliente.value?.canais[0] ?? 'ligacao'))
watch([clienteId, quem, canal], () => {
  falhou.value = null
  const c = cliente.value
  if (c?.contato && quemSeApresenta.value) texto.value = apresentacao(canal.value, { cliente: c.contato.nome, quem: quemSeApresenta.value.nome, conta: r.value!.conta, com: pessoa.value!.nome })
})
const feito = ref<{ texto: string; id: number; ate: number; abrir: string | null } | null>(null)
const agora = ref(Date.now())
let relogio: ReturnType<typeof setInterval> | undefined
async function apresentar() {
  const c = cliente.value
  const q = quemSeApresenta.value
  if (!c?.contato || !q || dando.value) return
  dando.value = true
  falhou.value = null
  const contato = primeiroNome(c.contato.nome)
  try {
    const d: Decisao = await ritmoApi.darToque(c.id, { contato_id: c.contato.id, canal: canal.value, texto: texto.value.trim(), assunto: canal.value === 'email' ? ASSUNTO_APRESENTACAO : undefined, responsavel_id: q.id, folga: FOLGA_S })
    if (d.situacao === 'falhou') return void (falhou.value = d.erro ?? 'Não saiu.')
    const nome = nomeDe(q)
    const como = canal.value === 'email' ? `O e-mail de ${nome} para ${contato} já vai sair.` : q.tem_email ? `${nome} já recebe ${canal.value === 'whatsapp' ? 'a mensagem pronta' : 'o que dizer'} no e-mail.` : `Agora é com ${nome}.`
    feito.value = { texto: como, id: d.id, ate: Date.now() + (FOLGA_S - 1) * 1000, abrir: canal.value === 'whatsapp' && !q.tem_email ? (d.link_whatsapp ?? null) : null }
    clearInterval(relogio)
    relogio = setInterval(() => {
      agora.value = Date.now()
      if (feito.value && agora.value > feito.value.ate) clearInterval(relogio)
    }, 1000)
    const proximo = pessoa.value?.clientes.find((x) => x.id !== c.id && !x.espera && x.canais.length)?.id ?? null
    passou(c.id, q)
    clienteId.value = proximo
    if (proximo === null) aberta.value = null
  } catch (e) {
    falhou.value = mensagemDoErro(e)
  } finally {
    dando.value = false
  }
}
/** O cliente ganha a segunda ponte aqui mesmo, sem reler: a conta diminui na frente de quem usa. */
function passou(id: number, q: { id: number; nome: string }) {
  r.value = {
    ...r.value!, pessoas: r.value!.pessoas.map((p) => {
      const c = p.clientes.find((x) => x.id === id)
      if (!c) return p
      return { ...p, so: { clientes: p.so.clientes - 1, por_mes: p.so.por_mes - (c.por_mes ?? 0) }, clientes: p.clientes.filter((x) => x.id !== id), com_ponte: [{ ...c, ponte: { id: q.id, nome: q.nome } }, ...p.com_ponte] }
    }),
  }
}
async function desfazer() {
  if (!feito.value) return
  try {
    await decisoesApi.desfazer(feito.value.id)
    feito.value = null
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
  await ler()
}
const rostos = (p: PessoaDaPonte) => p.clientes.map((c) => ({ id: c.id, nome: c.nome, humor: humorDoCliente(c.situacao, c.nota), valor: c.por_mes }))
</script>

<template>
  <div class="c" data-pontes>
    <div class="c-coluna">
      <Volta para="/clientes" :voz="!!feito">
        <template v-if="feito">{{ feito.texto }}{{ ' ' }}<a v-if="feito.abrir" :href="feito.abrir" target="_blank" rel="noopener noreferrer" class="c-liga">Abrir a conversa</a>{{ ' ' }}<button v-if="agora < feito.ate" type="button" class="c-liga" data-desfazer @click="desfazer">Desfazer</button></template>
      </Volta>
      <h1 class="c-t1 mt-7" data-titulo>Se alguém sair</h1>
      <p class="c-fala">Os clientes que só conhecem uma pessoa podem ir embora junto com ela. Dá para apresentar mais alguém antes.</p>

      <template v-if="r && !r.pessoas.length">
        <Cara class="mx-auto mt-12" :humor="0.5" :lado="104" :semente="5" />
        <p class="c-fala">Diga quem cuida de cada cliente, e eu mostro o quanto depende de cada pessoa.</p>
        <p class="mt-7"><RouterLink to="/contatos?aba=responsaveis" class="c-botao c-leve">Dizer quem cuida</RouterLink></p>
      </template>
      <template v-else-if="r && !pessoas.length">
        <Cara class="mx-auto mt-12" :humor="1" :lado="104" laranja :semente="5" />
        <p class="c-fala">Todo cliente já conhece mais de uma pessoa daqui.</p>
      </template>

      <section v-for="p in pessoas" :key="p.id" class="parte" :aria-labelledby="`p-${p.id}`" :data-pessoa="p.nome">
        <h2 :id="`p-${p.id}`" class="valor">{{ soConhecem(p, nomeDe(p)) }}</h2>
        <p class="c-sub">{{ dosClientes(p) }}</p>
        <Rostos v-if="aberta !== p.id" class="mt-6" :rostos="rostos(p)" :leva="(id) => `/contatos/empresas/${id}`" :rotulo="`Os clientes que só conhecem ${nomeDe(p)}`" />
        <template v-else>
          <Rostos v-model="clienteId" class="mt-6" :rostos="rostos(p)" :rotulo="`Os clientes que só conhecem ${nomeDe(p)}`" />
          <div v-if="cliente" class="mt-6" aria-live="polite" data-apresentar-area>
            <p class="text-lg font-bold tracking-[-0.015em]">{{ cliente.nome }}</p>
            <p v-if="cliente.por_mes" class="c-sub">{{ quantoCompra(cliente.por_mes, cliente.situacao === 'parou') }}</p>
            <p v-if="cliente.espera" class="c-fala">Já há um toque esperando por ele. <RouterLink :to="`/contatos/empresas/${cliente.id}`" class="c-liga">Ver</RouterLink></p>
            <p v-else-if="!cliente.contato" class="c-fala">Falta um contato com telefone ou e-mail. <RouterLink :to="`/contatos/empresas/${cliente.id}`" class="c-liga">Ver o cliente</RouterLink></p>
            <template v-else-if="cliente.canais.length">
              <p v-if="canal === 'ligacao' && cliente.contato.telefone" class="mt-3"><a :href="paraLigar(cliente.contato.telefone)" class="font-bold hover:underline">{{ formatarTelefone(cliente.contato.telefone) }}</a></p>
              <BalaoDeTexto v-model="texto" class="mt-5" rotulo="Como a pessoa se apresenta" :desabilitado="dando" />
              <p v-if="falhou" role="alert" class="mt-3 font-bold text-erro">{{ falhou }}</p>
              <p class="mt-3 text-balance text-[var(--sombra)]" data-frase><Palavra v-model="quem" rotulo="Quem se apresenta" :opcoes="outras" :desabilitado="dando" /> se apresenta a {{ primeiroNome(cliente.contato.nome) }}, {{ canal === 'whatsapp' ? 'pelo' : 'por' }} <span class="whitespace-nowrap"><Palavra v-model="canal" rotulo="Por onde" :opcoes="canais" :desabilitado="dando" />.</span></p>
              <p class="mt-5"><button type="button" class="c-botao" :disabled="dando" data-apresentar @click="apresentar">{{ dando ? 'Apresentando' : 'Apresentar' }}</button></p>
            </template>
            <p v-else class="c-fala">{{ primeiroNome(cliente.contato.nome) }} recebeu uma mensagem há pouco. Tente daqui a alguns dias.</p>
          </div>
        </template>
        <p class="acoes" :class="{ empilha: aberta !== p.id }">
          <button v-if="aberta !== p.id && outras.length + (aberta === null ? 0 : 1) > 0" type="button" class="c-botao c-leve" data-abrir-apresentar @click="abrir(p)">Apresentar outra pessoa</button>
          <button v-else-if="aberta === p.id" type="button" class="calmo" @click="aberta = null">Fechar</button>
          <RouterLink :to="{ path: '/contar', query: { tipo: 'vendedor', sai: String(p.id) } }" class="calmo" data-ja-saiu>{{ nomeDe(p) }} já saiu</RouterLink>
        </p>
        <p v-if="p.com_ponte.length" class="c-leg" data-com-ponte>{{ p.com_ponte.length === 1 ? `${p.com_ponte[0]!.nome} já conhece ${nomeDe(p.com_ponte[0]!.ponte!)}.` : `Outros ${p.com_ponte.length} já conhecem mais alguém.` }}</p>
      </section>

      <p v-if="r?.sem_ninguem.clientes && r.pessoas.length" class="c-leg !mt-14" data-sem-ninguem>
        {{ r.sem_ninguem.por_mes ? `${mil(r.sem_ninguem.por_mes)} por mês ainda não têm ninguém cuidando.` : `${r.sem_ninguem.clientes === 1 ? 'Um cliente ainda não tem' : `${r.sem_ninguem.clientes} clientes ainda não têm`} ninguém cuidando.` }} <RouterLink to="/contatos?aba=empresas" class="c-liga">Dizer quem cuida</RouterLink>
      </p>
      <Esperando v-if="!r && !erro" />
      <p v-if="erro" role="alert" class="c-fala">{{ erro }} <button type="button" class="c-liga" @click="ler">Tentar de novo</button></p>
    </div>
  </div>
</template>

<style scoped>
.parte { padding-top: 64px; }
.valor { font-size: 26px; line-height: 33px; font-weight: 700; letter-spacing: -0.03em; text-wrap: balance; }
.acoes { display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 6px 26px; margin-top: 22px; }
.acoes .c-botao { height: 50px; padding: 0 26px; font-size: 16.5px; }
@media (max-width: 560px) { .empilha { flex-direction: column; } }
.calmo { display: inline-flex; align-items: center; min-height: 44px; font-weight: 600; color: var(--sombra); transition: color 0.2s; }
.calmo:hover { color: var(--tinta); }
</style>
