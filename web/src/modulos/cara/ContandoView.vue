<script setup lang="ts">
// Uma conversa em andamento (docs/api-conversas.md): os que faltam ouvir, um por vez, com a mensagem pronta; quem ainda não
// pode ouvir, e por quê; quem já sabe e, depois, quem continuou comprando.
import { computed, nextTick, onMounted, ref, shallowRef, watch } from 'vue'
import { ApiError, conversasApi, mensagemDoErro, type CanalDecisao, type ClienteNaConversa, type ConversaAberta } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { formatarTelefone } from '@/utils/validacao'
import BalaoDeTexto from './BalaoDeTexto.vue'
import Esperando from './Esperando.vue'
import Palavra from './Palavra.vue'
import Roda from './Roda.vue'
import Rostos from './Rostos.vue'
import Volta from './Volta.vue'
import { andamento, conversaNoWhatsApp, cuidado, daVez, depoisDeContar, humorDe, mensagemInteira, nomeDoContato, porqueEsperar, quantos } from './contar'
import { CANAL, diasAtras, horaDe, maiuscula, noDia, paraLigar, plural, porExtenso, quantoCompra, reais } from './frases'
import { TOQUE_MS } from './usarDia'

const props = defineProps<{ conversaId: number | null }>()
const sessao = useSessaoStore()
const c = shallowRef<ConversaAberta | null>(null)
const erro = ref<string | null>(null)
const naoExiste = ref(props.conversaId === null)
async function ler() {
  if (props.conversaId === null) return
  erro.value = null
  try {
    receber(await conversasApi.ver(props.conversaId))
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) naoExiste.value = true
    else erro.value = mensagemDoErro(e)
  }
}
onMounted(ler)

// ---- a fila: quem falta, no lugar em que estava ----
/** Os desta visita, na ordem: quem já ouviu continua no lugar dele. */
const ordem = ref<number[]>([])
/** "Agora não", nesta visita. */
const pulados = ref<number[]>([])
/** Ainda não podiam ouvir, e a pessoa quis contar assim mesmo. */
const forcados = ref<number[]>([])
function receber(nova: ConversaAberta) {
  c.value = nova
  ordem.value = [...ordem.value, ...nova.clientes.filter((x) => daVez(x) && !ordem.value.includes(x.id)).map((x) => x.id)]
}
const falta = (x: ClienteNaConversa) => daVez(x) || (x.situacao === 'espera' && forcados.value.includes(x.id))
const naOrdem = computed(() => ordem.value.flatMap((id) => c.value?.clientes.filter((x) => x.id === id) ?? []))
const aberta = computed(() => !!c.value?.aberta && sessao.pode('decisoes.aceitar'))
const foco = ref<number | null>(null)
const vez = computed(() => {
  if (!aberta.value) return null
  const esperam = naOrdem.value.filter(falta)
  return esperam.find((x) => x.id === foco.value) ?? esperam.find((x) => !pulados.value.includes(x.id)) ?? null
})
const roda = computed(() => naOrdem.value.map((x) => ({ chave: x.id, nome: x.nome, humor: humorDe(x), dado: x.situacao === 'contado' || x.situacao === 'enviando', apagada: x.situacao === 'fora' || pulados.value.includes(x.id) })))
const lugar = computed(() => naOrdem.value.findIndex((x) => x.id === vez.value?.id))
const escolher = (i: number) => {
  const x = naOrdem.value[i]
  if (x && falta(x)) foco.value = x.id
}

// ---- a mensagem deste cliente ----
const canal = ref<CanalDecisao>('ligacao')
const texto = ref('')
function escrever() {
  const x = vez.value
  if (!x || !c.value) return
  texto.value = mensagemInteira(canal.value === 'ligacao' ? c.value.roteiro : c.value.texto, canal.value, nomeDoContato(x), x.quem, c.value.conta)
}
watch(() => vez.value?.id, () => {
  canal.value = vez.value?.canal ?? 'ligacao'
  escrever()
}, { immediate: true })
watch(canal, escrever)
const canais = computed(() => (vez.value?.canais ?? []).map((x) => ({ valor: x, rotulo: CANAL[x] })))

// ---- contei, agora não, não contar ----
const batendo = ref(false)
const ultimo = ref<{ id: number; nome: string; como: 'contado' | 'fora' | 'enviando' } | null>(null)
const carinhas = ref<InstanceType<typeof Roda> | null>(null)
const botao = ref<HTMLButtonElement | null>(null)
const vozEl = ref<HTMLElement | null>(null)
async function mudar(x: ClienteNaConversa, dados: Parameters<typeof conversasApi.cliente>[2]): Promise<ClienteNaConversa | null> {
  erro.value = null
  try {
    const nova = await conversasApi.cliente(c.value!.id, x.id, dados)
    receber(nova)
    return nova.clientes.find((y) => y.id === x.id) ?? null
  } catch (e) {
    erro.value = mensagemDoErro(e)
    if (e instanceof ApiError && e.status === 409) void ler()
    return null
  }
}
async function contei() {
  const x = vez.value
  if (!x || batendo.value) return
  if (canal.value === 'whatsapp' && x.contato?.celular) window.open(conversaNoWhatsApp(x.contato.celular, texto.value), '_blank', 'noopener')
  const pelo_teclado = document.activeElement === botao.value && botao.value?.matches(':focus-visible')
  batendo.value = true
  if (botao.value) carinhas.value?.tocar(botao.value.getBoundingClientRect())
  const [agora] = await Promise.all([mudar(x, { acao: 'contei', canal: canal.value, texto: texto.value.trim() }), new Promise((r) => setTimeout(r, TOQUE_MS))])
  batendo.value = false
  if (!agora || agora.situacao === 'falhou') return
  foco.value = null
  ultimo.value = { id: x.id, nome: nomeDoContato(x), como: agora.situacao === 'enviando' ? 'enviando' : canal.value === 'email' ? 'enviando' : 'contado' }
  if (!pelo_teclado) return
  await nextTick()
  ;(botao.value ?? vozEl.value)?.focus({ preventScroll: true })
}
function pular() {
  if (!vez.value) return
  pulados.value = [...pulados.value.filter((i) => i !== vez.value!.id), vez.value.id]
  foco.value = null
  ultimo.value = null
}
async function deixarDeFora() {
  const x = vez.value
  if (!x) return
  if (await mudar(x, { acao: 'fora' })) ultimo.value = { id: x.id, nome: x.nome, como: 'fora' }
  foco.value = null
}
async function desfazer() {
  const u = ultimo.value
  const x = c.value?.clientes.find((y) => y.id === u?.id)
  if (!x) return
  if (await mudar(x, { acao: 'voltar' })) {
    ultimo.value = null
    foco.value = x.id
  }
}
const contarAssim = (x: ClienteNaConversa) => {
  forcados.value = [...forcados.value, x.id]
  if (!ordem.value.includes(x.id)) ordem.value = [...ordem.value, x.id]
  foco.value = x.id
  window.scrollTo({ top: 0, behavior: 'smooth' })
}
const encerrando = ref(false)
async function encerrar() {
  try {
    receber(await conversasApi.encerrar(c.value!.id))
    encerrando.value = false
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}
const podeDesfazer = computed(() => ultimo.value && ultimo.value.como !== 'enviando')

// ---- em palavras ----
const voz = computed(() => {
  const u = ultimo.value
  if (u) return { contado: `${u.nome} já sabe.`, enviando: `O e-mail para ${u.nome} já vai sair.`, fora: `Certo, ${u.nome} fica de fora.` }[u.como]
  return ''
})
const esperam = computed(() => (c.value?.clientes ?? []).filter((x) => x.situacao === 'espera' && !falta(x)))
const sabem = computed(() => (c.value?.clientes ?? []).filter((x) => x.situacao === 'contado'))
/** O e-mail ainda vai sair, na hora em que a conta manda os e-mails. */
const vaoSaber = computed(() => (c.value?.clientes ?? []).filter((x) => x.situacao === 'enviando'))
const quandoSaem = computed(() => {
  const em = vaoSaber.value.find((x) => x.sai_em)?.sai_em
  return em && c.value ? `${maiuscula(noDia(c.value.hoje, diasAtras(c.value.hoje, em)))}, às ${horaDe(em)}` : 'Saindo agora'
})
const pararam = computed(() => sabem.value.filter((x) => x.depois === 'parou'))
const pendentes = computed(() => naOrdem.value.filter(falta))
const escolhido = ref<number | null>(null)
const quemEspera = computed(() => esperam.value.find((x) => x.id === escolhido.value) ?? esperam.value[0] ?? null)
const rostos = (l: ClienteNaConversa[]) => l.map((x) => ({ id: x.id, nome: x.nome, humor: x.depois === 'comprou' ? 1 : x.depois === 'parou' ? ('dormindo' as const) : humorDe(x), valor: x.por_mes }))
const daTela = (id: number) => `/contatos/empresas/${id}`
const titulo = computed(() => {
  if (!c.value) return ''
  if (!aberta.value) return c.value.frase
  if (pendentes.value.length) return `${plural(pendentes.value.length, 'Falta', 'Faltam')} ${porExtenso(pendentes.value.length)}, quando você quiser.`
  if (esperam.value.length) return esperam.value.length === 1 ? 'Só falta quem ainda não pode ouvir.' : 'Só faltam os que ainda não podem ouvir.'
  return c.value.soma.enviando ? 'Está a caminho de todos.' : 'Todo mundo já sabe.'
})
/** Já terminou: quando foi e a quantos. */
const contada = computed(() => {
  const x = c.value
  return x ? `Você contou ${noDia(x.hoje, diasAtras(x.hoje, x.criada_em))}, a ${quantos(x.soma.contado)}.` : ''
})
const depois = computed(() => (c.value ? depoisDeContar(c.value) : ''))
</script>

<template>
  <div class="c" data-contando :aria-busy="!c && !erro && !naoExiste">
    <div class="c-coluna">
      <Volta para="/contar" :voz="!!(c && vez)">
        <template v-if="c && vez">
          <span ref="vozEl" tabindex="-1" class="outline-none">{{ voz || andamento(c) }}</span>
          {{ ' ' }}<button v-if="podeDesfazer" type="button" class="c-liga" data-desfazer @click="desfazer">Desfazer</button>
        </template>
      </Volta>

      <template v-if="c">
        <Roda v-if="aberta && (vez || roda.length)" ref="carinhas" :itens="roda" :vez="lugar" :fim="!vez" :batendo="batendo" @escolher="escolher" />

        <div v-if="vez" :key="`cliente-${vez.id}`" class="c-chega" data-cena>
          <h1 class="c-t1 nome" data-titulo>{{ vez.nome }}</h1>
          <p v-if="vez.por_mes" class="c-sub">{{ quantoCompra(vez.por_mes, vez.compras === 'parou') }}</p>
          <p v-if="vez.ja_pode" class="c-leg" data-ja-pode>Já pode ouvir a notícia.</p>
          <p v-else-if="cuidado(vez, c.hoje)" class="c-leg">{{ cuidado(vez, c.hoje) }}</p>
          <p v-if="canal === 'ligacao' && vez.contato?.telefone" class="mt-5"><a :href="paraLigar(vez.contato.telefone)" class="fone" data-ligar>{{ formatarTelefone(vez.contato.telefone) }}</a></p>
          <BalaoDeTexto v-model="texto" class="mt-5" :max="1500" :rotulo="canal === 'ligacao' ? 'O que dizer na ligação' : 'A mensagem que vai'" :desabilitado="batendo" />
          <p v-if="erro || vez.erro" role="alert" class="mt-3 font-bold text-erro">{{ erro ?? vez.erro }}</p>
          <p class="combina" data-frase>
            {{ canal === 'ligacao' ? 'Você fala com' : canal === 'email' ? 'Eu mando para' : 'Você manda para' }} {{ nomeDoContato(vez) }}, {{ canal === 'whatsapp' ? 'pelo' : 'por' }} <span class="whitespace-nowrap"><Palavra v-model="canal" rotulo="Por onde contar" :opcoes="canais" :desabilitado="batendo" />.</span>
          </p>
          <div class="acoes">
            <button type="button" class="calmo text-right" :disabled="batendo" data-pular @click="pular">Agora não</button>
            <button ref="botao" type="button" class="c-botao" :aria-disabled="batendo ? 'true' : undefined" data-contei @click="contei">{{ batendo ? 'Certo' : canal === 'ligacao' ? 'Já falei' : canal === 'email' ? 'Mandar' : 'Abrir a conversa' }}</button>
            <button type="button" class="calmo text-left" :disabled="batendo" data-fora @click="deixarDeFora">Não contar</button>
          </div>
        </div>

        <div v-else class="c-chega" data-cena>
          <h1 class="c-t1 nome" data-titulo>{{ titulo }}</h1>
          <p class="c-fala">{{ aberta ? c.frase : contada }}</p>
          <p v-if="aberta && pendentes.length" class="mt-7"><button type="button" class="c-botao" data-continuar @click="foco = pendentes[0]!.id">Continuar</button></p>
          <p v-else-if="aberta && (c.soma.enviando || c.soma.contado) && andamento(c) && !depois" class="c-leg">{{ andamento(c) }}</p>
          <p v-if="erro" role="alert" class="mt-3 font-bold text-erro">{{ erro }}</p>
        </div>

        <!-- no que deu -->
        <section v-if="depois && !vez" class="parte" aria-label="Depois da notícia" data-depois>
          <p v-if="c.depois?.a_mais" class="c-t1" data-ganho>{{ reais(c.depois.a_mais) }} a mais por mês</p>
          <p class="c-fala" :class="{ '!mt-1': c.depois?.a_mais }">{{ depois }}</p>
          <template v-if="pararam.length">
            <Rostos class="mt-6" laranja :rostos="rostos(pararam)" :leva="daTela" rotulo="Quem não voltou a comprar" />
            <p class="c-leg">{{ pararam.length === 1 ? `${pararam[0]!.nome} não comprou mais. Vale um toque.` : 'Estes não compraram mais. Vale um toque.' }}</p>
          </template>
        </section>

        <!-- quem ainda não pode ouvir -->
        <section v-if="aberta && quemEspera" class="parte" aria-labelledby="ainda-nao" data-esperam>
          <h2 id="ainda-nao" class="c-t2">Ainda não</h2>
          <Rostos :model-value="quemEspera.id" class="mt-5" laranja :rostos="rostos(esperam)" rotulo="Quem ainda não pode ouvir" @update:model-value="(id) => (escolhido = id)" />
          <p class="c-fala !mt-5">{{ porqueEsperar(quemEspera, quemEspera.contato ? nomeDoContato(quemEspera) : '', c.hoje) }}</p>
          <p class="c-leg">Quando der, {{ quemEspera.nome }} aparece aqui em cima.</p>
          <p class="mt-3 flex flex-wrap justify-center gap-x-7"><RouterLink :to="daTela(quemEspera.id)" class="c-liga inline-flex min-h-11 items-center" data-ver-cliente>Ver o cliente</RouterLink><button v-if="quemEspera.contato" type="button" class="calmo" data-contar-assim @click="contarAssim(quemEspera)">Contar assim mesmo</button></p>
        </section>

        <section v-if="vaoSaber.length" class="parte" aria-labelledby="vao-saber" data-vao-saber>
          <h2 id="vao-saber" class="c-t2">{{ quandoSaem }}</h2>
          <p class="c-sub">{{ vaoSaber.length === 1 ? 'Este recebe o e-mail.' : 'Estes recebem o e-mail.' }}</p>
          <Rostos class="mt-5" :rostos="rostos(vaoSaber)" :leva="daTela" rotulo="Quem recebe o e-mail" :menor="18" :maior="28" />
        </section>
        <section v-if="sabem.length" class="parte" aria-labelledby="ja-sabem" data-sabem>
          <h2 id="ja-sabem" class="c-t2">{{ sabem.length === 1 ? 'Já sabe' : 'Já sabem' }}</h2>
          <Rostos class="mt-5" :rostos="rostos(sabem)" :leva="daTela" rotulo="Quem já sabe" :menor="18" :maior="28" />
        </section>

        <p v-if="!vez" class="rodape">
          <RouterLink to="/contar">Contar outra coisa</RouterLink>
          <template v-if="aberta">
            <button v-if="!encerrando" type="button" data-encerrar @click="encerrando = true">Terminar esta</button>
            <button v-else type="button" class="!text-[var(--tinta)]" data-encerrar-sim @click="encerrar">{{ c.soma.enviando ? 'Terminar e não mandar o que falta' : 'Terminar mesmo' }}</button>
          </template>
        </p>
      </template>
      <p v-else-if="naoExiste" class="c-t1 pt-16" data-titulo>Não achei essa conversa.</p>
      <p v-else-if="erro" role="alert" class="c-fala pt-16">{{ erro }} <button type="button" class="c-liga" @click="ler">Tentar de novo</button></p>
      <Esperando v-else />
    </div>
  </div>
</template>

<style scoped>
.nome { margin-top: 20px; }
.fone { font-size: 24px; line-height: 32px; font-weight: 700; letter-spacing: -0.025em; }
.fone:hover { text-decoration: underline; text-decoration-thickness: 2px; text-underline-offset: 5px; }
.combina { margin-top: 12px; color: var(--sombra); text-wrap: balance; }
.parte { padding-top: 64px; }
.acoes { position: sticky; bottom: calc(var(--abas) - 1px); z-index: 5; display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 26px; margin-top: calc(clamp(14px, 2.4vh, 26px) - 12px); padding: 12px 0; background: var(--fundo); }
.calmo { min-height: 44px; font-weight: 600; color: var(--sombra); transition: color 0.2s; }
.calmo:hover { color: var(--tinta); }
.rodape { display: flex; flex-wrap: wrap; justify-content: center; gap: 0 28px; margin-top: 72px; font-size: 14.5px; font-weight: 600; color: var(--sombra); }
.rodape > * { display: inline-flex; align-items: center; min-height: 44px; transition: color 0.2s; }
.rodape > :hover { color: var(--tinta); }
@media (max-width: 719.98px) {
  .acoes { gap: 10px; font-size: 14.5px; white-space: nowrap; }
  .acoes .c-botao { height: 56px; padding: 0 20px; font-size: 18px; }
}
</style>
