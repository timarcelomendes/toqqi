<script setup lang="ts">
// Com quem falar, quem cuida, quando sai a próxima pesquisa e o que dá para mudar no cadastro.
import { computed, ref } from 'vue'
import { empresasApi, mensagemDoErro, type Empresa, type HistoriaCliente } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { formatarTelefone } from '@/utils/validacao'
import ModalDesfecho from '@/modulos/contatos/ModalDesfecho.vue'
import ModalEmpresa from '@/modulos/contatos/ModalEmpresa.vue'
import Palavra from './Palavra.vue'
import { diasAtras, noDia, paraLigar } from './frases'

const props = defineProps<{ historia: HistoriaCliente }>()
const emit = defineEmits<{ mudou: [] }>()
const sessao = useSessaoStore()
const CABEM = 4
const todos = ref(false)

const cliente = computed(() => props.historia.cliente)
const ativo = computed(() => props.historia.empresa.ativa && !props.historia.empresa.perdida_em)
const edita = computed(() => sessao.pode('contatos.editar'))
const pesquisa = computed(() => {
  const em = props.historia.pesquisa_em
  return ativo.value && em ? `A próxima pesquisa sai ${noDia(props.historia.hoje, diasAtras(props.historia.hoje, em))}.` : ''
})
const ativos = computed(() => props.historia.contatos.filter((c) => c.ativo))
const mostra = computed(() => (todos.value ? ativos.value : ativos.value.slice(0, CABEM)))

// ---- quem cuida ----
const cuida = computed({
  get: () => cliente.value.responsavel?.id ?? 0,
  set: async (id: number) => {
    if (!id) return
    try {
      await empresasApi.atualizar(cliente.value.id, { responsavel_id: id })
      emit('mudou')
    } catch (e) {
      avisar.erro(mensagemDoErro(e))
    }
  },
})
const opcoes = computed(() => {
  const lista = props.historia.equipe.map((p) => ({ valor: p.id, rotulo: primeiroNome(p.nome) }))
  return cliente.value.responsavel ? lista : [{ valor: 0, rotulo: 'ninguém' }, ...lista]
})

// ---- mudar o cadastro: as janelas de sempre ----
const empresa = ref<Empresa | null>(null)
const editar = ref(false)
const desfecho = ref<{ aberto: boolean; modo: 'perda' | 'retorno' }>({ aberto: false, modo: 'perda' })
async function abrir(qual: 'editar' | 'perda' | 'retorno') {
  try {
    empresa.value = await empresasApi.obter(cliente.value.id)
    if (qual === 'editar') editar.value = true
    else desfecho.value = { aberto: true, modo: qual }
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  }
}
</script>

<template>
  <section aria-labelledby="com-quem-falar" data-ficha>
    <h2 id="com-quem-falar" class="c-t2">Com quem falar</h2>
    <p class="c-sub text-balance">
      <template v-if="!edita && !cliente.responsavel">Ninguém cuida deste cliente ainda.</template>
      <template v-else-if="opcoes.length">Quem cuida é <span class="whitespace-nowrap"><Palavra v-model="cuida" rotulo="Quem cuida deste cliente" :opcoes="opcoes" :desabilitado="!edita" />.</span></template>
      {{ pesquisa }}
    </p>
    <ul v-if="ativos.length" class="mt-6 flex flex-col gap-5 text-left">
      <li v-for="c in mostra" :key="c.id" class="flex flex-wrap justify-between gap-x-6">
        <RouterLink :to="`/contatos/${c.id}`" class="font-bold hover:underline">{{ c.nome }}</RouterLink>
        <span class="flex min-w-0 flex-col text-[var(--sombra)] min-[480px]:items-end">
          <a v-if="c.telefone" :href="paraLigar(c.telefone)" class="hover:underline">{{ formatarTelefone(c.telefone) }}</a>
          <a v-if="c.email" :href="`mailto:${c.email}`" class="max-w-full truncate hover:underline">{{ c.email }}</a>
        </span>
      </li>
    </ul>
    <p v-else-if="ativo" class="mt-5">Falta um contato com telefone ou e-mail. <RouterLink v-if="edita" to="/contatos" class="c-liga">Adicionar</RouterLink></p>
    <button v-if="ativos.length > CABEM && !todos" type="button" class="c-liga mt-4 min-h-11" @click="todos = true">Mais {{ ativos.length - CABEM }}</button>
    <p class="acoes" data-acoes>
      <RouterLink :to="`/contatos/empresas/${cliente.id}/ficha`" data-ficha-completa>Ficha completa</RouterLink>
      <RouterLink v-if="ativo && ativos.length && sessao.pode('decisoes.aceitar')" :to="{ path: '/imas', query: { cliente: String(cliente.id) } }" data-ima-do-cliente>O ímã dele</RouterLink>
      <template v-if="edita">
        <button type="button" data-editar @click="abrir('editar')">Editar os dados</button>
        <button v-if="ativo" type="button" data-perda @click="abrir('perda')">Deixou de ser cliente</button>
        <button v-else-if="historia.empresa.perdida_em" type="button" data-retorno @click="abrir('retorno')">Voltou a ser cliente</button>
      </template>
    </p>
    <ModalEmpresa v-model:aberto="editar" :empresa="empresa" @salvo="emit('mudou')" />
    <ModalDesfecho v-model:aberto="desfecho.aberto" :empresa="empresa" :modo="desfecho.modo" @salvo="emit('mudou')" />
  </section>
</template>

<style scoped>
.acoes { display: flex; flex-wrap: wrap; justify-content: center; margin-top: 32px; gap: 0 28px; font-size: 14.5px; font-weight: 600; color: var(--sombra); }
.acoes > * { display: inline-flex; align-items: center; min-height: 44px; transition: color 0.2s; }
.acoes > :hover { color: var(--tinta); }
</style>
