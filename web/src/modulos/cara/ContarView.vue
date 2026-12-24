<script setup lang="ts">
// Contar uma notícia difícil (docs/api-conversas.md): o que é, numa frase que se muda no lugar; quem já pode ser avisado, para
// quem ligar e quem ainda não deve ouvir, com a mensagem de cada um; e o botão que começa.
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ApiError, conversasApi, mensagemDoErro, pontesApi, type ClienteEnsaio, type ConversaNaLista, type Ensaio, type GrupoNoticia, type Noticia, type TipoNoticia } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { primeiroNome } from '@/modulos/decisoes/logica'
import BalaoDeTexto from './BalaoDeTexto.vue'
import Cara from './Cara.vue'
import DiaNaFrase from './DiaNaFrase.vue'
import Esperando from './Esperando.vue'
import NumeroNaFrase from './NumeroNaFrase.vue'
import Palavra from './Palavra.vue'
import Rostos from './Rostos.vue'
import Volta from './Volta.vue'
import { aMais, antesDeComecar, ATRASOS, canalNoGrupo, cuidado, GRUPOS, humorDe, NOTICIAS, opcoesDeGrupo, porqueEsperar, PORQUES, quantos, resumoDaConversa, saudacaoDe } from './contar'
import { dataDe, diasAtras, noCalendario, noDia, nomesCurtos, plural, porExtenso, quantoCompra, reais } from './frases'
import { raioDe } from './turma'

const rota = useRoute()
const router = useRouter()
const sessao = useSessaoStore()
const tipo = computed(() => NOTICIAS.find((n) => n.tipo === rota.query.tipo)?.tipo ?? null)

// ---- o que a tela sabe ----
const e = shallowRef<Ensaio | null>(null)
const lendo = ref(false)
const erro = ref<string | null>(null)
const texto = ref('')
const roteiro = ref('')
/** Quem a pessoa passou para outro grupo. */
const mudados = ref<Record<number, GrupoNoticia>>({})
const escolhido = ref<Record<GrupoNoticia, number | null>>({ avisar: null, ligar: null, esperar: null })
const confirmando = ref(false)
let vez = 0

// ---- as conversas de antes ----
const antes = shallowRef<{ hoje: string; conversas: ConversaNaLista[] } | null>(null)
const CABEM = 5
onMounted(async () => {
  antes.value = await conversasApi.listar().catch(() => null)
})

// ---- a notícia ----
const hojeDaqui = () => new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date())
const iso = (d: Date) => d.toISOString().slice(0, 10)
const hoje = hojeDaqui()
/** O dia 1º do mês que vem ou, se falta menos de dez dias, o do outro: dá tempo de avisar. */
function proximoMes(): string {
  const d = dataDe(hoje, -10)
  return iso(new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1)))
}
const n = reactive({
  percentual: 6, a_partir: proximoMes(), motivo: 'fornecedor' as string, dia: hoje, dias: 1, sai: Number(rota.query.sai) || 0, entra: 0, escrito: '',
  para: 'todos' as 'todos' | 'semana', por_onde: 'email' as 'email' | 'whatsapp',
})
const equipe = ref<{ id: number; nome: string }[]>([])
const equipeLida = ref(false)
const curtos = computed(() => nomesCurtos(equipe.value))
const nomes = computed(() => equipe.value.map((p) => ({ valor: p.id, rotulo: curtos.value.get(p.id)! })))
const nomeDe = (id: number) => curtos.value.get(id) ?? ''
watch(
  tipo,
  async (t) => {
    e.value = null
    erro.value = null
    confirmando.value = false
    mudados.value = {} // outra notícia: os grupos começam de novo
    escolhido.value = { avisar: null, ligar: null, esperar: null }
    if (t === 'preco' || t === 'atraso') n.motivo = PORQUES[t][0]!.valor
    n.para = t === 'atraso' ? 'semana' : 'todos'
    if (t !== 'vendedor' || equipe.value.length) return
    try {
      const p = await pontesApi.ver()
      equipe.value = p.equipe
      equipeLida.value = true
      const quem = p.pessoas.filter((x) => x.total.clientes)
      if (!equipe.value.some((x) => x.id === n.sai)) n.sai = quem[0]?.id ?? 0
      n.entra = equipe.value.find((x) => x.id !== n.sai)?.id ?? 0
    } catch (x) {
      erro.value = mensagemDoErro(x)
    }
  },
  { immediate: true },
)
// quem sai e quem entra são pessoas diferentes
watch(() => n.sai, (s) => s === n.entra && (n.entra = equipe.value.find((x) => x.id !== s)?.id ?? 0))
watch(() => n.entra, (s) => s === n.sai && (n.sai = equipe.value.find((x) => x.id !== s)?.id ?? 0))

/** O pedido à API, ou null enquanto falta dizer alguma coisa. */
const pedido = computed<Noticia | null>(() => {
  const comum = { por_onde: n.por_onde, para: n.para }
  const motivo = (n.motivo || null) as Noticia['motivo']
  switch (tipo.value) {
    case 'preco':
      return { tipo: 'preco', percentual: n.percentual, a_partir: n.a_partir, motivo, ...comum }
    case 'atraso':
      return { tipo: 'atraso', dia: n.dia, dias: n.dias, motivo, ...comum }
    case 'vendedor':
      return n.sai && n.entra ? { tipo: 'vendedor', sai_id: n.sai, entra_id: n.entra, ...comum } : null
    case 'outra':
      return n.escrito.trim().length >= 10 ? { tipo: 'outra', escrito: n.escrito.trim(), ...comum } : null
    default:
      return null
  }
})

// ---- os grupos e os textos, a cada mudança ----
async function ler() {
  const p = pedido.value
  const meu = ++vez
  if (!p) return void (lendo.value = false)
  lendo.value = true
  try {
    const r = await conversasApi.ensaiar(p)
    if (meu !== vez) return
    // o texto que a pessoa escreveu fica, enquanto a notícia for a mesma
    if (!e.value || texto.value === e.value.texto || r.texto !== e.value.texto) texto.value = r.texto
    if (!e.value || roteiro.value === e.value.roteiro || r.roteiro !== e.value.roteiro) roteiro.value = r.roteiro
    e.value = r
    erro.value = null
  } catch (x) {
    if (meu === vez) erro.value = x instanceof ApiError && x.campos ? (Object.values(x.campos)[0] ?? x.mensagem) : mensagemDoErro(x)
  } finally {
    if (meu === vez) lendo.value = false
  }
}
let espera: ReturnType<typeof setTimeout> | undefined
watch(pedido, () => {
  confirmando.value = false
  clearTimeout(espera)
  espera = setTimeout(ler, e.value ? 260 : 0)
}, { immediate: true, deep: true })
onBeforeUnmount(() => {
  clearTimeout(espera)
  vez++
})

const clientes = computed(() => (e.value?.clientes ?? []).map((c) => {
  const grupo = mudados.value[c.id] ?? c.grupo
  return grupo === c.grupo ? c : { ...c, grupo, motivo: grupo === 'esperar' ? (c.motivo === 'pesa' ? null : c.motivo) : c.motivo, canal: canalNoGrupo(c, grupo, n.por_onde) }
}))
const doGrupo = (g: GrupoNoticia) => clientes.value.filter((c) => c.grupo === g)
const secoes = computed(() => GRUPOS.map((g) => ({ grupo: g, quem: doGrupo(g) })).filter((s) => s.quem.length))
/** O tamanho de cada carinha, na mesma régua nos três grupos: quem compra mais aparece maior. */
const raio = computed(() => raioDe(clientes.value.map((c) => c.por_mes), 22, 36))
/** O cliente de cada grupo que está à mostra. */
const aMostra = (g: GrupoNoticia): ClienteEnsaio => doGrupo(g).find((c) => c.id === escolhido.value[g]) ?? doGrupo(g)[0]!
const quemFala = (c: ClienteEnsaio) => primeiroNome(tipo.value === 'vendedor' ? nomeDe(n.entra) : c.responsavel?.nome) || e.value!.eu
const passar = (c: ClienteEnsaio, g: GrupoNoticia) => {
  mudados.value = { ...mudados.value, [c.id]: g }
  escolhido.value = { ...escolhido.value, [g]: c.id }
}
const pesam = computed(() => doGrupo('ligar').filter((c) => c.motivo === 'pesa').length)
const subLigar = computed(() => {
  const total = doGrupo('ligar').length
  if (pesam.value === total) return `${quantos(total)}, ${plural(total, 'o que mais compra', 'os que mais compram')}`
  return doGrupo('ligar').some((c) => c.motivo && !['pesa', 'pedido'].includes(c.motivo)) ? `${quantos(total)}: ${pesam.value ? 'quem mais compra e ' : ''}quem pede mais cuidado` : quantos(total)
})
const ganho = computed(() => (tipo.value === 'preco' ? aMais(clientes.value, n.percentual) : null))
const fora = computed(() => {
  const r = e.value
  if (!r) return ''
  const partes = [
    r.sem_contato.total ? `${r.sem_contato.total <= 2 ? r.sem_contato.nomes.slice(0, 2).join(' e ') : quantos(r.sem_contato.total)} ${plural(r.sem_contato.total, 'ficou', 'ficaram')} de fora: falta um telefone ou e-mail.` : '',
    r.antigos ? `${r.antigos === 1 ? 'Um cliente que não compra há mais de quatro meses ficou' : `Outros ${r.antigos.toLocaleString('pt-BR')}, que não compram há mais de quatro meses, ficaram`} de fora.` : '',
  ]
  return partes.filter(Boolean).join(' ')
})

// ---- começar ----
const emails = computed(() => doGrupo('avisar').filter((c) => c.canal === 'email').length)
const comecando = ref(false)
const botaoSim = ref<HTMLButtonElement | null>(null)
async function perguntar(v: boolean) {
  confirmando.value = v
  await nextTick()
  if (v) botaoSim.value?.focus({ preventScroll: true })
}
async function comecar() {
  const p = pedido.value
  if (!p || !e.value || comecando.value) return
  comecando.value = true
  try {
    const c = await conversasApi.comecar({ ...p, texto: texto.value.trim() || undefined, roteiro: roteiro.value.trim() || undefined, grupos: mudados.value })
    void router.replace(`/contar/${c.id}`)
  } catch (x) {
    erro.value = x instanceof ApiError && x.campos ? (Object.values(x.campos)[0] ?? x.mensagem) : mensagemDoErro(x)
    confirmando.value = false
  } finally {
    comecando.value = false
  }
}
const escolherTipo = (t: TipoNoticia) => router.push({ query: { tipo: t } })
const maxDia = (dias: number) => iso(dataDe(hoje, -dias))
const semPorque = (s: string) => noDia(hoje, diasAtras(hoje, s)).replace(/^(em|n[ao]) /, '')
</script>

<template>
  <div class="c" data-contar>
    <!-- o que é -->
    <div v-if="!tipo" class="c-coluna">
      <Volta para="/clientes" />
      <Cara class="mx-auto mt-6" :humor="0" :lado="104" :semente="3" />
      <h1 class="c-t1 mt-5" data-titulo>O que você precisa contar?</h1>
      <p class="c-fala">Nem todo cliente pode ouvir agora. Eu separo quem já pode, escrevo as mensagens e depois mostro quem continuou comprando.</p>
      <div class="tipos">
        <button v-for="x in NOTICIAS" :key="x.tipo" type="button" class="tipo" :data-noticia="x.tipo" @click="escolherTipo(x.tipo)">{{ x.rotulo }}</button>
      </div>
      <section v-if="antes?.conversas.length" class="pt-[72px]" aria-labelledby="ja-contei" data-conversas>
        <h2 id="ja-contei" class="c-t2">Você já contou</h2>
        <ul class="mt-5 flex flex-col gap-5">
          <li v-for="c in antes.conversas.slice(0, CABEM)" :key="c.id">
            <RouterLink :to="`/contar/${c.id}`" class="font-bold text-balance hover:underline">{{ c.frase }}</RouterLink>
            <p class="c-leg !mt-0.5">{{ resumoDaConversa(c, antes.hoje) }}</p>
          </li>
        </ul>
      </section>
    </div>

    <!-- a notícia, numa frase que se muda no lugar -->
    <div v-else class="c-coluna">
      <Volta para="/contar" />
      <h1 v-if="tipo === 'preco'" class="c-t1 frase" data-titulo>O preço sobe <span class="whitespace-nowrap"><NumeroNaFrase v-model="n.percentual" rotulo="Quanto o preço sobe, em %" />%</span> a partir de <DiaNaFrase v-model="n.a_partir" rotulo="Desde quando" :texto="noCalendario(hoje, diasAtras(hoje, n.a_partir))" :min="hoje" :max="maxDia(365)" /></h1>
      <h1 v-else-if="tipo === 'atraso'" class="c-t1 frase" data-titulo>A entrega de <DiaNaFrase v-model="n.dia" rotulo="A entrega de que dia" :texto="semPorque(n.dia)" :min="hoje" :max="maxDia(59)" /> atrasa <Palavra v-model="n.dias" rotulo="Quanto atrasa" :opcoes="ATRASOS" /></h1>
      <template v-else-if="tipo === 'vendedor'">
        <h1 v-if="equipe.length > 1" class="c-t1 frase" data-titulo><Palavra v-model="n.entra" rotulo="Quem passa a cuidar" :opcoes="nomes" /> cuida dos clientes de <Palavra v-model="n.sai" rotulo="Quem deixou de cuidar" :opcoes="nomes" /></h1>
        <template v-else-if="equipeLida">
          <h1 class="c-t1 frase" data-titulo>Quem vai cuidar desses clientes?</h1>
          <p class="c-fala">Preciso de quem saiu e de quem entrou. Depois eu apresento a pessoa nova a cada cliente.</p>
          <p class="mt-7"><RouterLink to="/contatos?aba=responsaveis" class="c-botao c-leve">Adicionar</RouterLink></p>
        </template>
      </template>
      <template v-else>
        <h1 class="c-t1 frase" data-titulo>O que aconteceu?</h1>
        <BalaoDeTexto v-model="n.escrito" class="mt-6" rotulo="A notícia" dica="Escreva como você contaria a um cliente. Por exemplo: de 24 de dezembro a 2 de janeiro, não vamos entregar." />
      </template>

      <p v-if="tipo === 'preco' || tipo === 'atraso'" class="c-fala !mt-3" data-porque><Palavra v-model="n.motivo" rotulo="Por quê" :opcoes="PORQUES[tipo]" /></p>
      <p v-if="tipo === 'atraso' || tipo === 'outra'" class="c-leg" data-para>Vou contar a <Palavra v-model="n.para" rotulo="A quem contar" :opcoes="[{ valor: 'todos', rotulo: 'todos os clientes' }, { valor: 'semana', rotulo: 'quem comprou nesta semana' }]" />.</p>
      <p v-if="erro" role="alert" class="mt-5 font-bold text-erro">{{ erro }}</p>
      <Esperando v-if="(lendo && !e) || (tipo === 'vendedor' && !equipeLida && !erro)" />

      <div v-if="e && pedido" :class="{ 'opacity-60': lendo }" class="transition-opacity" :aria-busy="lendo">
        <p v-if="!clientes.length" class="c-fala !mt-10" data-ninguem>{{ n.para === 'semana' ? 'Ninguém comprou nesta semana.' : tipo === 'vendedor' ? `${nomeDe(n.sai)} não cuida de nenhum cliente que dê para avisar.` : 'Ainda não há clientes para avisar.' }}</p>

        <section v-for="s in secoes" :key="s.grupo" class="grupo" :aria-labelledby="`grupo-${s.grupo}`" :data-grupo="s.grupo">
          <h2 :id="`grupo-${s.grupo}`" class="c-t2">{{ { avisar: 'Pode avisar', ligar: 'Ligue você', esperar: 'Ainda não' }[s.grupo] }}</h2>
          <p class="c-sub">
            <template v-if="s.grupo === 'avisar'">{{ quantos(s.quem.length) }}, <Palavra v-model="n.por_onde" rotulo="Por onde avisar" :opcoes="[{ valor: 'email', rotulo: 'por e-mail' }, { valor: 'whatsapp', rotulo: 'pelo WhatsApp' }]" /></template>
            <template v-else-if="s.grupo === 'ligar'">{{ subLigar }}</template>
            <template v-else>{{ quantos(s.quem.length) }}</template>
          </p>
          <Rostos :model-value="aMostra(s.grupo).id" class="mt-5" :rostos="s.quem.map((c) => ({ id: c.id, nome: c.nome, humor: humorDe(c), valor: c.por_mes, lado: Math.round(raio(c.por_mes) * 2) }))" :laranja="s.grupo === 'esperar'" :rotulo="quantos(s.quem.length)" @update:model-value="(id) => (escolhido = { ...escolhido, [s.grupo]: id })" />
          <div class="mt-5" aria-live="polite">
            <template v-if="s.grupo === 'esperar'">
              <p class="c-fala !mt-0" data-porque-esperar>{{ porqueEsperar(aMostra('esperar'), primeiroNome(aMostra('esperar').contato.nome), e.hoje) }}</p>
              <p class="c-leg"><RouterLink :to="`/contatos/empresas/${aMostra('esperar').id}`" class="font-bold hover:underline">{{ aMostra('esperar').nome }}</RouterLink><template v-if="aMostra('esperar').por_mes">, {{ quantoCompra(aMostra('esperar').por_mes, aMostra('esperar').motivo === 'parou') }}</template></p>
            </template>
            <template v-else>
              <BalaoDeTexto v-if="s.grupo === 'avisar'" v-model="texto" :antes="saudacaoDe(aMostra('avisar').canal ?? 'email', primeiroNome(aMostra('avisar').contato.nome), quemFala(aMostra('avisar')), e.conta)" rotulo="A mensagem que vai para todos deste grupo" />
              <BalaoDeTexto v-else v-model="roteiro" :antes="saudacaoDe('ligacao', primeiroNome(aMostra('ligar').contato.nome), quemFala(aMostra('ligar')), e.conta)" rotulo="O que dizer ao telefone" />
              <p class="c-leg"><RouterLink :to="`/contatos/empresas/${aMostra(s.grupo).id}`" class="font-bold hover:underline">{{ aMostra(s.grupo).nome }}</RouterLink><template v-if="aMostra(s.grupo).por_mes">, {{ quantoCompra(aMostra(s.grupo).por_mes) }}</template><template v-if="s.grupo === 'ligar' && cuidado(aMostra('ligar'), e.hoje)">. {{ cuidado(aMostra('ligar'), e.hoje) }}</template></p>
            </template>
            <p class="c-leg !mt-1">Com este, melhor <Palavra :model-value="s.grupo" rotulo="O que fazer com este cliente" :opcoes="opcoesDeGrupo(aMostra(s.grupo), n.por_onde)" @update:model-value="(g) => passar(aMostra(s.grupo), g as GrupoNoticia)" />.</p>
          </div>
        </section>

        <p v-if="fora" class="c-leg !mt-10" data-de-fora>{{ fora }}</p>
        <div v-if="ganho && (ganho.agora || ganho.depois)" class="mt-14" data-a-mais>
          <p class="c-t1">{{ reais(ganho.agora) }} a mais por mês</p>
          <p class="c-sub text-balance">se ninguém sair{{ ganho.depois ? `, e mais ${reais(ganho.depois)} quando ${doGrupo('esperar').length === 1 ? 'o outro puder' : `os outros ${porExtenso(doGrupo('esperar').length)} puderem`} ouvir` : '' }}.</p>
        </div>

        <div v-if="clientes.length" class="acoes" data-comecar-area>
          <template v-if="!confirmando">
            <button type="button" class="c-botao" :disabled="lendo || !sessao.pode('decisoes.aceitar') || clientes.length === doGrupo('esperar').length" data-comecar @click="perguntar(true)">{{ emails ? `Avisar ${quantos(emails)}` : 'Começar' }}</button>
          </template>
          <template v-else>
            <p class="w-full text-balance" data-confirma>{{ antesDeComecar(e, emails, clientes.length - doGrupo('esperar').length === emails, tipo === 'vendedor' ? { quem: nomeDe(n.entra), no_lugar: nomeDe(n.sai) } : null) }}</p>
            <button ref="botaoSim" type="button" class="c-botao" :disabled="comecando" data-confirmar @click="comecar">{{ comecando ? 'Avisando' : emails ? 'Pode mandar' : 'Vamos' }}</button>
            <button type="button" class="calmo" :disabled="comecando" @click="perguntar(false)">Voltar</button>
          </template>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.frase { margin-top: 28px; }
.tipos { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px; margin-top: 34px; }
.tipo { height: 58px; padding: 0 26px; border-radius: 999px; background: var(--nevoa); font-size: 17px; font-weight: 700; letter-spacing: -0.012em; transition: transform 0.2s, background 0.2s, color 0.2s; }
.tipo:hover { background: var(--coral); color: #fff; transform: scale(1.03); }
.grupo { padding-top: 56px; }
.acoes { position: sticky; bottom: calc(var(--abas) - 1px); z-index: 5; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 12px 26px; margin-top: 34px; padding: 14px 0; background: var(--fundo); }
.acoes .c-botao:disabled { opacity: 0.45; transform: none; }
.calmo { min-height: 44px; font-weight: 600; color: var(--sombra); transition: color 0.2s; }
.calmo:hover { color: var(--tinta); }
@media (max-width: 719.98px) {
  .grupo { padding-top: 46px; }
  .tipos { flex-direction: column; }
}
</style>
