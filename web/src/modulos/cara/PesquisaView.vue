<script setup lang="ts">
// A pesquisa como o cliente a vê, para experimentar, e a regra dos envios numa frase: cada palavra sublinhada se troca ali.
import { computed, onMounted, ref } from 'vue'
import { enviosApi, mensagemDoErro, ritmoApi, type CanalPesquisa, type PesquisaToqqi } from '@/api'
import { avisar } from '@/composables/avisos'
import { useSessaoStore } from '@/stores/sessao'
import Cara from './Cara.vue'
import Esperando from './Esperando.vue'
import MaisDetalhes from './MaisDetalhes.vue'
import Palavra from './Palavra.vue'
import { daquiA, maiuscula, plural, porExtenso } from './frases'
import { daNota } from './humor'

const sessao = useSessaoStore()
const p = ref<PesquisaToqqi | null>(null)
const erro = ref<string | null>(null)
async function ler() {
  erro.value = null
  try {
    p.value = await ritmoApi.pesquisa()
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}
onMounted(ler)

// ---- a escala, para experimentar ----
const tipo = computed(() => p.value?.pergunta?.tipo_nota ?? null)
const escala = computed(() => (tipo.value === 'csat' ? [1, 2, 3, 4, 5] : Array.from({ length: 11 }, (_, i) => i)))
const dada = ref<number | null>(null)
const prova = ref<number | null>(null)
const nota = computed(() => prova.value ?? dada.value ?? (tipo.value === 'csat' ? 5 : 9))

// ---- a regra ----
const guardando = ref(false)
const guardou = ref(false)
async function guardar(novo: Partial<{ intervalo_dias: number; canal: CanalPesquisa; lembretes: number }>) {
  if (!p.value) return
  const antes = p.value.regra
  p.value = { ...p.value, regra: { ...antes, ...novo } }
  guardando.value = true
  guardou.value = false
  try {
    await enviosApi.salvarConfiguracao(novo)
    guardou.value = true
    await ler()
  } catch (e) {
    p.value = { ...p.value, regra: antes }
    avisar.erro(mensagemDoErro(e))
  } finally {
    guardando.value = false
  }
}
const comO = (atual: number, padrao: number[]) => [...new Set([...padrao, atual])].sort((a, b) => a - b)
const dias = computed({ get: () => p.value!.regra.intervalo_dias, set: (v: number) => void guardar({ intervalo_dias: v }) })
const opcoesDias = computed(() => comO(dias.value, [30, 60, 90, 180]).map((n) => ({ valor: n, rotulo: `a cada ${n} dias` })))
const canal = computed({ get: () => p.value!.regra.canal, set: (v: CanalPesquisa) => void guardar({ canal: v }) })
const opcoesCanal = computed(() => {
  const todas: { valor: CanalPesquisa; rotulo: string }[] = [{ valor: 'email', rotulo: 'e-mail' }, { valor: 'whatsapp', rotulo: 'WhatsApp' }, { valor: 'whatsapp_e_email', rotulo: 'WhatsApp e e-mail' }]
  return p.value?.tem_whatsapp ? todas : todas.filter((c) => c.valor === 'email' || c.valor === canal.value)
})
const vezes = computed({ get: () => p.value!.regra.lembretes, set: (v: number) => void guardar({ lembretes: v }) })
const opcoesVezes = [{ valor: 0, rotulo: 'não lembro' }, { valor: 1, rotulo: 'lembro uma vez' }, { valor: 2, rotulo: 'lembro até 2 vezes' }, { valor: 3, rotulo: 'lembro até 3 vezes' }]
const travada = computed(() => !p.value?.pode_mudar || guardando.value)

/** Fora do automático: o que acontece e o que fazer. */
const parada = computed<{ frase: string; acao: { rotulo: string; rota: string } | null }>(() => {
  const muda = !!p.value?.pode_mudar
  if (p.value?.estado === 'manual') {
    return { frase: 'As pesquisas só saem quando você manda.', acao: muda ? { rotulo: 'Deixar no automático', rota: '/configuracoes/envios' } : sessao.pode('envios.disparar') ? { rotulo: 'Mandar agora', rota: '/envios' } : null }
  }
  if (p.value?.estado === 'desligado') return { frase: 'A pesquisa está desligada.', acao: muda ? { rotulo: 'Ligar a pesquisa', rota: '/configuracoes/envios' } : null }
  return { frase: p.value?.falta?.mensagem ?? 'As pesquisas estão paradas.', acao: sessao.admin ? (p.value?.falta?.acao ?? null) : null }
})

/** "Hoje saem uma pesquisa e três lembretes. De cada dez clientes, seis respondem." */
const embaixo = computed(() => {
  const x = p.value
  if (!x || x.estado !== 'ligado') return ''
  const partes = x.sai ? [x.sai.pesquisas ? `${porExtenso(x.sai.pesquisas, true)} ${plural(x.sai.pesquisas, 'pesquisa', 'pesquisas')}` : '', x.sai.lembretes ? `${porExtenso(x.sai.lembretes)} ${plural(x.sai.lembretes, 'lembrete', 'lembretes')}` : ''].filter(Boolean) : []
  const saem = x.sai ? `${maiuscula(daquiA(x.hoje, x.sai.em))} ${plural(x.sai.pesquisas + x.sai.lembretes, 'sai', 'saem')} ${partes.join(' e ')}.` : ''
  const dez = Math.round((x.respostas.percentual ?? 0) / 10)
  return [saem, x.respostas.convidados >= 10 && dez ? `De cada dez clientes, ${porExtenso(dez)} ${plural(dez, 'responde', 'respondem')}.` : ''].filter(Boolean).join(' ')
})
</script>

<template>
  <div class="c pt-7" data-pesquisa>
    <div v-if="p" class="c-coluna">
      <template v-if="p.pergunta">
        <p class="text-[var(--sombra)]">É isto que o seu cliente vê.<template v-if="tipo"> Experimente.</template></p>
        <h1 class="c-t1 mx-auto mt-[26px] max-w-[460px]" :class="{ longa: p.pergunta.texto.length > 80 }" data-titulo>{{ p.pergunta.texto }}</h1>
        <template v-if="tipo">
          <Cara class="mx-auto mt-[34px]" :humor="daNota(nota, tipo)" laranja :lado="148" data-cara-da-nota />
          <div class="escala" :class="{ curta: tipo === 'csat' }" role="group" aria-label="Experimente uma nota" @mouseleave="prova = null">
            <button v-for="n in escala" :key="n" type="button" :class="{ foi: n === nota }" :aria-pressed="n === nota" :data-nota="n" @click="(dada = n), (prova = null)" @mouseenter="prova = n">{{ n }}</button>
          </div>
        </template>
        <p v-if="sessao.pode('formularios.editar')" class="mt-6"><RouterLink :to="`/formularios/${p.pergunta.formulario_id}`" class="c-palavra text-[14.5px] !text-[var(--sombra)]" data-mudar-pergunta>Mudar a pergunta</RouterLink></p>
      </template>
      <h1 v-else class="c-t1" data-titulo>Falta escolher a pesquisa.</h1>

      <p v-if="p.estado === 'ligado'" class="regra" data-regra>
        Seus clientes recebem a pergunta <Palavra v-model="dias" rotulo="De quanto em quanto tempo" :opcoes="opcoesDias" :desabilitado="travada" />, {{ canal === 'whatsapp' ? 'pelo' : 'por' }}
        <span class="whitespace-nowrap"><Palavra v-model="canal" rotulo="Por onde vai" :opcoes="opcoesCanal" :desabilitado="travada" />.</span> Quem não responde, eu
        <span class="whitespace-nowrap"><Palavra v-model="vezes" rotulo="Quantos lembretes" :opcoes="opcoesVezes" :desabilitado="travada" />.</span>
      </p>
      <template v-else>
        <p class="regra" data-regra>{{ parada.frase }}</p>
        <p v-if="parada.acao" class="mt-7"><RouterLink :to="parada.acao.rota" class="c-botao c-leve" data-resolver>{{ parada.acao.rotulo }}</RouterLink></p>
      </template>
      <p class="c-leg !mt-3.5 min-h-[21px]" role="status" data-embaixo><template v-if="guardou">Guardado. </template>{{ embaixo }}</p>
    </div>
    <Esperando v-else-if="!erro" />
    <p v-else role="alert" class="c-coluna c-fala">{{ erro }} <button type="button" class="c-liga" @click="ler">Tentar de novo</button></p>
    <MaisDetalhes v-if="p" lugar="pesquisas" class="!mt-14" />
  </div>
</template>

<style scoped>
.longa { max-width: 500px; font-size: 25px; line-height: 32px; letter-spacing: -0.025em; }
.escala { display: flex; justify-content: space-between; width: min(100%, 528px); margin: 26px auto 0; }
.curta { width: min(100%, 270px); }
.escala button { flex: 1; max-width: 46px; height: 46px; border-radius: 50%; font-weight: 600; color: var(--sombra); transition: background 0.2s, color 0.2s; }
.escala button:hover { background: var(--nevoa); color: var(--tinta); }
.escala .foi, .escala .foi:hover { background: var(--tinta); color: var(--fundo); }
.regra { max-width: 520px; margin: 64px auto 0; font-size: 20px; line-height: 31px; letter-spacing: -0.012em; text-wrap: balance; }
@media (max-width: 719.98px) {
  .escala:not(.curta) button { height: 34px; font-size: 15px; }
  .regra { margin-top: 48px; font-size: 18.5px; line-height: 29px; }
}
</style>
