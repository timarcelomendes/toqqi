<script setup lang="ts">
// O que voltou: quanto compram, por mês, os clientes que voltaram depois de um toque, quem são e a comparação com quem ficou
// sem toque.
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { decisoesApi, mensagemDoErro, type ResultadoToqqi } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import Cara from './Cara.vue'
import Esperando from './Esperando.vue'
import MaisDetalhes from './MaisDetalhes.vue'
import { mil, plural, porExtenso, reais } from './frases'

const sessao = useSessaoStore()
const r = ref<ResultadoToqqi | null>(null)
const erro = ref<string | null>(null)
async function ler() {
  erro.value = null
  try {
    r.value = await decisoesApi.resultado()
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}
onMounted(ler)

const CABEM = 12
const todos = ref(false)
const quem = computed(() => {
  const l = [...(r.value?.voltaram ?? [])].sort((a, b) => b.valor - a.valor)
  const max = Math.max(...l.map((v) => v.valor), 1)
  const min = Math.min(...l.map((v) => v.valor), max)
  return (todos.value ? l : l.slice(0, CABEM)).map((v) => ({ ...v, lado: max === min ? 70 : 58 + 26 * ((v.valor - min) / (max - min)) }))
})
/** Uma carinha por cliente; com muitos, dez carinhas na mesma proporção. */
const lados = computed(() => {
  const c = r.value?.comparacao
  if (!c) return []
  const lado = (rotulo: string, x: { total: number; voltaram: number }) => {
    const n = Math.min(10, x.total)
    const bem = x.total > 10 ? Math.round((10 * x.voltaram) / x.total) : x.voltaram
    return { rotulo, frase: `${porExtenso(x.voltaram)} de ${porExtenso(x.total)} ${plural(x.voltaram, 'voltou', 'voltaram')}`, caras: Array.from({ length: n }, (_, i) => i < bem) }
  }
  return [lado('Com um toque', c.com), lado('Sem toque', c.sem)]
})
</script>

<template>
  <div class="c pt-11" data-voltaram>
    <div v-if="r && !r.clientes" class="c-coluna">
      <Cara class="mx-auto mb-6" :humor="0.5" :lado="104" :semente="3" />
      <h1 class="c-t1" data-titulo>{{ r.medindo ? 'Ainda estou medindo.' : 'Quem voltar aparece aqui.' }}</h1>
      <p class="c-fala">
        <template v-if="!r.tem_notas">Para saber quem voltou a comprar, preciso ler as suas notas fiscais.</template>
        <template v-else-if="r.medindo">Acompanho as compras de {{ porExtenso(r.medindo) }} {{ plural(r.medindo, 'cliente', 'clientes') }} por 60 dias depois do toque.</template>
        <template v-else>Depois de cada toque, eu acompanho as compras do cliente por 60 dias.</template>
      </p>
      <p class="mt-7"><RouterLink v-if="!r.tem_notas && sessao.admin" to="/integracoes" class="c-botao c-leve">Ligar as minhas vendas</RouterLink><RouterLink v-else to="/inicio" class="c-botao c-leve">Ver quem pede um toque</RouterLink></p>
    </div>

    <div v-else-if="r" class="largo">
      <h1 class="grande" data-valor>{{ mil(r.valor) }} por mês</h1>
      <p class="c-fala !mt-3.5">{{ r.clientes === 1 ? 'é o que compra o cliente que voltou depois de um toque.' : `é o que compram os ${porExtenso(r.clientes)} clientes que voltaram depois de um toque.` }}</p>
      <ul class="fila" data-quem-voltou>
        <li v-for="v in quem" :key="v.decisao_id">
          <component :is="sessao.pode('contatos.ver') ? RouterLink : 'div'" v-bind="sessao.pode('contatos.ver') ? { to: `/contatos/empresas/${v.empresa.id}` } : {}" class="um">
            <Cara :humor="1" laranja :lado="v.lado" :semente="v.empresa.id" />
            <span class="nome">{{ v.empresa.nome }}</span>
            <span class="c-leg !mt-0.5">{{ reais(v.valor) }}</span>
          </component>
        </li>
      </ul>
      <button v-if="quem.length < r.voltaram.length" type="button" class="c-liga mt-8 min-h-11" @click="todos = true">Ver os {{ r.voltaram.length }}</button>
      <div v-if="lados.length" class="mt-20 flex flex-wrap justify-center gap-x-[88px] gap-y-12" data-comparacao>
        <div v-for="g in lados" :key="g.rotulo">
          <div class="flex justify-center gap-2"><Cara v-for="(bem, i) in g.caras" :key="i" :humor="bem ? 1 : 'dormindo'" :lado="g.caras.length > 7 ? 32 : 48" :semente="i + 2" /></div>
          <p class="mt-4 text-lg font-bold leading-[26px] tracking-[-0.015em]">{{ g.rotulo }}</p>
          <p class="c-leg !mt-0.5">{{ g.frase }}</p>
        </div>
      </div>
    </div>
    <Esperando v-else-if="!erro" />
    <p v-else role="alert" class="c-coluna c-fala">{{ erro }} <button type="button" class="c-liga" @click="ler">Tentar de novo</button></p>
    <MaisDetalhes v-if="r" lugar="resultado" class="!mt-14" />
  </div>
</template>

<style scoped>
.largo { width: min(100% - 40px, 760px); margin-inline: auto; text-align: center; }
.grande { font-size: clamp(40px, 7vw, 64px); line-height: 1.1; font-weight: 700; letter-spacing: -0.05em; text-wrap: balance; }
.fila { display: flex; flex-wrap: wrap; justify-content: center; align-items: flex-end; gap: 28px 24px; margin-top: 48px; }
.um { display: flex; flex-direction: column; align-items: center; width: 98px; border-radius: 24px; }
.um .rosto { transition: transform 0.25s var(--anda); }
a.um:hover .rosto { transform: scale(1.06); }
.nome { min-height: 38px; margin-top: 10px; font-size: 14.5px; line-height: 19px; font-weight: 700; overflow-wrap: anywhere; }
@media (max-width: 719.98px) { .fila { gap: 28px 14px; } }
</style>
