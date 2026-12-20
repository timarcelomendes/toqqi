<script setup lang="ts">
// Configurações › Toqqi decide (0036, docs/api-decisoes.md §7): pausar, como cada tipo de decisão é aceito (desligado,
// caso a caso ou aceite permanente), deixar o responsável da conta aceitar, os limites (valor acima do qual sempre pede
// o aceite caso a caso e o máximo de decisões novas por dia) e as Regras da casa. Só para quem aceita as decisões.
import { computed, onMounted, reactive, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { Pause, Play, Trash2 } from 'lucide-vue-next'
import { decisoesApi, mensagemDoErro, type ConfigDecisoes, type NivelDecisao, type RegraCasa } from '@/api'
import { avisar } from '@/composables/avisos'
import { confirmar } from '@/composables/confirmacao'
import { useFormulario } from '@/composables/formulario'
import { formatarData } from '@/utils/datas'
import { formatarDecimal, lerMoeda } from '@/utils/formatos'
import CabecalhoPagina from '@/components/app/CabecalhoPagina.vue'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import BotoesSegmentados from '@/components/ui/BotoesSegmentados.vue'
import Campo from '@/components/ui/Campo.vue'
import Carregando from '@/components/ui/Carregando.vue'
import Interruptor from '@/components/ui/Interruptor.vue'
import { faltamParaPermanente } from '@/modulos/decisoes/logica'
import NavConfiguracoes from './NavConfiguracoes.vue'

const carregando = ref(true)
const erroCarga = ref<string | null>(null)
const original = ref<ConfigDecisoes | null>(null)
const { enviando, erroGeral, erros, executar, limpar } = useFormulario()
const locais = reactive<Record<string, string | undefined>>({})
const forma = reactive({
  pausado: false,
  valor: '',
  maxPorDia: '20',
  tipos: {} as Record<string, { nivel: NivelDecisao; delegar: boolean }>,
})
const novaRegra = ref('')
const salvandoRegra = ref(false)
const removendo = ref<number | null>(null)

const ROTULOS_ORIGEM: Record<RegraCasa['origem'], string> = {
  recusa: 'Aprendida numa recusa',
  ajuste: 'Aprendida num ajuste',
  gestor: 'Escrita por quem aceita as decisões',
}

function aplicar(c: ConfigDecisoes) {
  original.value = c
  forma.pausado = c.pausado
  forma.valor = c.valor_caso_a_caso === null ? '' : formatarDecimal(c.valor_caso_a_caso)
  forma.maxPorDia = String(c.max_por_dia)
  forma.tipos = Object.fromEntries(c.tipos.map((t) => [t.tipo, { nivel: t.nivel, delegar: t.delegar }]))
}

const corpo = computed(() => ({
  pausado: forma.pausado,
  valor_caso_a_caso: forma.valor.trim() ? lerMoeda(forma.valor) : null,
  max_por_dia: Number(forma.maxPorDia),
  tipos: Object.fromEntries(Object.entries(forma.tipos).map(([t, v]) => [t, { nivel: v.nivel, delegar: v.delegar }])),
}))
const alterado = computed(() => {
  const c = original.value
  if (!c) return false
  const b = corpo.value
  return (
    b.pausado !== c.pausado ||
    b.valor_caso_a_caso !== (c.valor_caso_a_caso === null ? null : Number(c.valor_caso_a_caso)) ||
    b.max_por_dia !== c.max_por_dia ||
    c.tipos.some((t) => b.tipos[t.tipo]?.nivel !== t.nivel || b.tipos[t.tipo]?.delegar !== t.delegar)
  )
})
const erro = (c: string) => locais[c] ?? erros[c] ?? null

async function carregar() {
  carregando.value = true
  erroCarga.value = null
  try {
    aplicar(await decisoesApi.configuracao())
  } catch (e) {
    erroCarga.value = mensagemDoErro(e)
  } finally {
    carregando.value = false
  }
}

function validar(): boolean {
  for (const k of Object.keys(locais)) delete locais[k]
  if (forma.valor.trim() && lerMoeda(forma.valor) === null) locais.valor_caso_a_caso = 'Confira o valor (ex.: 5.000,00).'
  const n = Number(forma.maxPorDia)
  if (!Number.isInteger(n) || n < 1 || n > 200) locais.max_por_dia = 'Use um número de 1 a 200.'
  return !Object.values(locais).some(Boolean)
}

async function salvar(): Promise<boolean> {
  limpar()
  if (!validar()) {
    erroGeral.value = 'Confira os campos destacados.'
    return false
  }
  const r = await executar(() => decisoesApi.salvarConfiguracao(corpo.value))
  if (!r) return false
  aplicar(r)
  avisar.sucesso(r.pausado ? 'Configurações salvas. O Toqqi está pausado.' : 'Configurações das decisões salvas.')
  return true
}

/** O Toqqi ofereceu o aceite permanente: liga e salva na hora (o gestor está dando o aceite uma vez). */
async function ligarPermanente(tipo: string) {
  const t = forma.tipos[tipo]
  if (!t) return
  const ok = await confirmar({
    titulo: 'Ligar o aceite permanente?',
    mensagem:
      'O Toqqi passa a executar este tipo de decisão sem perguntar. Mensagens que falam em desconto, prazo, reembolso ou troca, e contas acima do valor que você definir, continuam esperando você. Dá para voltar ao caso a caso quando quiser.',
    confirmar: 'Ligar',
  })
  if (!ok) return
  t.nivel = 'permanente'
  await salvar()
}

async function adicionarRegra() {
  const texto = novaRegra.value.trim()
  if (texto.length < 3) {
    locais.regra = 'Escreva a regra (pelo menos 3 letras).'
    return
  }
  locais.regra = undefined
  salvandoRegra.value = true
  try {
    const r = await decisoesApi.criarRegra(texto)
    if (original.value) original.value = { ...original.value, regras: r.regras }
    novaRegra.value = ''
    avisar.sucesso('Regra da casa guardada. Vale para as próximas decisões.')
  } catch (e) {
    locais.regra = mensagemDoErro(e)
  } finally {
    salvandoRegra.value = false
  }
}

async function removerRegra(r: RegraCasa) {
  const ok = await confirmar({ titulo: 'Apagar esta regra?', mensagem: `"${r.texto}"`, confirmar: 'Apagar', perigo: true })
  if (!ok) return
  removendo.value = r.id
  try {
    const x = await decisoesApi.removerRegra(r.id)
    if (original.value) original.value = { ...original.value, regras: x.regras }
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  } finally {
    removendo.value = null
  }
}

onBeforeRouteLeave(async () => {
  if (!alterado.value || enviando.value) return true
  return confirmar({
    titulo: 'Sair sem salvar?',
    mensagem: 'Você mudou as configurações das decisões e ainda não salvou. Se sair agora, as mudanças se perdem.',
    confirmar: 'Sair sem salvar',
    perigo: true,
  })
})

onMounted(carregar)
</script>

<template>
  <CabecalhoPagina
    titulo="Toqqi decide"
    descricao="Como as decisões do Toqqi chegam até você e o que ele pode fazer sozinho. Nada sai sem o aceite de quem decide."
  />
  <NavConfiguracoes />

  <Carregando v-if="carregando" />
  <Alerta v-else-if="erroCarga" tom="erro">
    {{ erroCarga }} <button type="button" class="link ml-1" @click="carregar">Tentar de novo</button>
  </Alerta>
  <form v-else-if="original" class="flex max-w-3xl flex-col gap-6" novalidate data-config-decisoes @submit.prevent="salvar">
    <Alerta v-if="erroGeral" tom="erro">{{ erroGeral }}</Alerta>

    <section class="cartao flex flex-col gap-4 p-5 sm:p-6" aria-labelledby="t-pausar">
      <div class="flex items-start gap-3">
        <span class="flex size-10 shrink-0 items-center justify-center rounded-xl" :class="forma.pausado ? 'bg-atencao-suave text-atencao' : 'bg-sucesso-suave text-sucesso'" aria-hidden="true">
          <component :is="forma.pausado ? Pause : Play" class="size-5" />
        </span>
        <div class="min-w-0 flex-1">
          <h2 id="t-pausar" class="text-base font-bold text-texto">{{ forma.pausado ? 'O Toqqi está pausado' : 'O Toqqi está decidindo' }}</h2>
          <p class="mt-1 text-sm text-texto-suave">
            Pausado, ele não toma decisões novas, não aceita nada sozinho e não manda os e-mails agendados. As decisões que já estão na lista você ainda pode aceitar.
          </p>
        </div>
      </div>
      <Interruptor v-model="forma.pausado" rotulo="Pausar o Toqqi" data-pausar />
    </section>

    <section
      v-for="t in original.tipos"
      :key="t.tipo"
      class="cartao flex flex-col gap-4 p-5 sm:p-6"
      :aria-labelledby="`t-tipo-${t.tipo}`"
      :data-tipo="t.tipo"
    >
      <div>
        <h2 :id="`t-tipo-${t.tipo}`" class="text-base font-bold text-texto">{{ t.rotulo }}</h2>
        <p class="mt-1 text-sm text-texto-suave">{{ t.descricao }}</p>
      </div>
      <div v-if="forma.tipos[t.tipo]">
        <BotoesSegmentados v-model="forma.tipos[t.tipo]!.nivel" :opcoes="original.niveis" rotulo="Como aceitar" />
        <p class="mt-2 text-sm text-texto-suave" data-explica-nivel>
          <template v-if="forma.tipos[t.tipo]!.nivel === 'desligado'">O Toqqi não toma este tipo de decisão.</template>
          <template v-else-if="forma.tipos[t.tipo]!.nivel === 'caso_a_caso'">Cada decisão espera o aceite de quem decide.</template>
          <template v-else>
            O Toqqi executa sem perguntar<template v-if="t.permanente_por"> (aceite dado por {{ t.permanente_por.nome }} em {{ formatarData(t.permanente_por.em) }})</template>.
            Mensagens que falam em desconto, prazo, reembolso ou troca, e contas acima do valor abaixo, continuam esperando você.
          </template>
        </p>
      </div>
      <Alerta v-if="t.sugerir_permanente && forma.tipos[t.tipo]?.nivel === 'caso_a_caso'" tom="info" data-sugerir-permanente>
        Você aceitou {{ t.aceitas_sem_ajuste }} decisões deste tipo sem mudar nada. Quer que o Toqqi siga sem perguntar?
        <button type="button" class="link ml-1" @click="ligarPermanente(t.tipo)">Ligar o aceite permanente</button>
      </Alerta>
      <p v-else-if="forma.tipos[t.tipo]?.nivel === 'caso_a_caso' && t.aceitas_sem_ajuste" class="text-xs text-texto-fraco">
        {{ t.aceitas_sem_ajuste }} aceitas sem ajuste até agora. Com mais {{ faltamParaPermanente(t.aceitas_sem_ajuste, original.min_para_permanente) }}, o Toqqi oferece o aceite permanente.
      </p>
      <Interruptor
        v-if="forma.tipos[t.tipo]"
        v-model="forma.tipos[t.tipo]!.delegar"
        rotulo="O responsável da conta também pode aceitar"
        descricao="Quem é responsável pela empresa e entra no Toqqi com o mesmo e-mail do cadastro de responsáveis vê e aceita as decisões das contas dele."
        data-delegar
      />
    </section>

    <section class="cartao flex flex-col gap-4 p-5 sm:p-6" aria-labelledby="t-limites">
      <h2 id="t-limites" class="text-base font-bold text-texto">Limites</h2>
      <div class="grid gap-4 sm:grid-cols-2">
        <Campo
          v-model="forma.valor"
          rotulo="Contas acima deste valor mensal sempre pedem o seu aceite"
          opcional
          placeholder="Ex.: 10.000,00"
          inputmode="decimal"
          :erro="erro('valor_caso_a_caso')"
          dica="Vale com o aceite permanente ligado. Vazio: sem limite de valor."
          data-campo-valor
        />
        <Campo
          v-model="forma.maxPorDia"
          rotulo="Máximo de decisões novas por dia"
          inputmode="numeric"
          :erro="erro('max_por_dia')"
          dica="Para não chegar mais do que dá para decidir."
          data-campo-maximo
        />
      </div>
      <p class="text-xs text-texto-fraco">
        Sempre valem: ninguém que saiu da lista recebe mensagem, cada contato recebe no máximo uma mensagem do Toqqi a cada 14 dias e o e-mail só sai no horário de envios da conta.
      </p>
    </section>

    <div class="flex flex-wrap items-center gap-3">
      <Botao tipo="submit" :carregando="enviando" :desabilitado="!alterado" data-salvar>Salvar</Botao>
      <span v-if="alterado" class="text-sm text-texto-fraco">Você tem mudanças sem salvar.</span>
    </div>

    <section class="cartao flex flex-col gap-4 p-5 sm:p-6" aria-labelledby="t-regras" data-regras>
      <div>
        <h2 id="t-regras" class="text-base font-bold text-texto">Regras da casa</h2>
        <p class="mt-1 text-sm text-texto-suave">
          O que o Toqqi segue ao decidir e ao escrever as mensagens: as que você guardou ao recusar ou ajustar uma decisão e as que escrever aqui.
          {{ original.regras.length }} de {{ original.max_regras }}.
        </p>
      </div>
      <ul v-if="original.regras.length" class="flex flex-col divide-y divide-borda rounded-xl border border-borda">
        <li v-for="r in original.regras" :key="r.id" class="flex items-start gap-3 px-3.5 py-3" :data-regra="r.id">
          <div class="min-w-0 flex-1">
            <p class="text-sm text-texto">{{ r.texto }}</p>
            <p class="mt-0.5 text-xs text-texto-fraco">{{ ROTULOS_ORIGEM[r.origem] }}<template v-if="r.criada_por"> · {{ r.criada_por }}</template> · {{ formatarData(r.criada_em) }}</p>
          </div>
          <Botao variante="fantasma" tamanho="sm" :somente-icone="`Apagar a regra: ${r.texto}`" :carregando="removendo === r.id" @click="removerRegra(r)">
            <Trash2 class="size-4" aria-hidden="true" />
          </Botao>
        </li>
      </ul>
      <p v-else class="rounded-xl bg-superficie-2 p-3.5 text-sm text-texto-suave">Nenhuma regra ainda.</p>
      <div v-if="original.regras.length < original.max_regras" class="flex flex-col gap-2 sm:flex-row sm:items-start">
        <Campo
          v-model="novaRegra"
          class="flex-1"
          rotulo="Nova regra"
          rotulo-oculto
          placeholder="Ex.: Com indústrias, use um tom mais formal."
          maxlength="300"
          :erro="erro('regra')"
          data-campo-nova-regra
          @keydown.enter.prevent="adicionarRegra"
        />
        <Botao variante="secundario" :carregando="salvandoRegra" data-adicionar-regra @click="adicionarRegra">Adicionar regra</Botao>
      </div>
    </section>
  </form>
</template>
