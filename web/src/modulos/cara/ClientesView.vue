<script setup lang="ts">
// Todos os clientes, um rosto para cada um: primeiro quem pede um toque, depois quem mais compra. A busca acha pelo nome do
// cliente ou de um contato.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ritmoApi } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { useAssistenteStore } from '@/stores/assistente'
import Cara from './Cara.vue'
import Esperando from './Esperando.vue'
import MaisDetalhes from './MaisDetalhes.vue'
import { querProcurar } from './busca'
import { comoEsta } from './frases'
import { atalhosDe } from './lugares'
import { humorDaDecisao, humorDoCliente } from './humor'
import { usarPaginas } from './usarPaginas'

const rota = useRoute()
const router = useRouter()
const sessao = useSessaoStore()
const assistente = useAssistenteStore()
/** Fica no endereço: abrir um cliente e voltar não perde a busca. */
const busca = ref(String(rota.query.busca ?? ''))
const procura = computed(() => busca.value.trim())
const { resposta, itens: clientes, lendo, erro, ler } = usarPaginas({
  chave: () => `clientes|${procura.value}`, buscar: (pagina) => ritmoApi.clientes(procura.value, pagina), itens: (r) => r.clientes,
})
const total = ref(0)
watch(resposta, (r) => r && !procura.value && (total.value = r.total))
let espera: ReturnType<typeof setTimeout> | undefined
watch(busca, () => {
  clearTimeout(espera)
  espera = setTimeout(() => {
    void router.replace({ query: procura.value ? { busca: procura.value } : {} })
    void ler()
  }, 180)
})
onBeforeUnmount(() => clearTimeout(espera))
onMounted(() => void ler())

const atalhos = computed(() => (resposta.value && total.value ? atalhosDe('clientes', sessao.pode) : []))
const campo = ref<HTMLInputElement | null>(null)
watch(
  querProcurar,
  async (quer) => {
    if (!quer) return
    querProcurar.value = false
    await nextTick()
    campo.value?.focus()
    campo.value?.select()
  },
  { immediate: true },
)

const grade = computed(() =>
  clientes.value.map((c) => ({
    id: c.id, nome: c.nome, laranja: !!c.pede, humor: c.pede ? humorDaDecisao({ tipo: c.pede.tipo, dados: { sinal: c.pede.sinal, nota: c.nota?.[1], tipo_nota: c.nota?.[2] } }) : humorDoCliente(c.situacao, c.nota),
    dado: !c.pede && c.marcado === 0, atual: c.atual, texto: c.contato ? `fala com ${c.contato}` : comoEsta(c, resposta.value!.hoje),
  })),
)
/** Enter abre o primeiro achado. */
function abrirPrimeiro() {
  if (procura.value && grade.value[0]) void router.push(`/contatos/empresas/${grade.value[0].id}`)
}
</script>

<template>
  <div class="c pt-7" data-clientes>
    <div class="c-coluna">
      <h1 class="c-t1" data-titulo>{{ total === 1 ? 'Seu cliente' : 'Seus clientes' }}</h1>
      <label class="busca">
        <svg aria-hidden="true" width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="var(--sombra)" stroke-width="2.2" stroke-linecap="round"><circle cx="8.8" cy="8.8" r="6.3" /><path d="M13.6 13.6L18 18" /></svg>
        <input ref="campo" v-model="busca" type="search" aria-label="Procurar um cliente" :placeholder="total > 1 ? `Procurar entre ${total.toLocaleString('pt-BR')}` : 'Procurar'" autocomplete="off" enterkeyhint="search" @keydown.enter="abrirPrimeiro" />
      </label>
      <nav v-if="atalhos.length" class="atalhos" aria-label="O que dá para fazer" data-atalhos>
        <RouterLink v-for="a in atalhos" :key="a.para" :to="a.para">{{ a.rotulo }}</RouterLink>
      </nav>
    </div>

    <ul v-if="grade.length" class="grade" :aria-busy="lendo">
      <li v-for="f in grade" :key="f.id">
        <RouterLink :to="`/contatos/empresas/${f.id}`" class="um" :class="{ antigo: !f.atual }" :data-cliente-na-lista="f.nome">
          <span class="relative"><Cara :humor="f.humor" :laranja="f.laranja" :lado="76" :semente="f.id" /><i v-if="f.dado" class="c-ponto !right-0 !top-0.5 !size-4 !shadow-[0_0_0_3px_var(--fundo)]" /></span>
          <span class="nome">{{ f.nome }}</span>
          <span class="c-leg !mt-0.5">{{ f.texto }}</span>
        </RouterLink>
      </li>
    </ul>
    <Esperando v-if="!resposta && !erro" />
    <p v-if="resposta?.mais" class="mt-10 text-center"><button type="button" class="c-botao c-leve" :disabled="lendo" data-mostrar-mais @click="ler(true)">Mostrar mais</button></p>
    <div v-if="resposta && !grade.length && !erro" class="c-coluna mt-12 text-[var(--sombra)]" role="status">
      <template v-if="procura">
        <p>Não achei ninguém com esse nome.</p>
        <button v-if="assistente.visivel" type="button" class="c-liga mt-3 min-h-11" @click="assistente.abrir(procura)">Perguntar ao ToqqiAI</button>
      </template>
      <p v-else>Ainda não há clientes. <RouterLink v-if="sessao.pode('importacao.usar')" to="/contatos/importar" class="c-liga">Trazer uma planilha</RouterLink></p>
    </div>
    <p v-if="erro" role="alert" class="c-coluna mt-12">{{ erro }} <button type="button" class="c-liga" @click="ler()">Tentar de novo</button></p>
    <MaisDetalhes v-if="resposta" lugar="clientes" />
  </div>
</template>

<style scoped>
.busca { display: flex; align-items: center; gap: 12px; width: min(100%, 420px); height: 54px; margin: 22px auto 0; padding: 0 22px; border-radius: 999px; background: var(--nevoa); }
.busca:focus-within { box-shadow: 0 0 0 2.5px var(--coral); }
.busca input { flex: 1; min-width: 0; height: 100%; background: none; font: inherit; outline: none !important; }
.busca input::placeholder { color: var(--sombra); opacity: 1; }
.busca input::-webkit-search-cancel-button { appearance: none; }
.atalhos { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; margin-top: 16px; }
.atalhos a { display: inline-flex; align-items: center; min-height: 44px; padding: 0 18px; border: 1.5px solid var(--risco); border-radius: 999px; font-size: 15px; font-weight: 600; white-space: nowrap; transition: border-color 0.2s, background 0.2s; }
.atalhos a:hover { border-color: var(--coral); background: var(--rosa); }
.grade { display: flex; flex-wrap: wrap; justify-content: center; gap: 36px 12px; width: min(100% - 40px, 860px); margin: 44px auto 0; }
.grade li { width: 160px; }
.um { display: flex; flex-direction: column; align-items: center; height: 100%; border-radius: 24px; text-align: center; }
.um .rosto { transition: transform 0.25s var(--anda); }
.um:hover .rosto { transform: scale(1.06); }
.antigo .rosto { opacity: 0.45; }
.nome { max-width: 100%; margin-top: 12px; line-height: 21px; font-weight: 700; letter-spacing: -0.01em; overflow-wrap: anywhere; text-wrap: balance; }
@media (max-width: 719.98px) {
  .atalhos a { padding: 0 14px; font-size: 14.5px; }
  .grade { gap: 28px 4px; width: calc(100% - 24px); }
  .grade li { width: calc((100% - 8px) / 3); }
}
</style>
