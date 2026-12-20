<script setup lang="ts">
// Boletim do decisor (0036): nos últimos 90 dias, quantas decisões o Toqqi tomou, quantas foram aceitas (com ajuste ou
// pelo aceite permanente), recusadas (por motivo) e expiradas, o tempo até decidir e o resultado em reais.
import { computed, onMounted, ref } from 'vue'
import { decisoesApi, mensagemDoErro, type BoletimDecisoes } from '@/api'
import { formatarData } from '@/utils/datas'
import { formatarMoeda, formatarNumero, plural } from '@/utils/formatos'
import Alerta from '@/components/ui/Alerta.vue'
import Carregando from '@/components/ui/Carregando.vue'

const boletim = ref<BoletimDecisoes | null>(null)
const erro = ref<string | null>(null)
const carregando = ref(true)

onMounted(async () => {
  try {
    boletim.value = await decisoesApi.boletim()
  } catch (e) {
    erro.value = mensagemDoErro(e)
  } finally {
    carregando.value = false
  }
})

const decididas = computed(() => (boletim.value ? boletim.value.aceitas + boletim.value.recusadas : 0))
const pctAceitas = computed(() => (decididas.value ? Math.round((100 * boletim.value!.aceitas) / decididas.value) : null))
const motivos = computed(() =>
  boletim.value
    ? Object.entries(boletim.value.motivos)
        .filter(([, n]) => (n ?? 0) > 0)
        .sort((a, b) => (b[1] ?? 0) - (a[1] ?? 0))
        .map(([m, n]) => ({ rotulo: boletim.value!.motivos_rotulos[m as keyof BoletimDecisoes['motivos_rotulos']] ?? m, n: n ?? 0 }))
    : [],
)
const horas = computed(() => {
  const h = boletim.value?.horas_ate_decidir
  if (h === null || h === undefined) return null
  return h < 1 ? 'menos de 1 hora' : h < 48 ? `${Math.round(h)} ${Math.round(h) === 1 ? 'hora' : 'horas'}` : `${Math.round(h / 24)} dias`
})
</script>

<template>
  <Carregando v-if="carregando" rotulo="Carregando o boletim…" />
  <Alerta v-else-if="erro" tom="erro">{{ erro }}</Alerta>
  <div v-else-if="boletim" class="flex flex-col gap-5" data-boletim>
    <p class="text-sm text-texto-suave">De {{ formatarData(boletim.de) }} a {{ formatarData(boletim.ate) }}.</p>
    <p v-if="!boletim.total" class="rounded-xl bg-superficie-2 p-4 text-sm text-texto-suave">
      Nenhuma decisão no período ainda. Quando chegar uma nota baixa, o Toqqi decide o que fazer e mostra aqui.
    </p>
    <template v-else>
      <section class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Decisões no período">
        <div class="rounded-cartao border border-borda bg-superficie p-4" data-tile="total">
          <p class="text-sm text-texto-suave">Decisões tomadas</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-texto">{{ formatarNumero(boletim.total) }}</p>
          <p class="text-xs text-texto-fraco">{{ boletim.pendentes ? `${plural(boletim.pendentes, 'esperando', 'esperando')} aceite` : 'nenhuma esperando' }}</p>
        </div>
        <div class="rounded-cartao border border-borda bg-superficie p-4" data-tile="aceitas">
          <p class="text-sm text-texto-suave">Aceitas</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-texto">
            {{ formatarNumero(boletim.aceitas) }}<span v-if="pctAceitas !== null" class="ml-1 text-sm font-semibold text-texto-suave">{{ pctAceitas }}%</span>
          </p>
          <p class="text-xs text-texto-fraco">
            {{ plural(boletim.ajustadas, 'com ajuste', 'com ajuste') }}<template v-if="boletim.aceitas_permanente"> · {{ boletim.aceitas_permanente }} pelo aceite permanente</template>
          </p>
        </div>
        <div class="rounded-cartao border border-borda bg-superficie p-4" data-tile="recusadas">
          <p class="text-sm text-texto-suave">Recusadas</p>
          <p class="mt-1 text-2xl font-bold tabular-nums text-texto">{{ formatarNumero(boletim.recusadas) }}</p>
          <p class="text-xs text-texto-fraco">{{ plural(boletim.expiradas, 'expirou sem decisão', 'expiraram sem decisão') }}</p>
        </div>
        <div class="rounded-cartao border border-borda bg-superficie p-4" data-tile="tempo">
          <p class="text-sm text-texto-suave">Tempo até decidir</p>
          <p class="mt-1 text-2xl font-bold text-texto">{{ horas ?? '—' }}</p>
          <p class="text-xs text-texto-fraco">a mediana das aceitas e recusadas</p>
        </div>
      </section>

      <section class="rounded-cartao border border-borda bg-superficie p-5" aria-labelledby="t-resultado-decisoes" data-resultados>
        <h3 id="t-resultado-decisoes" class="text-base font-bold text-texto">O que deu</h3>
        <p class="mt-1 text-sm text-texto-suave">
          Depois de executada, cada decisão fica em observação por 60 dias: se a empresa volta a comprar (pelas notas fiscais do ERP), conta como recuperada.
        </p>
        <div class="mt-4 grid gap-4 sm:grid-cols-3">
          <div>
            <p class="text-2xl font-bold tabular-nums text-sucesso" data-recuperada>{{ formatarMoeda(boletim.resultados.valor_recuperado) }}<span class="text-sm font-semibold">/mês</span></p>
            <p class="text-sm text-texto-suave">receita recuperada, em {{ plural(boletim.resultados.recuperados, 'empresa', 'empresas') }}</p>
          </div>
          <div>
            <p class="text-2xl font-bold tabular-nums text-texto">{{ boletim.resultados.voltaram }} de {{ boletim.resultados.fechados }}</p>
            <p class="text-sm text-texto-suave">voltaram a comprar, entre as que já fecharam</p>
          </div>
          <div>
            <p class="text-2xl font-bold tabular-nums text-texto">{{ boletim.resultados.em_aberto }}</p>
            <p class="text-sm text-texto-suave">ainda em observação</p>
          </div>
        </div>
        <p v-if="boletim.resultados.sem_compras" class="mt-3 text-xs text-texto-fraco">
          {{ plural(boletim.resultados.sem_compras, 'decisão fechou', 'decisões fecharam') }} sem notas fiscais para medir a compra. Conecte o seu ERP em Integrações para o Toqqi ver quem voltou.
        </p>
      </section>

      <section v-if="motivos.length" class="rounded-cartao border border-borda bg-superficie p-5" aria-labelledby="t-motivos-recusa">
        <h3 id="t-motivos-recusa" class="text-base font-bold text-texto">Por que você recusou</h3>
        <ul class="mt-3 flex flex-col gap-1.5 text-sm">
          <li v-for="m in motivos" :key="m.rotulo" class="flex justify-between gap-3">
            <span class="text-texto-suave">{{ m.rotulo }}</span><span class="font-semibold tabular-nums text-texto">{{ m.n }}</span>
          </li>
        </ul>
        <p class="mt-3 text-xs text-texto-fraco">Os motivos ajudam o Toqqi a decidir melhor. Para ele seguir algo sempre, crie uma regra da casa em Configurações.</p>
      </section>
    </template>
  </div>
</template>
