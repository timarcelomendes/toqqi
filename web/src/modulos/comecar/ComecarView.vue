<script setup lang="ts">
// 0038: o primeiro dia, em 3 perguntas, uma por vez (só administrador): de onde vêm os clientes, a pesquisa e para onde vão os
// avisos. No fim, o dinheiro em jogo que as notas fiscais já mostram, antes de qualquer resposta. Cada escolha grava na hora;
// "Agora não" sempre existe.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch, type Component } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { conectoresApi, decisoesApi, enviosApi, mensagemDoErro, type AchadosToqqi, type ConfigEnvios } from '@/api'
import { avisar } from '@/composables/avisos'
import { useCadastrosStore } from '@/stores/cadastros'
import { useSessaoStore } from '@/stores/sessao'
import PainelLateral from '@/components/ui/PainelLateral.vue'
import Cara from '@/modulos/cara/Cara.vue'
import Escala from '@/modulos/cara/Escala.vue'
import Esperando from '@/modulos/cara/Esperando.vue'
import { maiuscula, plural, porExtenso, reais, saudacao } from '@/modulos/cara/frases'
import { daNota, type Humor } from '@/modulos/cara/humor'
import LogoToqqi from '@/modulos/cara/LogoToqqi.vue'
import Palavra from '@/modulos/cara/Palavra.vue'
import { usarCara } from '@/modulos/cara/usarCara'
import SecaoCrm from '@/modulos/integracoes/SecaoCrm.vue'
import SecaoOmie from '@/modulos/integracoes/SecaoOmie.vue'
import SecaoRdStation from '@/modulos/integracoes/SecaoRdStation.vue'
import { ehErp, fonteConectada, marcarSaida, NOMES, oQueLi, semAchados, type Conectores, type Fonte } from './logica'

const sessao = useSessaoStore()
const cadastros = useCadastrosStore()
const rota = useRoute()
const router = useRouter()
usarCara()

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
    // quem já tem os clientes aqui e só quer ligar a pesquisa (?passo=2) começa por ela
    if (fonte.value || (rota.query.passo === '2' && temClientes.value)) passo.value = 2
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
  ...(['bling', 'omie', 'rdstation', 'pipedrive', 'hubspot'] as Fonte[])
    .filter((f) => f !== 'bling' || conectores.value?.bling.disponivel)
    .map((f) => ({ chave: f as string, nome: NOMES[f], acao: () => abrir(f) })),
  { chave: 'planilha', nome: 'Uma planilha', acao: () => sairPara('/contatos/importar') },
  { chave: 'api', nome: 'Outro sistema', acao: () => sairPara('/integracoes?aba=api') },
])

// ── 2. A pergunta ──
const DIAS = [0, 1, 3, 7]
const dias = ref(3)
const opcoesDias = DIAS.map((d) => ({ valor: d, rotulo: d === 0 ? 'no mesmo dia' : d === 1 ? 'um dia depois' : `${d} dias depois` }))
const canal = computed(() => ({ email: 'e-mail', whatsapp: 'WhatsApp', whatsapp_e_email: 'WhatsApp e e-mail' })[config.value?.canal ?? 'email'])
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
    passo.value = 3
  } catch (e) {
    erro.value = mensagemDoErro(e)
  } finally {
    ocupado.value = false
  }
}

// ── 3. Os avisos ──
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

// ── O que o Toqqi diz ──
const voz = computed(() => {
  if (carregando.value || passo.value === 4) return ''
  if (passo.value === 1) return `${saudacao(sessao.usuario?.nome)} São três perguntas.`
  if (passo.value === 3) return 'É a última pergunta.'
  const li = !lido.value ? '' : fonte.value ? `Já li ${lido.value} do ${NOMES[fonte.value]}. ` : `Você já tem ${lido.value}. `
  return `${lendo.value ? 'Estou lendo as suas notas. ' : li}Faltam duas perguntas.`
})
const nota = ref<number | null>(null)
const humor = computed<Humor>(() => (passo.value === 2 ? daNota(nota.value ?? 9, 'nps') : passo.value === 4 ? 'pisca' : 1))
/** Os achados: quem mais pesa aparece maior. */
const maiores = computed(() => {
  const l = achados.value?.maiores ?? []
  const max = Math.max(...l.map((m) => m.valor), 1)
  return l.map((m) => ({ ...m, lado: 58 + 26 * (m.valor / max) }))
})
</script>

<template>
  <div class="c flex min-h-dvh flex-col bg-[var(--fundo)]" data-comecar>
    <header class="flex h-[72px] shrink-0 items-center justify-between px-5 min-[720px]:px-10 max-[719px]:h-16">
      <RouterLink to="/inicio" aria-label="Toqqi, hoje"><LogoToqqi /></RouterLink>
      <RouterLink v-if="passo !== 4" to="/inicio" class="inline-flex min-h-11 items-center text-[14.5px] font-semibold text-[var(--sombra)] transition-colors hover:text-[var(--tinta)]" data-sair>Deixar para depois</RouterLink>
    </header>
    <main class="largo pb-20">
      <p class="min-h-[35px] text-balance pt-2.5 text-[var(--sombra)]" role="status" data-voz>{{ voz }}</p>
      <Esperando v-if="carregando" />
      <template v-else>
        <Cara class="mx-auto mt-[clamp(14px,2.6vh,30px)]" laranja :humor="humor" />
        <p v-if="erro" role="alert" class="mt-5 font-bold text-erro">{{ erro }}</p>

        <section v-if="passo === 1" class="c-chega" data-passo-comecar="1">
          <h1 ref="tituloPasso" tabindex="-1" class="c-t1 titulo">Onde estão os seus clientes?</h1>
          <p class="c-fala">Eu leio os últimos 12 meses de vendas e não altero nada no seu sistema.</p>
          <p class="mx-auto mt-8 flex max-w-[620px] flex-wrap justify-center gap-3">
            <button v-for="f in fontes" :key="f.chave" type="button" class="c-botao c-leve fonte" :disabled="ocupado" :data-fonte="f.chave" @click="f.acao()">{{ f.nome }}</button>
          </p>
          <p class="c-leg !mt-6">O Bling e o Omie trazem também as notas fiscais: é nelas que aparece quem está parando de comprar.</p>
          <p v-if="temClientes" class="mt-6">Você já tem {{ lido }} aqui. <button type="button" class="c-liga" data-continuar @click="passo = 2">Continuar com eles</button></p>
        </section>

        <section v-else-if="passo === 2" class="c-chega" data-passo-comecar="2">
          <h1 ref="tituloPasso" tabindex="-1" class="c-t1 titulo">Posso perguntar a eles como foi?</h1>
          <p class="c-fala" data-frase-pergunta>
            <template v-if="ehErp(fonte)">Pergunto <Palavra v-model="dias" rotulo="Quando perguntar" :opcoes="opcoesDias" /> de cada nota fiscal, por {{ canal }}.</template>
            <template v-else-if="fonte">Pergunto quando um negócio é ganho, por {{ canal }}.</template>
            <template v-else>Pergunto quando você escolher para quem, por {{ canal }}.</template>
          </p>
          <figure class="pergunta" aria-label="Como o cliente vê">
            <p class="mb-4 text-balance text-lg font-bold leading-[26px] tracking-[-0.015em]">De 0 a 10, quanto você recomendaria a {{ sessao.conta?.nome }} a um colega?</p>
            <Escala v-model="nota" tipo="nps" />
          </figure>
          <p class="c-leg">
            <template v-if="fonte">Vale para {{ ehErp(fonte) ? 'as próximas notas' : 'os próximos negócios' }}: ninguém do histórico recebe nada. </template>Quem acabou de receber uma descansa {{ config?.descanso_dias ?? 30 }} dias antes da próxima.
          </p>
          <div class="acoes">
            <button type="button" class="calmo text-right" :disabled="ocupado" @click="passo = 1">Voltar</button>
            <button type="button" class="c-botao" :disabled="ocupado" data-ligar @click="ligar">Pode perguntar</button>
            <button type="button" class="calmo text-left" :disabled="ocupado" data-pular @click="passo = 3">Agora não</button>
          </div>
        </section>

        <section v-else-if="passo === 3" class="c-chega" data-passo-comecar="3">
          <h1 ref="tituloPasso" tabindex="-1" class="c-t1 titulo">Aviso você por e-mail?</h1>
          <p class="c-fala">Quando alguém precisar de um toque, escrevo para <strong class="font-bold [overflow-wrap:anywhere]">{{ sessao.usuario?.email }}</strong>, das 8h às 20h, com a mensagem pronta. Nada sai para o cliente sem o seu sim.</p>
          <p class="c-leg !mt-4">
            <template v-if="nomes">{{ nomes }} {{ cadastros.listas.responsaveis.length === 1 ? 'recebe' : 'recebem' }} só o que é dos próprios clientes, depois do seu sim.</template>
            <template v-else>Se cada cliente tiver um vendedor no cadastro, ele recebe a tarefa depois do seu sim.</template>
          </p>
          <div class="acoes">
            <button type="button" class="calmo text-right" :disabled="ocupado" @click="passo = 2">Voltar</button>
            <button type="button" class="c-botao" :disabled="ocupado" data-terminar @click="terminar">Está bom assim</button>
          </div>
        </section>

        <section v-else class="c-chega" data-passo-comecar="4">
          <h1 ref="tituloPasso" tabindex="-1" class="c-t1 titulo" data-achado>{{ achados?.clientes ? `Pronto. Já achei ${reais(achados.valor)} por mês em jogo.` : 'Pronto.' }}</h1>
          <template v-if="achados?.clientes">
            <p class="c-fala">{{ maiuscula(porExtenso(achados.clientes)) }} {{ plural(achados.clientes, 'cliente está', 'clientes estão') }} comprando bem menos do que o normal.</p>
            <ul class="mt-9 flex flex-wrap items-end justify-center gap-x-3 gap-y-7 min-[720px]:gap-x-5" data-maiores>
              <li v-for="m in maiores" :key="m.empresa.id" class="flex w-[104px] flex-col items-center min-[720px]:w-[128px]">
                <Cara :humor="m.sinal === 'parou' ? 'dormindo' : 0" laranja :lado="m.lado" :semente="m.empresa.id" />
                <span class="mt-2.5 text-[14.5px] font-bold leading-[19px] [overflow-wrap:anywhere]">{{ m.empresa.nome }}</span>
                <span class="c-leg !mt-0.5">{{ m.sinal === 'parou' ? `parou há ${m.dias} dias` : 'está pedindo menos' }}</span>
              </li>
            </ul>
          </template>
          <p v-else class="c-fala">{{ semAchados(achados, lendo) }}</p>
          <p class="mt-8"><RouterLink to="/inicio" class="c-botao" data-ir-inicio>Ver o meu dia</RouterLink></p>
          <p v-if="achados?.clientes" class="c-leg !mt-5">Em alguns minutos, os maiores viram toques prontos para dar, até cinco por dia.</p>
        </section>
      </template>
    </main>
    <PainelLateral v-model:aberto="painel" :titulo="atual?.nome ?? ''" largura="lg">
      <component :is="atual.componente" v-if="atual" v-bind="atual.props ?? {}" embutido @mudou="mudou" />
    </PainelLateral>
  </div>
</template>

<style scoped>
.largo { width: min(100% - 40px, 640px); margin-inline: auto; text-align: center; }
.titulo { margin-top: 20px; outline: none !important; }
.fonte { height: 54px; padding: 0 26px; font-size: 17px; }
.fonte:hover { background: var(--risco); }
.pergunta { max-width: 560px; margin: 30px auto 0; padding: 24px 24px 20px; border-radius: 28px; background: var(--rosa); }
.pergunta :deep(.escala button:not(.foi):hover) { background: var(--fundo); }
.acoes { display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 26px; margin-top: 30px; }
.calmo { min-height: 44px; font-weight: 600; color: var(--sombra); transition: color 0.2s; }
.calmo:hover { color: var(--tinta); }
@media (max-width: 719.98px) {
  .pergunta { margin-top: 22px; padding: 18px 12px 14px; }
  .acoes { gap: 10px; font-size: 14.5px; white-space: nowrap; }
  .acoes .c-botao { height: 56px; padding: 0 18px; font-size: 18px; }
  .fonte { height: 50px; padding: 0 20px; font-size: 16px; }
}
</style>
