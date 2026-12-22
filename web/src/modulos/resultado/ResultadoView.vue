<script setup lang="ts">
// 0038: "Resultado", a última etapa do ciclo: quanto os clientes que voltaram a comprar depois da conversa valem por mês,
// mês a mês, quem são, e com conversa × sem conversa. Sem resultado ainda, diz o que falta para começar a contar.
import { computed, onMounted, ref } from 'vue'
import { decisoesApi, mensagemDoErro, type ResultadoToqqi } from '@/api'
import { formatarData } from '@/utils/datas'
import { moedaCurta, moedaInteira, plural } from '@/utils/formatos'
import { useSessaoStore } from '@/stores/sessao'
import { mesCurto, mesInteiro } from '@/modulos/decisoes/foco'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import Carregando from '@/components/ui/Carregando.vue'

const sessao = useSessaoStore()
const r = ref<ResultadoToqqi | null>(null)
const erro = ref<string | null>(null)
async function carregar() {
  erro.value = null
  try {
    r.value = await decisoesApi.resultado()
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}
onMounted(carregar)

const barras = computed(() => {
  const l = r.value?.por_mes ?? []
  const topo = Math.max(...l.map((m) => m.valor), 1)
  return l.map((m, i) => ({ ...m, altura: (100 * m.valor) / topo, ultimo: i === l.length - 1 }))
})
const vezes = computed(() => (r.value?.plano_mensal && r.value.valor ? Math.floor(r.value.valor / r.value.plano_mensal) : 0))
const lados = computed(() => {
  const c = r.value?.comparacao
  if (!c) return []
  const lado = (rotulo: string, x: { total: number; voltaram: number }, foco: boolean) => ({ rotulo, ...x, pct: Math.round((100 * x.voltaram) / x.total), foco })
  return [lado('Com conversa', c.com, true), lado('Sem conversa', c.sem, false)]
})
</script>

<template>
  <div class="flex flex-col gap-9" data-resultado-toqqi>
    <Alerta v-if="erro" tom="erro">{{ erro }} <button type="button" class="link" @click="carregar">Tentar de novo</button></Alerta>
    <Carregando v-else-if="!r" rotulo="Carregando o resultado" />

    <section v-else-if="!r.clientes" class="flex max-w-2xl flex-col gap-4 py-4" data-sem-resultado>
      <h1 class="text-balance text-3xl font-extrabold tracking-tight text-texto sm:text-4xl">{{ r.medindo ? 'Ainda estou medindo.' : 'O resultado aparece aqui, em reais.' }}</h1>
      <p class="text-lg leading-relaxed text-texto-suave">
        <template v-if="!r.tem_notas">Para saber quem voltou a comprar, preciso ler as notas fiscais do seu sistema. Conecte o Bling ou o Omie.</template>
        <template v-else-if="r.medindo">Acompanho as compras de {{ plural(r.medindo, 'cliente', 'clientes') }} por 60 dias depois da conversa. Quando um voltar, ele aparece aqui.</template>
        <template v-else>Quando você aceita uma decisão, eu acompanho as compras daquele cliente por 60 dias. Quando ele volta, o valor entra na conta.</template>
      </p>
      <div>
        <Botao v-if="!r.tem_notas && sessao.admin" para="/integracoes" tamanho="lg">Conectar meu sistema</Botao>
        <Botao v-else para="/inicio" tamanho="lg">{{ r.pendentes ? 'Ver as decisões de hoje' : 'Voltar para Agir' }}</Botao>
      </div>
    </section>

    <template v-else>
      <header class="flex flex-col gap-3">
        <h1 class="flex flex-wrap items-baseline gap-x-3"><strong class="text-5xl font-extrabold leading-none tracking-tight tabular-nums text-texto sm:text-6xl" data-valor>{{ moedaInteira(r.valor) }}</strong><span class="text-lg font-medium text-texto-suave">por mês</span></h1>
        <p class="max-w-2xl text-lg leading-relaxed text-texto-suave">
          É quanto {{ r.clientes === 1 ? 'vale o cliente que comprou' : `valem os ${r.clientes} clientes que compraram` }} de novo depois da conversa que você aceitou, nos últimos 12 meses.<template v-if="vezes > 1"> São {{ vezes }} vezes a mensalidade do Toqqi.</template>
        </p>
      </header>

      <div class="grid gap-10 lg:grid-cols-2">
        <figure class="flex flex-col gap-3">
          <figcaption class="font-bold text-texto">Mês a mês</figcaption>
          <div role="img" :aria-label="barras.map((b) => `${mesInteiro(b.mes)}: ${moedaCurta(b.valor)}`).join('; ')">
            <div class="flex h-48 items-end gap-3 border-b border-borda-forte pt-6">
              <div v-for="b in barras" :key="b.mes" class="flex h-full flex-1 flex-col items-center justify-end gap-1">
                <span class="whitespace-nowrap text-xs tabular-nums" :class="b.ultimo ? 'font-bold text-texto' : 'text-texto-suave'">{{ b.valor ? moedaCurta(b.valor).replace('R$\u00a0', '') : '0' }}</span>
                <div class="w-full max-w-14 rounded-t" :class="b.ultimo ? 'bg-marca-forte' : 'bg-borda-forte'" :style="{ height: `${b.altura * 0.85}%` }" />
              </div>
            </div>
            <div class="mt-1.5 flex gap-3" aria-hidden="true"><span v-for="b in barras" :key="b.mes" class="flex-1 text-center text-xs" :class="b.ultimo ? 'font-bold text-texto' : 'text-texto-suave'">{{ mesCurto(b.mes) }}</span></div>
          </div>
          <p class="text-sm text-texto-suave">Em reais por mês, somando quem já tinha voltado até o fim de cada mês.</p>
        </figure>

        <section class="flex flex-col gap-3" data-comparacao>
          <h2 class="font-bold text-texto">A conversa faz diferença?</h2>
          <template v-if="lados.length">
            <div v-for="l in lados" :key="l.rotulo" class="flex flex-col gap-1.5">
              <p class="flex justify-between text-sm"><span class="text-texto">{{ l.rotulo }}</span><span class="tabular-nums text-texto-suave"><strong class="text-texto">{{ l.voltaram }} de {{ l.total }}</strong> compraram de novo</span></p>
              <div class="h-5 rounded-r bg-superficie-2"><div class="h-full rounded-r" :class="l.foco ? 'bg-marca-forte' : 'bg-borda-forte'" :style="{ width: `${l.pct}%` }" /></div>
            </div>
            <p class="text-sm text-texto-suave">Compra nos 60 dias seguintes. “Sem conversa” são as decisões recusadas ou que passaram do prazo. São grupos diferentes, então leia como sinal, não como prova.</p>
          </template>
          <p v-else class="leading-relaxed text-texto-suave">Ainda não dá para dizer. Comparo quando houver pelo menos 5 clientes de cada lado com 60 dias de compras medidas.</p>
          <p v-if="r.medindo" class="border-t border-borda pt-3 text-sm text-texto-suave">{{ plural(r.medindo, 'conversa', 'conversas') }} em medição agora.</p>
        </section>
      </div>

      <section class="flex flex-col gap-3">
        <h2 class="text-lg font-bold text-texto">Quem comprou de novo</h2>
        <div class="overflow-x-auto">
          <table class="w-full min-w-[34rem] text-left text-sm" data-quem-voltou>
            <thead class="border-b border-borda-forte text-texto-suave"><tr><th scope="col" class="py-2 pr-4 font-semibold">Cliente</th><th scope="col" class="py-2 pr-4 font-semibold">A conversa</th><th scope="col" class="py-2 pr-4 font-semibold">Comprou de novo</th><th scope="col" class="py-2 text-right font-semibold">Por mês</th></tr></thead>
            <tbody>
              <tr v-for="v in r.voltaram" :key="v.decisao_id" class="border-b border-borda">
                <th scope="row" class="py-3 pr-4 font-semibold text-texto"><RouterLink v-if="sessao.pode('contatos.ver')" :to="`/contatos/empresas/${v.empresa.id}`" class="hover:underline">{{ v.empresa.nome }}</RouterLink><template v-else>{{ v.empresa.nome }}</template></th>
                <td class="py-3 pr-4 text-texto-suave">{{ formatarData(v.conversa_em) }}</td>
                <td class="py-3 pr-4 text-texto-suave">{{ formatarData(v.voltou_em) }}</td>
                <td class="py-3 text-right font-semibold tabular-nums text-texto">{{ moedaInteira(v.valor) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
    <RouterLink v-if="r" to="/decisoes?aba=boletim" class="link self-start text-sm" data-ver-boletim>Ver o boletim das decisões</RouterLink>
  </div>
</template>
