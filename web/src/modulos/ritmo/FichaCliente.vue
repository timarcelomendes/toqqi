<script setup lang="ts">
// O que vem para este cliente e com quem falar: a próxima compra, a pesquisa, os contatos e o que dá para mudar no cadastro.
import { computed, ref } from 'vue'
import { empresasApi, mensagemDoErro, type Empresa, type HistoriaCliente } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { formatarTelefone } from '@/utils/validacao'
import ModalDesfecho from '@/modulos/contatos/ModalDesfecho.vue'
import ModalEmpresa from '@/modulos/contatos/ModalEmpresa.vue'
import { daquiA, diaPorExtenso, diasAtras, paraLigar } from './frases'

const props = defineProps<{ historia: HistoriaCliente }>()
const emit = defineEmits<{ mudou: [] }>()
const sessao = useSessaoStore()
const MAX = 4
const todos = ref(false)

const cliente = computed(() => props.historia.cliente)
const ativo = computed(() => props.historia.empresa.ativa && !props.historia.empresa.perdida_em)
const proxima = computed(() => {
  const c = cliente.value
  if (!ativo.value || !c.compras.length) return null
  if (c.proxima) return `Esperada para ${c.proxima < 7 ? daquiA(props.historia.hoje, c.proxima).replace(/^n[ao] /, '') : diaPorExtenso(props.historia.hoje, -c.proxima)}`
  return c.situacao === 'parou' || c.situacao === 'sumiu' ? 'Sem previsão: saiu do ritmo' : 'Sem previsão'
})
const pesquisa = computed(() => {
  const em = props.historia.pesquisa_em
  return ativo.value && em ? `Sai ${diasAtras(props.historia.hoje, em) >= -1 ? diaPorExtenso(props.historia.hoje, diasAtras(props.historia.hoje, em)) : `em ${diaPorExtenso(props.historia.hoje, diasAtras(props.historia.hoje, em))}`}` : null
})
const ativos = computed(() => props.historia.contatos.filter((c) => c.ativo))
const mostra = computed(() => (todos.value ? ativos.value : ativos.value.slice(0, MAX)))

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
  <section aria-label="O que vem e com quem falar" data-ficha>
    <dl class="grid grid-cols-[104px_minmax(0,1fr)] min-[900px]:grid-cols-[140px_minmax(0,1fr)] gap-x-5 gap-y-3 text-base leading-6">
      <template v-if="proxima">
        <dt class="text-[var(--sombra)]">Próxima compra</dt>
        <dd>{{ proxima }}</dd>
      </template>
      <template v-if="pesquisa">
        <dt class="text-[var(--sombra)]">Pesquisa</dt>
        <dd>{{ pesquisa }}</dd>
      </template>
      <template v-for="c in mostra" :key="c.id">
        <dt class="truncate text-[var(--sombra)]">{{ primeiroNome(c.nome) }}</dt>
        <dd class="min-w-0">
          <RouterLink :to="`/contatos/${c.id}`" class="hover:underline">{{ c.nome }}</RouterLink>
          <a v-if="c.telefone" :href="paraLigar(c.telefone)" class="block text-[var(--sombra)] hover:underline">{{ formatarTelefone(c.telefone) }}</a>
          <a v-if="c.email" :href="`mailto:${c.email}`" class="block truncate text-[var(--sombra)] hover:underline">{{ c.email }}</a>
        </dd>
      </template>
    </dl>
    <button v-if="ativos.length > MAX && !todos" type="button" class="palavra mt-3 min-h-11 text-[15px] decoration-2" @click="todos = true">Mais {{ ativos.length - MAX }} contatos</button>
    <p v-if="ativo && !ativos.length" class="mt-3 text-base">Falta um contato com telefone ou e-mail. <RouterLink v-if="sessao.pode('contatos.editar')" to="/contatos" class="palavra decoration-2">Adicionar</RouterLink></p>
    <p v-if="sessao.pode('contatos.editar')" class="mt-5 flex flex-wrap gap-x-7 text-[15px] font-bold">
      <button type="button" class="min-h-11" data-editar @click="abrir('editar')">Editar os dados</button>
      <button v-if="ativo" type="button" class="min-h-11" data-perda @click="abrir('perda')">Deixou de ser cliente</button>
      <button v-else-if="historia.empresa.perdida_em" type="button" class="min-h-11" data-retorno @click="abrir('retorno')">Voltou a ser cliente</button>
    </p>
    <ModalEmpresa v-model:aberto="editar" :empresa="empresa" @salvo="emit('mudou')" />
    <ModalDesfecho v-model:aberto="desfecho.aberto" :empresa="empresa" :modo="desfecho.modo" @salvo="emit('mudou')" />
  </section>
</template>
