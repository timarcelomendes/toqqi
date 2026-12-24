/**
 * Comportamento da página do site (index.html na rota "/"): o toque de exemplo da abertura,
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
  CLIENTES_DO_TOQUE,
  TEMPO_PLANOS_MS,
  desenhoDoRosto,
  temSessao,
  textoNumeroSite,
  valorPublico,
  type HumorDoSite,
} from './logica'
import { guardarOrigem } from './origem'
import { TABELA_PADRAO, ajustarContatos, precoPersonalizado, type Tabela } from '@/utils/precos'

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

function sessaoAberta(): void {
  if (!temSessao(lerSessao())) return
  const entrar = document.querySelector<HTMLAnchorElement>('[data-entrar]')
  if (entrar) {
    entrar.textContent = 'Abrir o Toqqi'
    entrar.href = '/inicio'
  }
}

/** O toque de verdade da abertura: três clientes de exemplo, um por vez. Nada sai daqui. */
function toque(calmo: boolean): void {
  const raiz = document.querySelector<HTMLElement>('[data-toque]')
  const cara = raiz?.querySelector<SVGElement>('[data-toque-cara]')
  const botao = raiz?.querySelector<HTMLButtonElement>('[data-toque-botao]')
  if (!raiz || !cara || !botao) return
  const parte = (nome: string) => raiz.querySelector<HTMLElement>(`[data-toque-${nome}]`)!
  const escrever = (nome: string, texto: string) => {
    parte(nome).textContent = texto
    parte(nome).hidden = !texto
  }
  const [olho1, olho2] = Array.from(cara.querySelectorAll<SVGPathElement>('.olhos path'))
  const rosto = (humor: HumorDoSite) => {
    const d = desenhoDoRosto(humor)
    cara.querySelector('.boca')!.setAttribute('d', d.boca)
    for (const [olho, x] of [[olho1, 33], [olho2, 67]] as const) {
      const fechado = humor === 'dormindo' || (humor === 'pisca' && x === 67)
      olho?.setAttribute('d', fechado ? `M${x - 6.5} 49q6.5 5.5 13 0` : `M${x} 49h.01`)
      olho?.setAttribute('stroke-width', fechado ? '5' : '10.4')
    }
  }
  const chegar = () => {
    raiz.classList.remove('chega')
    void raiz.offsetWidth
    raiz.classList.add('chega')
  }
  let vez = 0
  let fase: 'pede' | 'indo' | 'voltou' | 'fim' = 'pede'
  const mostrar = () => {
    const c = CLIENTES_DO_TOQUE[vez]!
    fase = 'pede'
    rosto(c.humor)
    escrever('nome', c.nome)
    escrever('compra', c.compra)
    escrever('fala', c.fala)
    escrever('quem', c.quem)
    escrever('balao', c.mensagem)
    botao.textContent = 'Dar um toque'
    chegar()
  }
  const voltou = () => {
    const c = CLIENTES_DO_TOQUE[vez]!
    fase = 'voltou'
    raiz.classList.remove('batendo')
    rosto(1)
    escrever('compra', c.depois)
    escrever('fala', c.resultado)
    escrever('quem', '')
    escrever('balao', '')
    botao.textContent = vez + 1 < CLIENTES_DO_TOQUE.length ? 'Próximo cliente' : 'Terminar o dia'
  }
  const fim = () => {
    fase = 'fim'
    rosto('pisca')
    escrever('nome', 'Tudo em dia')
    escrever('compra', '')
    escrever('fala', 'Com os seus clientes é assim: um por vez, até acabar.')
    escrever('quem', '')
    escrever('balao', '')
    botao.textContent = 'Começar grátis'
    chegar()
  }
  botao.addEventListener('click', () => {
    if (fase === 'indo') return
    if (fase === 'fim') return void window.location.assign('/cadastro')
    if (fase === 'voltou') {
      vez++
      if (vez < CLIENTES_DO_TOQUE.length) mostrar()
      else fim()
      return
    }
    fase = 'indo'
    raiz.classList.remove('chega')
    raiz.classList.add('batendo')
    window.setTimeout(voltou, calmo ? 0 : 900)
  })
}

/** A carinha da abertura acompanha o ponteiro. */
function olhar(calmo: boolean): void {
  const cara = document.querySelector<SVGElement>('.segue')
  if (!cara || calmo) return
  window.addEventListener(
    'pointermove',
    (e) => {
      if (e.pointerType === 'touch') return
      const r = cara.getBoundingClientRect()
      const lado = (v: number) => Math.max(-1, Math.min(1, v / 400)).toFixed(2)
      cara.style.setProperty('--ox', `${Number(lado(e.clientX - r.left - r.width / 2)) * 9}px`)
      cara.style.setProperty('--oy', `${Number(lado(e.clientY - r.top - r.height / 2)) * 7}px`)
    },
    { passive: true },
  )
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
toque(calmo)
olhar(calmo)
comparar()
calculadora()
numerosDosPlanos()
