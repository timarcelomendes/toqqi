/**
 * Comportamento da página do site (index.html na rota "/"): passos do "Como funciona", animação do resultado em reais,
 * tabela de comparação dos planos e o rótulo "Abrir o Toqqi" para quem já entrou.
 * Sem Vue: a página é HTML estático e funciona sem JavaScript (tudo aparece parado e completo).
 * Etapa 5g: depois de desenhar, busca os preços e limites de agora (GET /publico/planos, até 5 s) e troca cada
 * `[data-p]`; se falhar ou demorar, ficam os números do HTML (os padrões do código).
 */
// Fonte servida pelo próprio site, como no app (sem Google Fonts: o navegador não manda o IP a terceiros).
import '@fontsource/plus-jakarta-sans/latin-400.css'
import '@fontsource/plus-jakarta-sans/latin-500.css'
import '@fontsource/plus-jakarta-sans/latin-600.css'
import '@fontsource/plus-jakarta-sans/latin-700.css'
import '@fontsource/plus-jakarta-sans/latin-800.css'
import './site.css'
import { publicoApi } from '@/api/publico'
import {
  TEMPO_PLANOS_MS,
  formatarReais,
  proximoPasso,
  temSessao,
  textoNumeroSite,
  valorContador,
  valorPublico,
} from './logica'
import { guardarOrigem } from './origem'
import { TABELA_PADRAO, ajustarContatos, precoPersonalizado, type Tabela } from '@/utils/precos'

const INTERVALO_PASSOS = 5500
const RISCO = 262400

function reduzirMovimento(): boolean {
  try {
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches
  } catch {
    return false
  }
}

function lerSessao(): string | null {
  for (const nome of ['localStorage', 'sessionStorage'] as const) {
    try {
      const v = window[nome].getItem('toqqi.sessao')
      if (v) return v
    } catch {
      /* armazenamento bloqueado: segue como visitante */
    }
  }
  return null
}

/** Chama `fn` uma vez, quando `el` aparecer na tela (sem IntersectionObserver, na hora). */
function aoAparecer(el: Element, fn: () => void, limiar = 0.25): void {
  if (!('IntersectionObserver' in window)) {
    fn()
    return
  }
  const io = new IntersectionObserver(
    (entradas) => {
      if (entradas.some((e) => e.isIntersecting)) {
        io.disconnect()
        fn()
      }
    },
    { threshold: limiar },
  )
  io.observe(el)
}

function sessaoAberta(): void {
  if (!temSessao(lerSessao())) return
  const entrar = document.querySelector<HTMLAnchorElement>('[data-entrar]')
  if (entrar) {
    entrar.textContent = 'Abrir o Toqqi'
    entrar.href = '/inicio'
  }
}

function passos(calmo: boolean): void {
  const botoes = Array.from(document.querySelectorAll<HTMLButtonElement>('[data-passo]'))
  const cenas = Array.from(document.querySelectorAll<HTMLElement>('[data-cena]'))
  if (!botoes.length) return
  let atual = 1
  let timer: number | undefined

  const ativar = (n: number) => {
    atual = n
    for (const b of botoes) {
      const ativo = Number(b.dataset.passo) === n
      b.classList.toggle('ativo', ativo)
      b.setAttribute('aria-pressed', String(ativo))
      // Reinicia a barra de progresso do passo ativo.
      const barra = b.querySelector('.barra > span')
      if (ativo && barra) barra.replaceWith(barra.cloneNode())
    }
    // Mostrar a cena de novo (display) recomeça as animações dela.
    for (const c of cenas) c.hidden = Number(c.dataset.cena) !== n
  }
  const agendar = () => {
    if (timer) window.clearInterval(timer)
    if (calmo) return
    timer = window.setInterval(() => {
      if (document.hidden) return
      ativar(proximoPasso(atual, botoes.length))
    }, INTERVALO_PASSOS)
  }
  for (const b of botoes) {
    b.addEventListener('click', () => {
      ativar(Number(b.dataset.passo))
      agendar()
    })
  }
  agendar()
}

function retencao(calmo: boolean): void {
  const bloco = document.getElementById('retencao')
  const valor = document.querySelector<HTMLElement>('[data-risco]')
  if (!bloco || !valor || calmo) return
  if (typeof window.requestAnimationFrame !== 'function') {
    aoAparecer(bloco, () => bloco.classList.add('vis'))
    return
  }
  valor.textContent = formatarReais(0)
  aoAparecer(bloco, () => {
    bloco.classList.add('vis')
    let inicio: number | null = null
    const quadro = (t: number) => {
      if (inicio === null) inicio = t
      const k = Math.min(1, (t - inicio) / 1400)
      valor.textContent = formatarReais(valorContador(RISCO, k))
      if (k < 1) window.requestAnimationFrame(quadro)
    }
    window.requestAnimationFrame(quadro)
  })
}

function comparar(): void {
  const botao = document.querySelector<HTMLButtonElement>('[data-comparar]')
  const tabela = document.getElementById('tabela-planos')
  const fechado = document.querySelector<HTMLElement>('[data-rotulo-fechado]')
  const aberto = document.querySelector<HTMLElement>('[data-rotulo-aberto]')
  const seta = botao?.querySelector<HTMLElement>('.seta')
  if (!botao || !tabela || !fechado || !aberto) return
  botao.addEventListener('click', () => {
    const abrir = tabela.hidden
    tabela.hidden = !abrir
    botao.setAttribute('aria-expanded', String(abrir))
    fechado.hidden = abrir
    aberto.hidden = !abrir
    seta?.classList.toggle('virada', abrir)
  })
}

// ── Etapa 5k: calculadora do Personalizado ──────────────────────────────────
let tabelaCalc: Tabela = TABELA_PADRAO

function precoCalc(): void {
  const raiz = document.querySelector<HTMLElement>('[data-calc]')
  const campo = raiz?.querySelector<HTMLInputElement>('[data-calc-contatos]')
  const cota = raiz?.querySelector<HTMLSelectElement>('[data-calc-cota]')
  const saida = raiz?.querySelector<HTMLElement>('[data-calc-preco]')
  if (!campo || !cota || !saida) return
  const contatos = ajustarContatos(Number(campo.value), tabelaCalc)
  const c = precoPersonalizado(contatos, Number(cota.value), tabelaCalc)
  if (Number.isFinite(c)) saida.textContent = textoNumeroSite('planos.personalizado.preco', c / 100) ?? saida.textContent
}

function calculadora(): void {
  const raiz = document.querySelector<HTMLElement>('[data-calc]')
  const campo = raiz?.querySelector<HTMLInputElement>('[data-calc-contatos]')
  const cota = raiz?.querySelector<HTMLSelectElement>('[data-calc-cota]')
  if (!campo || !cota) return
  campo.addEventListener('input', precoCalc)
  campo.addEventListener('change', () => {
    campo.value = String(ajustarContatos(Number(campo.value), tabelaCalc))
    precoCalc()
  })
  cota.addEventListener('change', precoCalc)
  precoCalc()
}

/** A tabela do Personalizado de GET /publico/planos, se vier inteira (senão, a do código). */
function tabelaDoCorpo(corpo: unknown): Tabela | null {
  const t = typeof corpo === 'object' && corpo !== null ? (corpo as { personalizado?: unknown }).personalizado : null
  if (typeof t !== 'object' || t === null) return null
  const x = t as Partial<Tabela>
  if (!Array.isArray(x.faixas) || !Array.isArray(x.ia) || x.base === undefined || typeof x.passo !== 'number') return null
  return x as Tabela
}

/** Troca os números do HTML pelos de GET /publico/planos (o que não vier certo fica como está). */
function aplicarNumeros(corpo: unknown): void {
  const t = tabelaDoCorpo(corpo)
  if (t) {
    tabelaCalc = t
    precoCalc()
  }
  for (const el of Array.from(document.querySelectorAll<HTMLElement>('[data-p]'))) {
    const chave = el.dataset.p ?? ''
    const texto = textoNumeroSite(chave, valorPublico(corpo, chave), el.hasAttribute('data-p-maiuscula'))
    if (texto !== null && el.textContent !== texto) el.textContent = texto
  }
}

function numerosDosPlanos(): void {
  const controle = new AbortController()
  let expirou = false
  const prazo = window.setTimeout(() => {
    expirou = true
    controle.abort()
  }, TEMPO_PLANOS_MS)
  publicoApi
    .planos(controle.signal)
    .then((corpo) => {
      if (!expirou) aplicarNumeros(corpo)
    })
    .catch(() => {
      /* sem resposta: ficam os números do HTML */
    })
    .finally(() => window.clearTimeout(prazo))
}

guardarOrigem() // etapa 5i: de onde veio a visita (para o cadastro)
const calmo = reduzirMovimento()
if (!calmo) document.documentElement.classList.add('movimento')
sessaoAberta()
passos(calmo)
retencao(calmo)
comparar()
calculadora()
numerosDosPlanos()
