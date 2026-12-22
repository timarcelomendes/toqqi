<script setup lang="ts">
// 0038: uma decisão por vez, em foco (Início). À esquerda o caso: quanto está em jogo, o que aconteceu, por quê e o
// gráfico das compras. À direita a decisão do Toqqi numa frase, com quem fala, quando e por onde trocáveis ali mesmo,
// a mensagem pronta para editar e um botão. O que a tela mostra é exatamente o que sai.
import { computed, ref, useId, watch } from 'vue'
import { decisoesApi, type CanalDecisao, type Decisao, type QuandoDecisao, type ResumoInicioDecisoes } from '@/api'
import { useFormulario } from '@/composables/formulario'
import { avisar } from '@/composables/avisos'
import { moedaInteira } from '@/utils/formatos'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import Campo from '@/components/ui/Campo.vue'
import TrechoTrocavel from '@/components/ui/TrechoTrocavel.vue'
import GraficoCompras from './GraficoCompras.vue'
import ModalRecusar from './ModalRecusar.vue'
import { aoAceitarFoco, corpoDoAceite, opcoesQuando, ROTULOS_VARIANTE, textoPronto, trocarNome, variantesDe, type Variante } from './foco'
import { MAX_TEXTO, primeiroNome, ROTULOS_CANAL, validarAjuste } from './logica'

const props = defineProps<{ decisao: Decisao; responsaveis?: ResumoInicioDecisoes['responsaveis'] }>()
const emit = defineEmits<{ atualizada: [Decisao]; adiar: [] }>()
const d = computed(() => props.decisao)
const id = useId()

// ── As escolhas da frase ──
const VOCE = 0
const quem = ref<number>(VOCE)
const quando = ref<QuandoDecisao>('agora')
const canal = ref<CanalDecisao>('whatsapp')
const variante = ref<Variante | null>('original')
const texto = ref('')
const assunto = ref('')
const erroTexto = ref<string | null>(null)
const recusarAberto = ref(false)
const { enviando, erroGeral, executar, limpar } = useFormulario()

const pessoas = computed(() => {
  const atual = d.value.responsavel
  const lista = (props.responsaveis ?? []).map((r) => ({ ...r, tem_teams: r.id === atual?.id && atual.tem_teams }))
  if (atual && !lista.some((r) => r.id === atual.id)) lista.unshift({ id: atual.id, nome: atual.nome, tem_email: atual.tem_email, tem_teams: atual.tem_teams })
  return lista
})
const pessoa = computed(() => pessoas.value.find((p) => p.id === quem.value) ?? null)
/** O primeiro nome; o nome inteiro quando duas pessoas têm o mesmo primeiro nome. */
const opcoesQuem = computed(() => {
  const curtos = pessoas.value.map((p) => primeiroNome(p.nome))
  const lista = pessoas.value.map((p, i) => ({ valor: p.id, rotulo: curtos.filter((c) => c === curtos[i]).length > 1 ? p.nome : curtos[i]! }))
  return d.value.responsavel ? lista : [{ valor: VOCE, rotulo: 'Você' }, ...lista]
})
const quandos = computed(() => opcoesQuando())
const canais = computed(() => (d.value.canais.length ? d.value.canais : [{ valor: d.value.canal }]).map((c) => ({ valor: c.valor, rotulo: c.valor === 'whatsapp' ? 'WhatsApp' : c.valor === 'email' ? 'e-mail' : 'telefone' })))
const variantes = computed(() => variantesDe(d.value, canal.value))
const contato = computed(() => (d.value.contato ? primeiroNome(d.value.contato.nome) : 'o cliente'))

function pronto(v: Variante) {
  return trocarNome(textoPronto(d.value, canal.value, v), d.value.responsavel?.nome, pessoa.value?.nome)
}
function usar(v: Variante) {
  variante.value = v
  texto.value = pronto(v)
  erroTexto.value = null
}
watch(
  () => d.value.id,
  () => {
    limpar()
    quem.value = d.value.responsavel?.id ?? VOCE
    quando.value = 'agora'
    canal.value = d.value.canal
    assunto.value = d.value.assunto ?? ''
    usar('original')
  },
  { immediate: true },
)
// a IA terminou de escrever: troca a mensagem, se a pessoa ainda não mexeu nela
watch(
  () => d.value.texto,
  () => {
    if (variante.value === 'original' && canal.value === d.value.canal) usar('original')
  },
)
watch(canal, (c) => {
  assunto.value = d.value.mensagens?.[c]?.assunto ?? ''
  usar('original')
})
watch(quem, (novo, antigo) => {
  const nome = (i: number) => pessoas.value.find((p) => p.id === i)?.nome
  texto.value = trocarNome(texto.value, nome(antigo), nome(novo))
})
function digitar(e: Event) {
  texto.value = (e.target as HTMLTextAreaElement).value
  variante.value = null
  erroTexto.value = null
}

// ── O caso ──
const nomeCaso = computed(() => d.value.empresa?.nome ?? d.value.contato?.nome ?? 'o cliente')
const rotuloTexto = computed(() => (canal.value === 'ligacao' ? 'O roteiro da ligação' : 'A mensagem pronta'))
/** No e-mail, quem fala só aparece na frase quando a mensagem leva o nome da pessoa. */
const assina = computed(() => !!pessoa.value && trocarNome(texto.value, pessoa.value.nome, '\u0000') !== texto.value)
/** O "R$" não se separa do número na quebra de linha. */
const porque = computed(() => d.value.porque.replace(/R\$ /g, 'R$\u00a0'))
const depois = computed(() => aoAceitarFoco(d.value, canal.value, quando.value, pessoa.value))

async function aceitar() {
  erroTexto.value = validarAjuste(canal.value, texto.value).texto ?? null
  if (erroTexto.value) return
  const r = await executar(() =>
    decisoesApi.aceitar(d.value.id, corpoDoAceite(d.value, { responsavelId: quem.value || null, quando: quando.value, canal: canal.value, texto: texto.value, assunto: assunto.value })),
  )
  if (!r) return
  if (r.situacao === 'falhou') avisar.erro(`A decisão não saiu: ${r.erro}`)
  emit('atualizada', r)
}
function recusada(r: Decisao) {
  avisar.info('Decisão recusada. O Toqqi guarda o motivo para decidir melhor.')
  emit('atualizada', r)
}
</script>

<template>
  <article class="grid items-start gap-7 lg:grid-cols-[minmax(0,1fr)_minmax(22rem,26rem)] lg:grid-rows-[auto_1fr] lg:gap-x-10" :data-foco="d.id" :aria-labelledby="`${id}-caso`">
    <section class="flex min-w-0 flex-col gap-3">
      <p v-if="d.valor_em_jogo" class="flex flex-wrap items-baseline gap-x-3" data-valor-em-jogo>
        <strong class="text-4xl font-extrabold leading-none tracking-tight tabular-nums text-texto sm:text-5xl">{{ moedaInteira(d.valor_em_jogo) }}</strong>
        <span class="text-base text-texto-suave">{{ d.tipo === 'retorno_concluido' ? 'por mês é quanto ele compra' : 'por mês em jogo' }}</span>
      </p>
      <h2 :id="`${id}-caso`" class="max-w-2xl text-balance text-xl font-bold leading-snug tracking-tight text-texto sm:text-2xl">{{ d.manchete ?? d.titulo }}</h2>
      <p class="max-w-2xl text-pretty leading-relaxed text-texto-suave" data-porque>{{ porque }}</p>
    </section>

    <!-- no celular, a decisão vem antes do gráfico: o botão fica perto do caso -->
    <section class="flex flex-col lg:col-start-2 lg:row-span-2 lg:row-start-1 gap-4 rounded-3xl border border-borda bg-superficie p-5 sm:p-6" aria-label="A decisão do Toqqi">
      <h3 class="text-sm font-bold text-texto-suave">A decisão do Toqqi</h3>
      <p class="text-pretty text-lg font-bold leading-loose text-texto" data-frase-decisao>
        <template v-if="canal === 'email'">Eu escrevo <TrechoTrocavel v-model="quando" rotulo="Quando" :opcoes="quandos" :desabilitado="enviando" /> para {{ contato }}, por <TrechoTrocavel v-model="canal" rotulo="Por onde falar" :opcoes="canais" :desabilitado="enviando" /><template v-if="assina">, em nome de <TrechoTrocavel v-model="quem" rotulo="Quem fala com o cliente" :opcoes="opcoesQuem" :desabilitado="enviando" /></template>.</template>
        <template v-else><TrechoTrocavel v-model="quem" rotulo="Quem fala com o cliente" :opcoes="opcoesQuem" :desabilitado="enviando" /> fala <TrechoTrocavel v-model="quando" rotulo="Quando" :opcoes="quandos" :desabilitado="enviando" /> com {{ contato }}, por <TrechoTrocavel v-model="canal" rotulo="Por onde falar" :opcoes="canais" :desabilitado="enviando" />.</template>
      </p>
      <p v-if="d.pode_aceitar" class="-mt-2 text-xs text-texto-suave">Toque no que está destacado para mudar.</p>

      <Alerta v-if="erroGeral" tom="erro">{{ erroGeral }}</Alerta>
      <Campo v-if="canal === 'email'" v-model="assunto" rotulo="Assunto" maxlength="150" :desabilitado="enviando" data-assunto />
      <div class="flex flex-col gap-2">
        <label :for="`${id}-texto`" class="text-sm font-bold text-texto">{{ rotuloTexto }}</label>
        <textarea
          :id="`${id}-texto`"
          :value="texto"
          :rows="canal === 'whatsapp' ? 5 : 8"
          :maxlength="MAX_TEXTO"
          :disabled="enviando || !d.pode_aceitar"
          :aria-invalid="erroTexto ? 'true' : undefined"
          :aria-describedby="erroTexto ? `${id}-erro` : undefined"
          class="w-full resize-y rounded-2xl rounded-bl border border-marca/25 bg-marca-suave px-4 py-3 text-base leading-relaxed text-texto focus-visible:outline-2 focus-visible:outline-foco"
          data-texto-foco
          @input="digitar"
        />
        <p v-if="erroTexto" :id="`${id}-erro`" class="text-sm font-medium text-erro">{{ erroTexto }}</p>
        <p v-if="d.escrevendo && variante === 'original' && canal === d.canal" class="text-xs text-texto-suave">Estou escrevendo uma mensagem sob medida. Até lá, vale esta.</p>
        <div v-if="variantes.length > 1" class="flex flex-wrap gap-1.5" role="group" :aria-label="`Outras versões (${ROTULOS_CANAL[canal]})`">
          <button
            v-for="v in variantes"
            :key="v"
            type="button"
            class="min-h-11 rounded-full border px-3 text-sm font-semibold transition-colors sm:min-h-9"
            :class="variante === v ? 'border-texto bg-texto text-superficie' : 'border-borda-forte text-texto hover:bg-superficie-2'"
            :aria-pressed="variante === v"
            :disabled="enviando"
            :data-variante="v"
            @click="usar(v)"
          >{{ ROTULOS_VARIANTE[v] }}</button>
        </div>
      </div>

      <template v-if="d.pode_aceitar">
        <div class="flex flex-wrap items-center gap-2">
          <Botao tamanho="lg" class="min-w-36" :carregando="enviando" data-aceitar @click="aceitar">Aceitar</Botao>
          <Botao tamanho="lg" variante="fantasma" class="!px-4" :desabilitado="enviando" data-adiar @click="emit('adiar')">Agora não</Botao>
        </div>
        <p class="text-pretty text-sm leading-relaxed text-texto-suave" data-ao-aceitar>{{ depois }}</p>
        <button type="button" class="link self-start text-sm" :disabled="enviando" data-recusar @click="recusarAberto = true">Recusar e dizer por quê</button>
        <ModalRecusar v-model:aberto="recusarAberto" :decisao="d" @recusada="recusada" />
      </template>
      <p v-else class="text-sm text-texto-suave">Só quem aceita as decisões do Toqqi pode decidir esta.</p>
    </section>
    <GraficoCompras v-if="d.grafico" :grafico="d.grafico" :empresa="nomeCaso" />
  </article>
</template>
