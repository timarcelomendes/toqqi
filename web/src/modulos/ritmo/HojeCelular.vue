<script setup lang="ts">
// Hoje no celular: um toque por vez. O tempo desce: em cima, o que aconteceu com o cliente; embaixo, o que vai acontecer; a
// linha dele corre em pé, à direita, e o botão laranja fica na altura do polegar. Arrastar para o lado é "Agora não".
import { computed, onMounted, ref } from 'vue'
import { mensagemDoErro, type AceitarDecisao, type ClienteRitmo, type MotivoRecusa } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import AcaoToque from './AcaoToque.vue'
import AvisoToque from './AvisoToque.vue'
import BocaNota from './BocaNota.vue'
import MenuCelular from './MenuCelular.vue'
import { daquiA, letraDaFala, nomeDe, paraAbrir, plural, porque, quemE, recado, tituloDeHoje, type QuemFala } from './frases'
import { faltas, notaDeZeroADez, proximas, tamanho, veioMenor } from './tempo'
import { usarRitmo } from './usarRitmo'
import { usarAltura } from './usarTela'

const sessao = useSessaoStore()
const r = usarRitmo()
const { carteira, hoje, fila, vez, vistos, adiados, dados, equipe, pronto, erro, batendo, ultimo, podeDesfazer } = r
onMounted(() => {
  document.title = 'Hoje · Toqqi'
  void r.carregar()
})

const altura = typeof window === 'undefined' ? 844 : window.innerHeight
const { altura: altCliente, medir: medirCliente } = usarAltura()
const { altura: altFala, medir: medirFala } = usarAltura()
/** A costura fica na altura do polegar; em tela pequena, com nome ou fala compridos, desce o que for preciso. */
const conteudoPx = computed(() => (vez.value ? 82 + altCliente.value + 8 + altFala.value + 26 : 0))
const costuraPx = computed(() => Math.max(392, altura - 418, conteudoPx.value))
const altAcao = ref(0)
const fala = computed(() => (vez.value ? porque(vez.value, hoje.value) : null))
const letra = computed(() => {
  const n = fala.value?.texto.length ?? 0
  return n <= 90 ? { fonte: 19, linha: 26, linhas: 6 } : { fonte: letraDaFala(fala.value!.texto).fonte > 20 ? 17 : 16, linha: 23, linhas: 7 }
})
const conta = computed(() => {
  const jaFoi = vistos.value.length + adiados.value.length
  return vez.value ? `${jaFoi + 1} de ${jaFoi + fila.value.length}` : ''
})

// ---- a linha em pé: o cliente da vez e, na beirada, o próximo ----
const PX_DIA = 4.9
const VAO = 76
const CORAL = 'var(--coral)'
interface Ponto { chave: string; y: number; d: number; fundo: string; borda: string; op: number; nota?: number }
function fio(c: ClienteRitmo): Ponto[] {
  const cabem = (costuraPx.value - VAO - 76) / PX_DIA
  const normal = c.por_compra ?? 0
  const cheia = Math.min(24, Math.max(6, (c.passo ?? 7) * PX_DIA * 0.95))
  const some = (dia: number) => Math.max(0, Math.min(1, 1 - (dia - cabem * 0.68) / (cabem * 0.32)))
  const pontos: Ponto[] = []
  for (const [dia, valor] of c.compras) {
    if (dia > cabem) break
    if (veioMenor(c, dia, valor)) pontos.push({ chave: `m${dia}`, y: -VAO - dia * PX_DIA, d: tamanho(normal, normal, cheia) + 6, fundo: 'transparent', borda: `2px solid ${CORAL}`, op: some(dia) })
    pontos.push({ chave: `c${dia}`, y: -VAO - dia * PX_DIA, d: tamanho(valor, normal, cheia, 6), fundo: 'var(--luz)', borda: '0', op: some(dia) })
  }
  for (const f of faltas(c, Math.ceil((cheia + 4) / PX_DIA))) if (f.agora && f.dia <= cabem) pontos.push({ chave: `f${f.dia}`, y: -VAO - f.dia * PX_DIA, d: cheia + 3, fundo: 'transparent', borda: `2px solid ${CORAL}`, op: some(f.dia) })
  // sem compras, a linha é o que ele disse, no espaço que houver
  if (!c.compras.length) {
    const px = Math.min(PX_DIA, (costuraPx.value - VAO - 90) / Math.max(1, ...c.respostas.map(([dia]) => dia)))
    c.respostas.forEach(([dia, nota, tipo], k) => pontos.push({ chave: `r${dia}.${k}`, y: -VAO - dia * px, d: 34, fundo: 'transparent', borda: '0', op: k ? 0.7 : 1, nota: notaDeZeroADez(nota, tipo) }))
  }
  // embaixo da costura, só os que ficam ao lado da frase
  proximas(c, 3).forEach((dia, k) => {
    const y = VAO - dia * PX_DIA
    if (y <= 120) pontos.push({ chave: `p${k}`, y, d: cheia, fundo: 'transparent', borda: '2.5px solid var(--tinta)', op: 1 - k * 0.4 })
  })
  return pontos
}
const fios = computed(() => {
  const ordem = vez.value ? [vez.value, ...fila.value.filter((d) => d.id !== vez.value!.id)] : []
  return ordem.slice(0, 3).map((d, k) => ({ chave: d.id, pontos: fio(r.linhaDe(d)), x: 74 - k * 66, op: [1, 0.6, 0][k]! }))
})
const cliente = computed(() => (vez.value ? r.linhaDe(vez.value) : null))
const abreCliente = computed(() => !!cliente.value && cliente.value.id > 0 && sessao.pode('contatos.ver'))

// ---- dar, adiar, recusar ----
const quemDoUltimo = ref<QuemFala>({ nome: '', eu: false })
async function dar(corpo: AceitarDecisao, quem: QuemFala) {
  if (!vez.value) return
  quemDoUltimo.value = quem
  await r.dar(vez.value, corpo)
}
async function recusar(motivo: MotivoRecusa) {
  if (vez.value) await r.recusar(vez.value, motivo)
}
async function desfazer() {
  try {
    await r.desfazer()
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
    ultimo.value = null
  }
}
const aviso = computed(() => {
  const u = ultimo.value
  if (!u) return null
  const abrir = paraAbrir(u.decisao, quemDoUltimo.value, hoje.value)
  if (!podeDesfazer.value && u.tipo !== 'falhou') return null
  return { texto: u.tipo === 'adiado' ? `${nomeDe(u.decisao)} fica para amanhã.` : recado(u.decisao, quemDoUltimo.value, hoje.value), abrir }
})

let pego: { x: number; y: number } | null = null
function desce(e: PointerEvent) {
  pego = (e.target as HTMLElement).closest('textarea, input, select, button, a') ? null : { x: e.clientX, y: e.clientY }
}
function sobe(e: PointerEvent) {
  if (!pego || !vez.value || batendo.value !== null) return
  const dx = e.clientX - pego.x
  if (dx < -70 && Math.abs(e.clientY - pego.y) < 60) r.adiar(vez.value)
  pego = null
}

// ---- quando acaba ----
const calmos = computed(() => (carteira.value?.clientes ?? []).filter((c) => !vistos.value.some((d) => d.empresa?.id === c.id) && !adiados.value.some((d) => d.empresa?.id === c.id)))
const noRitmo = computed(() => calmos.value.filter((c) => c.situacao === 'no_ritmo' || c.situacao === 'voltou').length)
const fim = computed(() => (pronto.value && !vez.value ? tituloDeHoje({ fila: 0, valor: 0, dados: dados.value.length, adiados: adiados.value.length, calmos: noRitmo.value, semNada: !carteira.value?.total && !vistos.value.length && sessao.pode('contatos.ver') }) : null))
const vem = computed(() => calmos.value.filter((c) => c.proxima).sort((a, b) => a.proxima! - b.proxima! || (b.por_compra ?? 0) - (a.por_compra ?? 0)).slice(0, 12))
const fora = computed(() => calmos.value.filter((c) => c.situacao === 'parou' || c.situacao === 'caiu'))
</script>

<template>
  <div
    class="palco"
    :style="{ '--s': vez || !pronto ? `max(392px, 100svh - 418px, ${conteudoPx}px)` : '46svh', minHeight: vez ? `max(100svh, calc(var(--s) + ${altAcao + 92}px))` : '100svh', touchAction: 'pan-y' }"
    data-hoje-celular
    @pointerdown="desce"
    @pointerup="sobe"
  >
    <div class="anda anoitece-descendo absolute inset-x-0 top-0 -z-10 h-[var(--s)] bg-[var(--noite)]" aria-hidden="true" />
    <MenuCelular noite :canto="conta" />

    <template v-if="vez && cliente && fala">
      <div v-for="f in fios" :key="f.chave" class="anda pointer-events-none absolute left-0 top-[var(--s)] size-0" aria-hidden="true" :style="{ transform: `translateX(calc(100cqw - ${f.x}px))`, opacity: f.op }">
        <i v-for="p in f.pontos" :key="p.chave" class="anda surge absolute box-border grid place-items-center rounded-full" :style="{ left: `${-p.d / 2}px`, top: `${p.y - p.d / 2}px`, width: `${p.d}px`, height: `${p.d}px`, background: p.fundo, border: p.borda, opacity: p.op }"><BocaNota v-if="p.nota !== undefined" :nota="p.nota" :largura="34" :traco="4" /></i>
      </div>
      <div :ref="medirCliente" class="absolute left-6 top-[82px] w-[calc(100cqw-156px)] text-[var(--luz)]">
        <h1 class="line-clamp-3 font-bold tracking-[-0.03em]" :class="cliente.nome.length > 32 ? 'text-[22px] leading-[26px]' : 'text-[28px] leading-8'" data-titulo>{{ cliente.nome }}</h1>
        <p v-for="t in quemE(cliente)" :key="t" class="text-[15px] leading-[22px] text-[var(--lua)] first-of-type:mt-2">{{ t }}</p>
        <RouterLink v-if="abreCliente" :to="`/contatos/empresas/${cliente.id}`" class="palavra na-noite inline-flex min-h-11 items-center text-[15px] decoration-2">Ver seis meses</RouterLink>
      </div>
      <figure :ref="medirFala" :key="vez.id" class="chega absolute left-6 w-[calc(100cqw-156px)] text-[var(--luz)] bottom-[calc(100%-var(--s)+26px)]" data-fala>
        <blockquote class="fala tracking-[-0.01em]" :style="{ fontSize: `${letra.fonte}px`, lineHeight: `${letra.linha}px`, WebkitLineClamp: letra.linhas }">{{ fala.texto }}</blockquote>
        <figcaption class="mt-2.5 flex items-center gap-2.5 text-[13.5px] leading-[19px] text-[var(--lua)]"><BocaNota v-if="fala.nota !== null" :nota="fala.nota" :largura="32" :traco="4" />{{ fala.quem }}</figcaption>
      </figure>
      <AcaoToque :key="`a${vez.id}`" celular :toque="vez" :equipe="equipe" :batendo="batendo !== null" :dar-toque="dar" :recusar-toque="recusar" @adiar="r.adiar(vez)" @altura="(px: number) => (altAcao = px)" />
    </template>

    <template v-else-if="fim">
      <h1 class="text-[34px] font-semibold leading-[38px] tracking-[-0.04em]" data-titulo>
        <span class="absolute inset-x-6 bottom-[calc(100%-var(--s)+22px)] text-[var(--luz)]"><span class="block">{{ fim.antes }}</span><span class="mt-3 block text-base font-medium leading-6 tracking-normal text-[var(--lua)]">{{ fim.fato }}</span></span>
        <span class="block px-6 pt-[calc(var(--s)+22px)]">{{ fim.depois }}<span class="mt-3 block text-base font-medium leading-6 tracking-normal text-[var(--sombra)]">{{ fim.recado }}</span></span>
      </h1>
      <div class="px-6 pb-32 pt-5">
        <p v-for="d in adiados" :key="d.id" class="flex min-h-11 items-center justify-between gap-4 text-base">
          <span class="truncate font-semibold">{{ nomeDe(d) }}</span><button type="button" class="palavra min-h-11 shrink-0 text-[15px] decoration-2" @click="r.abrir(d.id)">Ver agora</button>
        </p>
        <template v-for="[rotulo, lista] in [[`${fora.length} fora do ritmo`, fora], [plural(vem.length, 'Próxima compra esperada', 'Próximas compras esperadas'), vem]] as const" :key="rotulo">
          <section v-if="lista.length" class="mt-6">
            <h2 class="mb-1 text-[15px] text-[var(--sombra)]">{{ rotulo }}</h2>
            <RouterLink v-for="c in lista" :key="c.id" :to="`/contatos/empresas/${c.id}`" class="flex min-h-12 items-center gap-4 text-base">
              <span class="grid w-7 shrink-0 place-items-center"><i aria-hidden="true" class="box-border rounded-full border-2" :class="c.proxima ? 'border-[var(--tinta)]' : 'border-[var(--coral)]'" :style="{ width: `${tamanho(c.por_compra ?? 0, vem[0] ? Math.max(...vem.map((x) => x.por_compra ?? 0)) : 1, 26, 9)}px`, aspectRatio: '1' }" /></span>
              <span class="min-w-0 flex-1 truncate font-semibold">{{ c.nome }}</span>
              <span class="shrink-0 text-[15px] text-[var(--sombra)]">{{ c.proxima ? daquiA(hoje, c.proxima) : c.situacao === 'parou' ? `há ${c.compras[0]?.[0] ?? 0} dias` : 'compra menos' }}</span>
            </RouterLink>
          </section>
        </template>
        <p v-if="!carteira?.total && sessao.admin" class="mt-4 flex flex-col items-start text-lg">
          <RouterLink to="/integracoes" class="palavra flex min-h-12 items-center">Ligar as minhas vendas</RouterLink>
          <RouterLink to="/contatos/importar" class="palavra flex min-h-12 items-center">Trazer uma planilha</RouterLink>
        </p>
      </div>
    </template>

    <p v-else-if="erro" role="alert" class="absolute inset-x-6 top-[calc(var(--s)+24px)] text-lg">{{ erro }} <button type="button" class="palavra min-h-11" @click="r.carregar()">Tentar de novo</button></p>

    <AvisoToque v-if="aviso" :key="ultimo?.decisao.id" :texto="aviso.texto" :abrir="aviso.abrir" :pode-desfazer="podeDesfazer" @desfazer="desfazer" />
  </div>
</template>

<style scoped>
.fala { display: -webkit-box; -webkit-box-orient: vertical; overflow: hidden; }
</style>
