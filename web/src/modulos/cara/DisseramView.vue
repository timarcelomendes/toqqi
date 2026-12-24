<script setup lang="ts">
// O que eles disseram nos últimos seis meses: quantos estão felizes, mais ou menos e tristes (tocar numa carinha mostra só
// os dela), do que os tristes falam e as palavras de cada um.
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ritmoApi, type HumorVoz } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { primeiroNome } from '@/modulos/decisoes/logica'
import Cara from './Cara.vue'
import Esperando from './Esperando.vue'
import MaisDetalhes from './MaisDetalhes.vue'
import { noDia, plural } from './frases'
import { daNota } from './humor'
import { usarCelular } from './usarCelular'
import { usarPaginas } from './usarPaginas'

const rota = useRoute()
const router = useRouter()
const sessao = useSessaoStore()
const celular = usarCelular()
/** Ficam no endereço: abrir um cliente e voltar não perde o filtro. */
const humor = ref(['feliz', 'neutro', 'triste'].find((h) => h === rota.query.humor) as HumorVoz | undefined)
const tema = ref(typeof rota.query.tema === 'string' ? rota.query.tema : undefined)
const { resposta: d, itens: lista, lendo, erro, ler } = usarPaginas({
  chave: () => `vozes|${humor.value ?? ''}|${tema.value ?? ''}`, buscar: (pagina) => ritmoApi.vozes({ humor: humor.value, tema: tema.value, pagina }), itens: (r) => r.vozes,
})
onMounted(() => void ler())
function filtrar() {
  void router.replace({ query: { ...(humor.value ? { humor: humor.value } : {}), ...(tema.value ? { tema: tema.value } : {}) } })
  void ler()
}

const HUMORES: { chave: HumorVoz; um: string; varios: string; rosto: number }[] = [
  { chave: 'feliz', um: 'feliz', varios: 'felizes', rosto: 1 },
  { chave: 'neutro', um: 'mais ou menos', varios: 'mais ou menos', rosto: 0 },
  { chave: 'triste', um: 'triste', varios: 'tristes', rosto: -1 },
]
function escolherHumor(h: HumorVoz) {
  humor.value = humor.value === h ? undefined : h
  tema.value = undefined
  filtrar()
}
function escolherTema(t: string) {
  tema.value = tema.value === t ? undefined : t
  humor.value = 'triste'
  filtrar()
}
/** Os temas numa palavra, para caber na frase. */
const CURTOS: Record<string, string> = { prazo_entrega: 'entrega', produto_avarias: 'produto', atendimento: 'atendimento', preco_condicoes: 'preço', comunicacao: 'comunicação', sistema_pedidos: 'sistema' }
const temas = computed(() => (d.value?.temas ?? []).map((t) => ({ ...t, nome: CURTOS[t.chave] ?? t.rotulo.toLowerCase() })))
</script>

<template>
  <div class="c pt-7" data-disseram>
    <div class="c-coluna">
      <h1 class="c-t1" data-titulo>O que eles disseram</h1>
      <template v-if="d && !d.total">
        <p class="c-fala">Ninguém respondeu ainda.</p>
        <p v-if="sessao.pode('envios.ver')" class="mt-7"><RouterLink to="/pesquisa" class="c-botao c-leve">Ver a pesquisa</RouterLink></p>
      </template>
      <template v-else-if="d">
        <p class="c-sub">{{ d.total.toLocaleString('pt-BR') }} {{ plural(d.total, 'resposta', 'respostas') }} em seis meses.<span v-if="d.nps !== null" class="whitespace-nowrap">{{ ' ' }}NPS {{ d.nps }}.</span></p>
        <div class="humores">
          <button v-for="h in HUMORES" :key="h.chave" type="button" :aria-pressed="humor === h.chave" :data-humor="h.chave" @click="escolherHumor(h.chave)">
            <Cara :humor="h.rosto" :lado="celular ? 72 : 88" :laranja="humor === h.chave" :semente="h.rosto + 2" />
            <strong>{{ d.humores[h.chave].toLocaleString('pt-BR') }}</strong>
            <span class="c-leg !mt-0">{{ plural(d.humores[h.chave], h.um, h.varios) }}</span>
          </button>
        </div>
        <p v-if="temas.length" class="mx-auto mt-[30px] max-w-[440px] text-balance text-[var(--sombra)]" data-temas>
          Quem está triste fala de
          <template v-for="(t, i) in temas" :key="t.chave"><template v-if="i && i === temas.length - 1">{{ ' e ' }}</template><template v-else-if="i">{{ ' ' }}</template><span class="whitespace-nowrap"><button type="button" class="c-palavra" :class="{ escolhido: tema === t.chave }" :aria-pressed="tema === t.chave" @click="escolherTema(t.chave)">{{ t.nome }}</button>{{ i === temas.length - 1 ? '.' : i < temas.length - 2 ? ',' : '' }}</span></template>
        </p>
        <ul class="mt-12 flex flex-col gap-[30px] text-left" :class="{ 'opacity-60': lendo }" :aria-busy="lendo" data-vozes>
          <li v-for="v in lista" :key="v.id" class="flex gap-[18px]">
            <Cara class="mt-0.5" :humor="daNota(v.nota, v.tipo_nota)" :lado="44" :semente="v.id" />
            <div class="min-w-0">
              <p class="texto">{{ v.texto }}</p>
              <p class="c-leg !mt-[3px]">{{ v.quem ? `${primeiroNome(v.quem)}, ` : '' }}{{ v.canal === 'ima' ? (v.quem ? 'pelo ímã, ' : 'Pelo ímã, ') : '' }}<template v-if="v.empresa"><RouterLink v-if="sessao.pode('contatos.ver')" :to="`/contatos/empresas/${v.empresa.id}`" class="hover:underline">{{ v.empresa.nome }}</RouterLink><template v-else>{{ v.empresa.nome }}</template>, </template>{{ noDia(d.hoje, v.dia).replace(/^em /, '') }}</p>
            </div>
          </li>
        </ul>
        <p v-if="!lista.length && !lendo" class="text-[var(--sombra)]" role="status">Quem respondeu não escreveu nada.</p>
        <button v-if="d.mais" type="button" class="c-botao c-leve mt-12" :disabled="lendo" data-mostrar-mais @click="ler(true)">Mostrar mais</button>
      </template>
      <Esperando v-if="!d && !erro" />
      <p v-if="erro" role="alert" class="c-fala">{{ erro }} <button type="button" class="c-liga" @click="ler()">Tentar de novo</button></p>
    </div>
    <MaisDetalhes v-if="d" lugar="respostas" />
  </div>
</template>

<style scoped>
.humores { display: flex; justify-content: center; gap: clamp(20px, 6vw, 56px); margin-top: 30px; }
.humores button { display: flex; flex-direction: column; align-items: center; border-radius: 24px; }
.humores .rosto { transition: transform 0.25s var(--anda); }
.humores button:hover .rosto { transform: scale(1.05); }
.humores strong { margin-top: 12px; font-size: 24px; line-height: 30px; font-weight: 700; letter-spacing: -0.03em; }
.escolhido { text-decoration-color: var(--coral); }
.texto { font-size: 18px; line-height: 27px; letter-spacing: -0.01em; overflow-wrap: anywhere; white-space: pre-line; }
</style>
