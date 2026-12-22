<script setup lang="ts">
// 0038: ligar o ciclo do Toqqi em 3 escolhas (só administrador): de onde vêm os clientes, a pergunta e para onde vão as
// decisões. A trilha em cima mostra o que cada escolha liga. No fim, o dinheiro em jogo que as notas fiscais já mostram,
// antes de qualquer resposta. Cada escolha grava na hora; "Agora não" sempre existe.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type Component } from 'vue'
import { useRouter } from 'vue-router'
import { Check } from 'lucide-vue-next'
import { conectoresApi, decisoesApi, enviosApi, mensagemDoErro, type AchadosToqqi, type ConfigEnvios } from '@/api'
import { avisar } from '@/composables/avisos'
import { useCadastrosStore } from '@/stores/cadastros'
import { useSessaoStore } from '@/stores/sessao'
import { moedaInteira, plural } from '@/utils/formatos'
import Marca from '@/components/app/Marca.vue'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import Carregando from '@/components/ui/Carregando.vue'
import PainelLateral from '@/components/ui/PainelLateral.vue'
import TrechoTrocavel from '@/components/ui/TrechoTrocavel.vue'
import SecaoCrm from '@/modulos/integracoes/SecaoCrm.vue'
import SecaoOmie from '@/modulos/integracoes/SecaoOmie.vue'
import SecaoRdStation from '@/modulos/integracoes/SecaoRdStation.vue'
import { ehErp, fonteConectada, marcarSaida, NOMES, oQueLi, semAchados, type Conectores, type Fonte } from './logica'

const sessao = useSessaoStore()
const cadastros = useCadastrosStore()
const router = useRouter()

const passo = ref<1 | 2 | 3 | 4>(1)
const conectores = ref<Conectores | null>(null)
const config = ref<ConfigEnvios | null>(null)
const achados = ref<AchadosToqqi | null>(null)
const carregando = ref(true)
const erro = ref<string | null>(null)
const ocupado = ref(false)

const fonte = computed(() => fonteConectada(conectores.value))
const temClientes = computed(() => (achados.value?.empresas ?? 0) > 0)
const lendo = computed(() => !!conectores.value && ((fonte.value === 'bling' && (!!conectores.value.bling.sincronizando || conectores.value.bling.notas_importadas === null)) || (fonte.value === 'omie' && !!conectores.value.omie.notas_lendo)))
const lido = computed(() => oQueLi(achados.value))

async function ler() {
  const [c, a, e] = await Promise.all([conectoresApi.ver(), decisoesApi.achados(), enviosApi.configuracao()])
  conectores.value = c
  achados.value = a
  config.value = e
}
let relogio: ReturnType<typeof setInterval> | undefined
onMounted(async () => {
  try {
    await ler()
    if (fonte.value) passo.value = 2
    void cadastros.carregar('responsaveis')
  } catch (e) {
    erro.value = mensagemDoErro(e)
  } finally {
    carregando.value = false
  }
  // enquanto o histórico chega, os números sobem sozinhos
  relogio = setInterval(() => {
    if (lendo.value && !document.hidden) void ler().catch(() => undefined)
  }, 8000)
})
onBeforeUnmount(() => clearInterval(relogio))

const tituloPasso = ref<HTMLElement | null>(null)
watch(passo, async () => {
  await nextTick()
  tituloPasso.value?.focus({ preventScroll: true })
  window.scrollTo?.({ top: 0 })
})

// ── 1. De onde vêm os clientes ──
const painel = ref(false)
const crms = ref(false)
const atual = ref<{ nome: string; componente: Component; props?: Record<string, unknown> } | null>(null)
const COMPONENTES: Record<Exclude<Fonte, 'bling'>, { componente: Component; props?: Record<string, unknown> }> = {
  omie: { componente: SecaoOmie },
  rdstation: { componente: SecaoRdStation },
  pipedrive: { componente: SecaoCrm, props: { chave: 'pipedrive' } },
  hubspot: { componente: SecaoCrm, props: { chave: 'hubspot' } },
}
async function abrir(f: Fonte) {
  if (f !== 'bling') {
    atual.value = { nome: NOMES[f], ...COMPONENTES[f] }
    painel.value = true
    return
  }
  ocupado.value = true
  try {
    const { url } = await conectoresApi.autorizarBling()
    marcarSaida()
    window.location.href = url
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
    ocupado.value = false
  }
}
function sairPara(caminho: string) {
  marcarSaida()
  void router.push(caminho)
}
async function mudou() {
  await ler().catch(() => undefined)
  if (fonte.value && passo.value === 1) {
    painel.value = false
    passo.value = 2
  }
}
const fontes = computed(() => [
  ...(conectores.value?.bling.disponivel ? [{ chave: 'bling', nome: 'Bling', texto: 'Clientes e notas fiscais', acao: () => abrir('bling') }] : []),
  { chave: 'omie', nome: 'Omie', texto: 'Clientes e notas fiscais', acao: () => abrir('omie') },
  { chave: 'crm', nome: 'RD Station, Pipedrive ou HubSpot', texto: 'Clientes e negócios ganhos', acao: () => { crms.value = !crms.value } },
  { chave: 'planilha', nome: 'Uma planilha', texto: 'Nome, contato e quanto cada um compra', acao: () => sairPara('/contatos/importar') },
  { chave: 'api', nome: 'Outro sistema, pela API', texto: 'Quem cuida do seu sistema envia os clientes com uma chave', acao: () => sairPara('/integracoes?aba=api') },
])

// ── 2. A pergunta ──
const DIAS = [0, 1, 3, 7]
const dias = ref(3)
const ouvir = ref(false)
const opcoesDias = DIAS.map((d) => ({ valor: d, rotulo: d === 0 ? 'no mesmo dia' : d === 1 ? 'um dia depois' : `${d} dias depois` }))
const canal = computed(() => ({ email: 'e-mail', whatsapp: 'WhatsApp', whatsapp_e_email: 'WhatsApp e e-mail' })[config.value?.canal ?? 'email'])
watch(config, (c) => { if (c) ouvir.value = c.envios_ativos })
async function ligar() {
  ocupado.value = true
  erro.value = null
  try {
    const f = fonte.value
    if (f === 'bling') await conectoresApi.alterarBling({ pesquisar_ao_faturar: true, dias_apos_nota: dias.value })
    else if (f === 'omie') await conectoresApi.alterarOmie({ pesquisar_ao_faturar: true, dias_apos_nota: dias.value })
    else if (f === 'rdstation') await conectoresApi.alterarRd(true)
    else if (f) await conectoresApi.alterarCrm(f, true)
    config.value = await enviosApi.salvarConfiguracao({ envios_ativos: true })
    ouvir.value = true
    passo.value = 3
  } catch (e) {
    erro.value = mensagemDoErro(e)
  } finally {
    ocupado.value = false
  }
}

// ── 3. As decisões ──
const nomes = computed(() => {
  const l = cadastros.listas.responsaveis.map((r) => r.nome.split(' ')[0]!)
  if (!l.length) return ''
  const mostra = l.slice(0, 3)
  const resto = l.length - mostra.length
  return resto ? `${mostra.join(', ')} e mais ${resto}` : mostra.length === 1 ? mostra[0]! : `${mostra.slice(0, -1).join(', ')} e ${mostra.at(-1)}`
})
async function terminar() {
  ocupado.value = true
  await ler().catch(() => undefined)
  ocupado.value = false
  passo.value = 4
}

// ── A trilha ──
const trilha = computed(() => {
  const p = passo.value
  const origem = fonte.value ? NOMES[fonte.value] : temClientes.value ? 'seu cadastro' : ''
  const comErp = ehErp(fonte.value)
  return [
    { nome: 'Seus clientes', feito: p > 1, atual: p === 1, texto: p > 1 ? (origem ? `${origem}${lido.value ? `: ${lido.value}` : ''}` : 'para depois') : 'de onde eu leio clientes e vendas' },
    { nome: 'Ouvir', feito: p > 2 && ouvir.value, atual: p === 2, texto: p > 2 ? (ouvir.value ? `pergunta ligada, por ${canal.value}` : 'desligado por enquanto') : 'pergunto aos clientes como foi' },
    { nome: 'Entender', feito: p === 4, atual: false, texto: p === 4 && achados.value?.clientes ? `${plural(achados.value.clientes, 'cliente', 'clientes')} comprando bem menos` : 'descubro quem está em risco e por quê' },
    { nome: 'Agir', feito: p > 3, atual: p === 3, texto: p > 3 ? 'decisões no seu e-mail' : 'decido o que fazer, e você aceita' },
    { nome: 'Resultado', feito: false, atual: false, texto: comErp ? 'começa a contar quando o primeiro voltar' : 'mostro em reais o que voltou' },
  ]
})
</script>

<template>
  <div class="min-h-dvh bg-fundo" data-comecar>
    <header class="flex items-center justify-between gap-4 px-4 py-5 sm:px-10">
      <Marca />
      <RouterLink to="/inicio" class="link text-sm" data-sair>{{ passo === 4 ? 'Ir para o Início' : 'Deixar para depois' }}</RouterLink>
    </header>
    <main class="mx-auto flex max-w-5xl flex-col gap-10 px-4 pb-16 pt-2 sm:px-10">
      <ol class="flex gap-0 overflow-x-auto pb-1" aria-label="O que o Toqqi vai fazer" data-trilha>
        <li v-for="(t, i) in trilha" :key="t.nome" class="flex min-w-36 flex-1 flex-col gap-2 pr-3" :aria-current="t.atual ? 'step' : undefined">
          <span class="flex items-center" aria-hidden="true">
            <span class="flex size-7 shrink-0 items-center justify-center rounded-full" :class="t.feito ? 'bg-texto text-superficie' : t.atual ? 'border-[3px] border-marca-forte bg-superficie' : 'border-2 border-borda-forte bg-superficie'"><Check v-if="t.feito" class="size-4" stroke-width="3" /></span>
            <span v-if="i < trilha.length - 1" class="-mr-3 h-0.5 flex-1" :class="t.feito ? 'bg-texto' : 'bg-borda-forte'" />
          </span>
          <span class="pr-2">
            <span class="block text-sm font-bold" :class="t.feito || t.atual ? 'text-texto' : 'text-texto-suave'">{{ t.nome }}<span v-if="t.feito" class="sr-only"> (pronto)</span></span>
            <span class="block text-xs leading-snug text-texto-suave">{{ t.texto }}</span>
          </span>
        </li>
      </ol>

      <Carregando v-if="carregando" rotulo="Carregando" />
      <template v-else>
        <Alerta v-if="erro" tom="erro">{{ erro }}</Alerta>

        <section v-if="passo === 1" class="flex flex-col gap-6" data-passo-comecar="1">
          <div class="flex max-w-2xl flex-col gap-2.5">
            <h1 ref="tituloPasso" tabindex="-1" class="text-balance text-3xl font-extrabold tracking-tight text-texto focus:outline-none sm:text-4xl">Onde estão os seus clientes e as suas vendas?</h1>
            <p class="text-lg leading-relaxed text-texto-suave">Eu leio os clientes e as vendas dos últimos 12 meses. Não altero nada no seu ERP.</p>
          </div>
          <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            <div v-for="f in fontes" :key="f.chave" class="flex flex-col gap-2">
              <button type="button" class="flex min-h-24 flex-1 flex-col justify-center gap-1 rounded-2xl border border-borda-forte bg-superficie px-5 py-4 text-left transition-colors hover:border-texto disabled:opacity-60" :disabled="ocupado" :aria-expanded="f.chave === 'crm' ? crms : undefined" :data-fonte="f.chave" @click="f.acao()">
                <strong class="text-lg leading-snug text-texto">{{ f.nome }}</strong>
                <span class="text-sm text-texto-suave">{{ f.texto }}</span>
              </button>
              <div v-if="f.chave === 'crm' && crms" class="flex flex-wrap gap-2">
                <Botao v-for="c in (['rdstation', 'pipedrive', 'hubspot'] as Fonte[])" :key="c" variante="secundario" :data-crm="c" @click="abrir(c)">{{ NOMES[c] }}</Botao>
              </div>
            </div>
          </div>
          <p v-if="temClientes" class="flex flex-wrap items-center gap-x-4 gap-y-2 text-texto"><span>Você já tem {{ lido }} no Toqqi.</span> <Botao variante="secundario" data-continuar @click="passo = 2">Continuar com eles</Botao></p>
        </section>

        <section v-else-if="passo === 2" class="grid items-center gap-10 lg:grid-cols-[minmax(0,1fr)_19rem]" data-passo-comecar="2">
          <div class="flex flex-col gap-5">
            <h1 ref="tituloPasso" tabindex="-1" class="text-balance text-3xl font-extrabold tracking-tight text-texto focus:outline-none sm:text-4xl">Posso perguntar aos seus clientes como foi?</h1>
            <p class="text-lg leading-relaxed text-texto-suave">Uma pergunta só, com o nome da sua empresa. É ela que mostra quem está insatisfeito antes de parar de comprar.</p>
            <p class="text-xl font-bold leading-loose text-texto" data-frase-pergunta>
              <template v-if="ehErp(fonte)">Pergunto <TrechoTrocavel v-model="dias" rotulo="Quando perguntar" :opcoes="opcoesDias" /> de cada nota fiscal, por {{ canal }}.</template>
              <template v-else-if="fonte">Pergunto quando um negócio é ganho, por {{ canal }}.</template>
              <template v-else>Pergunto quando você escolher para quem, por {{ canal }}.</template>
            </p>
            <p class="text-sm leading-relaxed text-texto-suave">
              <template v-if="fonte">Vale para as próximas {{ ehErp(fonte) ? 'notas' : 'vendas' }}: ninguém do histórico recebe nada. </template>Quem acabou de receber uma pergunta descansa {{ config?.descanso_dias ?? 30 }} dias antes da próxima.
            </p>
            <div class="flex flex-wrap items-center gap-2">
              <Botao tamanho="lg" :carregando="ocupado" data-ligar @click="ligar">Ligar a pergunta</Botao>
              <Botao tamanho="lg" variante="fantasma" :desabilitado="ocupado" data-pular @click="passo = 3">Agora não</Botao>
              <Botao tamanho="lg" variante="fantasma" :desabilitado="ocupado" @click="passo = 1">Voltar</Botao>
            </div>
          </div>
          <figure class="mx-auto flex w-full max-w-72 flex-col gap-2.5">
            <figcaption class="text-center text-sm font-bold text-texto-suave">Como o cliente vê</figcaption>
            <div class="flex flex-col gap-3 rounded-[2rem] border-[9px] border-slate-900 bg-white px-4 py-6 text-slate-900 dark:border-slate-600" aria-hidden="true">
              <strong class="text-sm">{{ sessao.conta?.nome }}</strong>
              <span class="font-semibold leading-snug">De 0 a 10, quanto você recomendaria a {{ sessao.conta?.nome }} a um colega?</span>
              <span class="grid grid-cols-11 gap-0.5 text-center text-[0.65rem] font-bold text-slate-600"><span v-for="n in 11" :key="n" class="rounded border border-slate-300 py-1.5">{{ n - 1 }}</span></span>
              <span class="min-h-14 rounded-lg border border-slate-300 px-2.5 py-2 text-xs text-slate-500">Conte o motivo, se quiser</span>
              <span class="rounded-xl bg-coral-600 py-2.5 text-center text-sm font-bold text-white">Enviar</span>
            </div>
          </figure>
        </section>

        <section v-else-if="passo === 3" class="flex max-w-2xl flex-col gap-5" data-passo-comecar="3">
          <h1 ref="tituloPasso" tabindex="-1" class="text-balance text-3xl font-extrabold tracking-tight text-texto focus:outline-none sm:text-4xl">As decisões chegam prontas no seu e-mail.</h1>
          <p class="text-lg leading-relaxed text-texto-suave">Mando para <strong class="text-texto">{{ sessao.usuario?.email }}</strong> só quando há algo para decidir, das 8h às 20h. Você lê a mensagem e aceita pelo próprio e-mail. Nada sai para o cliente sem o seu aceite.</p>
          <p class="leading-relaxed text-texto-suave">
            <template v-if="nomes"><strong class="text-texto">Quem fala com os clientes: {{ nomes }}.</strong> Cada um recebe só a tarefa dos próprios clientes, depois que você aceitar.</template>
            <template v-else>Se cada cliente tiver um vendedor responsável no cadastro, ele recebe a tarefa depois que você aceitar. Sem isso, a mensagem fica pronta para você mandar.</template>
          </p>
          <div class="flex flex-wrap items-center gap-2">
            <Botao tamanho="lg" :carregando="ocupado" data-terminar @click="terminar">Está bom assim</Botao>
            <Botao tamanho="lg" variante="fantasma" :desabilitado="ocupado" @click="passo = 2">Voltar</Botao>
          </div>
        </section>

        <section v-else class="flex max-w-3xl flex-col gap-6" data-passo-comecar="4">
          <h1 ref="tituloPasso" tabindex="-1" class="text-balance text-4xl font-extrabold tracking-tight tabular-nums text-texto focus:outline-none sm:text-5xl" data-achado>{{ achados?.clientes ? `Pronto. Já achei ${moedaInteira(achados.valor)} por mês em jogo.` : 'Pronto. O ciclo está ligado.' }}</h1>
          <template v-if="achados?.clientes">
            <p class="text-lg leading-relaxed text-texto-suave">Li {{ lido }}. Antes da primeira resposta, as compras já mostram {{ achados.clientes === 1 ? 'um cliente que está' : `${achados.clientes} clientes que estão` }} comprando bem menos que o normal:</p>
            <ul class="flex flex-col border-t-2 border-marca-forte" data-maiores>
              <li v-for="m in achados.maiores" :key="m.empresa.id" class="flex items-baseline justify-between gap-4 border-b border-borda py-3.5">
                <span><strong class="block text-texto">{{ m.empresa.nome }}</strong><span class="text-sm text-texto-suave">{{ m.sinal === 'parou' ? `não compra há ${m.dias} dias` : 'comprando bem menos neste mês' }}</span></span>
                <strong class="whitespace-nowrap text-lg tabular-nums text-texto">{{ moedaInteira(m.valor) }}<span class="text-sm font-medium text-texto-suave"> por mês</span></strong>
              </li>
            </ul>
          </template>
          <p v-else class="text-lg leading-relaxed text-texto-suave">{{ semAchados(achados, lendo) }}</p>
          <div class="flex flex-wrap items-center gap-x-5 gap-y-3">
            <Botao para="/inicio" tamanho="lg" data-ir-inicio>Ir para o Início</Botao>
            <span v-if="achados?.clientes" class="max-w-md text-sm text-texto-suave">Em alguns minutos, os de maior valor viram decisões prontas para aceitar, até 5 por dia.</span>
          </div>
        </section>
      </template>
    </main>
    <PainelLateral v-model:aberto="painel" :titulo="atual?.nome ?? ''" largura="lg">
      <component :is="atual.componente" v-if="atual" v-bind="atual.props ?? {}" embutido @mudou="mudou" />
    </PainelLateral>
  </div>
</template>
