<script setup lang="ts">
// O cliente encostou no ímã: três carinhas, umas palavras se quiser, e pronto. Nada além do nome da empresa, do cliente e do
// primeiro nome de quem cuida dele aparece aqui.
import { computed, nextTick, onMounted, ref } from 'vue'
import { ApiError } from '@/api/erros'
import { publicoApi, type CaraDoToque, type PaginaDoIma } from '@/api/publico'
import Cara from '@/modulos/cara/Cara.vue'

const codigo = (() => {
  const m = window.location.pathname.match(/^\/t\/([^/?#]+)/)
  try {
    return m ? decodeURIComponent(m[1]!) : ''
  } catch {
    return ''
  }
})()
type Passo = 'abrindo' | 'escolher' | 'escrever' | 'pronto' | 'invalido' | 'erro'
const passo = ref<Passo>('abrindo')
const p = ref<PaginaDoIma | null>(null)
const mensagem = ref('')
const titulo = ref<HTMLElement | null>(null)

const CARAS: { chave: CaraDoToque; rotulo: string; humor: number }[] = [
  { chave: 'feliz', rotulo: 'Tudo certo', humor: 1 },
  { chave: 'neutro', rotulo: 'Mais ou menos', humor: 0 },
  { chave: 'triste', rotulo: 'Algo deu errado', humor: -1 },
]
const cara = ref<CaraDoToque>('feliz')
const escolhida = computed(() => CARAS.find((c) => c.chave === cara.value)!)
const texto = ref('')
const nome = ref('')
const mandando = ref(false)

const HORA = new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Sao_Paulo', hour: 'numeric', minute: '2-digit' })
/** "O seu recado das 15h40 já chegou." */
const recebido = computed(() => {
  if (!p.value?.recebido_em) return ''
  const [h, m] = HORA.format(new Date(p.value.recebido_em)).split(':')
  const hora = `${Number(h)}h${m === '00' ? '' : m}`
  return `O seu recado ${Number(h) === 1 ? 'da' : 'das'} ${hora} já chegou.${p.value.quem ? ` ${p.value.quem} vai falar com você.` : ''}`
})

async function ir(novo: Passo) {
  passo.value = novo
  await nextTick()
  window.scrollTo?.({ top: 0 })
  titulo.value?.focus({ preventScroll: true })
}
async function abrir() {
  mensagem.value = ''
  if (!codigo) return void ir('invalido')
  try {
    p.value = await publicoApi.ima(codigo)
    document.title = p.value.conta
    void ir('escolher')
  } catch (e) {
    void ir(e instanceof ApiError && e.status === 404 ? 'invalido' : 'erro')
  }
}
onMounted(abrir)

function escolher(c: CaraDoToque) {
  cara.value = c
  mensagem.value = ''
  navigator.vibrate?.(12)
  void ir('escrever')
}
async function mandar() {
  if (mandando.value) return
  mandando.value = true
  mensagem.value = ''
  try {
    const r = await publicoApi.tocar(codigo, { cara: cara.value, texto: texto.value.trim() || undefined, nome: nome.value.trim() || undefined })
    if (p.value) p.value = { ...p.value, quem: r.quem }
    texto.value = ''
    void ir('pronto')
  } catch (e) {
    if (e instanceof ApiError && e.status === 404) return void ir('invalido')
    mensagem.value = e instanceof ApiError && e.status !== 0 && e.status < 500 ? e.mensagem : 'Não saiu. Confira a sua internet e tente de novo.'
  } finally {
    mandando.value = false
  }
}
const deNovo = () => {
  if (p.value && cara.value !== 'feliz') p.value = { ...p.value, recebido_em: new Date().toISOString() }
  void ir('escolher')
}
</script>

<template>
  <main class="c pagina" data-toque :data-passo="passo">
    <header v-if="p" class="empresa">
      <img v-if="p.logo_url" :src="p.logo_url" :alt="p.conta" />
      <p v-else>{{ p.conta }}</p>
    </header>

    <section v-if="passo === 'escolher' && p" class="c-chega meio">
      <p class="c-sub">{{ p.cliente }}</p>
      <h1 ref="titulo" tabindex="-1" class="c-t1">Como foi com a gente?</h1>
      <div class="caras">
        <button v-for="c in CARAS" :key="c.chave" type="button" :data-cara="c.chave" @click="escolher(c.chave)">
          <Cara :humor="c.humor" :lado="96" :semente="c.humor + 2" /><span>{{ c.rotulo }}</span>
        </button>
      </div>
      <p v-if="recebido" class="c-leg recebido" data-recebido>{{ recebido }}</p>
    </section>

    <form v-else-if="passo === 'escrever' && p" class="c-chega meio" @submit.prevent="mandar">
      <button type="button" class="outra" aria-label="Escolher outra carinha" @click="ir('escolher')"><Cara :humor="escolhida.humor" laranja :lado="104" /></button>
      <h1 ref="titulo" tabindex="-1" class="c-t1">{{ { feliz: 'Que bom!', neutro: 'O que dá para melhorar?', triste: 'O que aconteceu?' }[cara] }}</h1>
      <label class="recado"><span class="so-voz">O seu recado</span><textarea v-model="texto" rows="3" maxlength="2000" :placeholder="cara === 'feliz' ? 'Quer dizer alguma coisa? Só se quiser.' : 'Conte em poucas palavras, só se quiser.'" data-texto /></label>
      <label class="nome"><span class="so-voz">O seu nome</span><input v-model="nome" type="text" maxlength="80" autocomplete="given-name" placeholder="Seu nome, se quiser" data-nome /></label>
      <p v-if="mensagem" role="alert" class="falha">{{ mensagem }}</p>
      <button type="submit" class="c-botao" :disabled="mandando" data-mandar>{{ mandando ? 'Mandando' : p.quem ? `Avisar ${p.quem}` : 'Mandar' }}</button>
    </form>

    <section v-else-if="passo === 'pronto' && p" class="c-chega meio" role="status">
      <Cara class="grande" humor="pisca" laranja :lado="104" />
      <h1 ref="titulo" tabindex="-1" class="c-t1">{{ p.quem ? `Pronto. ${p.quem} já sabe.` : 'Pronto. Já recebemos.' }}</h1>
      <p class="c-fala">{{ cara === 'feliz' ? 'Obrigado por contar!' : 'Obrigado por contar. Assim dá tempo de resolver.' }}</p>
      <p class="de-novo"><button type="button" class="c-palavra" data-de-novo @click="deNovo">Falar de outra coisa</button></p>
    </section>

    <section v-else-if="passo === 'invalido' || passo === 'erro'" class="c-chega meio">
      <Cara class="grande" humor="dormindo" :lado="104" />
      <h1 ref="titulo" tabindex="-1" class="c-t1">{{ passo === 'erro' ? 'Não consegui abrir.' : 'Este ímã não vale mais.' }}</h1>
      <p class="c-fala">{{ passo === 'erro' ? 'Confira a sua internet.' : 'Peça um novo a quem atende você.' }}</p>
      <p v-if="passo === 'erro'" class="de-novo"><button type="button" class="c-botao" @click="abrir">Tentar de novo</button></p>
    </section>

    <footer v-if="p?.mencao_toqqi" class="feito"><a :href="p.mencao_toqqi.url" target="_blank" rel="noopener">{{ p.mencao_toqqi.texto }}</a></footer>
  </main>
</template>

<style scoped>
.pagina { display: flex; flex-direction: column; min-height: 100dvh; padding: 0 20px; background: var(--fundo); text-align: center; }
.empresa { display: flex; align-items: center; justify-content: center; min-height: 72px; padding-top: 14px; font-size: 17px; font-weight: 700; letter-spacing: -0.015em; }
.empresa img { max-width: 180px; max-height: 44px; object-fit: contain; }
.meio { display: flex; flex: 1; flex-direction: column; align-items: center; justify-content: center; width: min(100%, 460px); margin: 0 auto; padding: 16px 0 40px; }
h1 { outline: none !important; }
.caras { display: flex; justify-content: center; gap: clamp(8px, 3vw, 28px); width: 100%; margin-top: 38px; }
.caras button { display: flex; flex-direction: column; align-items: center; gap: 14px; width: 108px; border-radius: 28px; font-size: 15px; line-height: 20px; font-weight: 600; }
.caras .rosto { width: min(96px, 26vw); height: auto; transition: transform 0.25s var(--anda); }
.caras button:hover .rosto { transform: scale(1.06); }
.caras button:active .rosto { transform: scale(0.92); }
.caras button:active .rosto { --pele: var(--coral); --traco: #fff; }
.recebido { margin-top: 34px; }
.outra { margin-bottom: 18px; border-radius: 50% !important; }
.grande { margin-bottom: 18px; }
.recado { display: block; width: 100%; margin-top: 24px; padding: 18px 22px; border-radius: 28px 28px 8px; background: var(--rosa); text-align: left; }
.recado:focus-within, .nome:focus-within { box-shadow: 0 0 0 2.5px var(--coral); }
.recado textarea { display: block; width: 100%; font-size: 17px; line-height: 26px; resize: none; outline: none !important; }
.nome { display: block; width: 100%; margin-top: 10px; padding: 0 22px; border-radius: 999px; background: var(--nevoa); text-align: left; }
.nome input { width: 100%; height: 52px; font-size: 16px; outline: none !important; }
.recado textarea::placeholder, .nome input::placeholder { color: var(--sombra); opacity: 1; }
.falha { margin-top: 16px; font-weight: 700; color: #c62f10; }
:global(.dark) .falha { color: #ff9c84; }
.c-botao { margin-top: 26px; }
.c-botao:disabled { opacity: 0.6; }
.de-novo { margin-top: 26px; }
.de-novo .c-palavra { min-height: 44px; }
.so-voz { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
.feito { padding: 0 0 calc(18px + env(safe-area-inset-bottom)); font-size: 13.5px; color: var(--sombra); }
.feito a { display: inline-flex; align-items: center; min-height: 44px; }
.feito a:hover { color: var(--tinta); }
</style>
