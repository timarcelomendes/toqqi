/** Regras da página do site (rota "/"), sem DOM, para os testes. */

/** De -1 (triste) a 1 (feliz), como no app (modulos/cara/humor.ts). */
export type HumorDoSite = number | 'dormindo' | 'pisca'

export interface ClienteDoToque {
  nome: string
  humor: HumorDoSite
  compra: string
  fala: string
  quem: string
  mensagem: string
  depois: string
  resultado: string
}

/** O toque de exemplo da abertura; o primeiro é o que já está no HTML. */
export const CLIENTES_DO_TOQUE: ClienteDoToque[] = [
  {
    nome: 'Embalagens Meia Ponte', humor: -0.8, compra: 'compra R$ 31.200 por mês',
    fala: '“É a terceira vez que a entrega atrasa.”', quem: 'Marcos, ontem',
    mensagem: 'Oi, Marcos! Aqui é a Carla, da Aurora. Li o que você contou sobre a entrega e quero resolver ainda hoje. Podemos falar agora?',
    depois: '18 dias depois', resultado: 'Voltou a comprar: R$ 31.200 por mês.',
  },
  {
    nome: 'Pequi Marista', humor: 'dormindo', compra: 'comprava R$ 9.600 por mês',
    fala: 'Está há 32 dias sem comprar.', quem: 'Costumava comprar toda semana',
    mensagem: 'Oi, Lúcia! Aqui é o Felipe, da Aurora. Senti falta do seu pedido. Está tudo certo por aí?',
    depois: 'Uma semana depois', resultado: 'Acordou: fez um pedido de R$ 4.800.',
  },
  {
    nome: 'Mercado Central', humor: -0.65, compra: 'compra R$ 12.400 por mês',
    fala: '“O freezer que vocês deixaram parou de gelar.”', quem: 'Joana, pelo ímã, agora há pouco',
    mensagem: 'Oi, Joana! Aqui é a Ana, da Aurora. Recebi o seu recado e quero resolver isso agora. Posso te ligar?',
    depois: 'No mesmo dia', resultado: '“Já trocaram. Obrigada pela rapidez!”',
  },
]

/** A boca, num rosto de 100 por 100 (o mesmo desenho do app). */
export function desenhoDoRosto(humor: HumorDoSite): { boca: string } {
  if (humor === 'dormindo') return { boca: 'M47 62H53' }
  const m = humor === 'pisca' ? 1 : humor
  const a = Math.abs(m)
  const largura = m > 0 ? 6 + 3 * m : 6 + a
  const y = m > 0 ? 61 - 4 * m : 61 + 3 * a
  const curva = m > 0 ? 11 * m : 7 * m
  return { boca: `M${(50 - largura).toFixed(1)} ${y.toFixed(1)}Q50 ${(y + curva).toFixed(1)} ${(50 + largura).toFixed(1)} ${y.toFixed(1)}` }
}

export interface SessaoGuardada {
  token?: unknown
  expira_em?: unknown
}

/**
 * Quem já entrou neste navegador vê "Abrir o Toqqi" em vez de "Entrar". Lê o mesmo item que o app guarda
 * (`toqqi.sessao`, stores/sessao.ts) só para decidir o rótulo; nada é enviado.
 */
export function temSessao(bruto: string | null, agora = Date.now()): boolean {
  if (!bruto) return false
  try {
    const dados = JSON.parse(bruto) as SessaoGuardada
    if (!dados || typeof dados.token !== 'string' || !dados.token) return false
    if (typeof dados.expira_em === 'string') {
      const fim = Date.parse(dados.expira_em)
      if (!Number.isNaN(fim) && fim <= agora) return false
    }
    return true
  } catch {
    return false
  }
}

// ── Números dos planos (etapa 5g) ───────────────────────────────────────────
// O HTML traz os padrões do código (para buscadores e quem não roda JavaScript); depois de abrir, o site busca
// GET /publico/planos e troca cada `<span data-p="{chave}">` pelo valor de agora (Plataforma › Parâmetros).

/** Quanto o site espera a resposta antes de desistir (e ficar com o HTML). */
export const TEMPO_PLANOS_MS = 5000

/** Os padrões do código (docs/api-etapa-5g.md §2) que o HTML mostra em cada `data-p`. */
export const PADROES_SITE: Record<string, string | number | null> = {
  'planos.essencial.preco': '149.00',
  'planos.profissional.preco': '349.00',
  'planos.empresa.preco': '799.00',
  'planos.essencial.contatos': 300,
  'planos.profissional.contatos': 1500,
  'planos.empresa.contatos': 5000,
  'ia.cota.essencial': 100,
  'ia.cota.profissional': 500,
  'ia.cota.empresa': 2000,
  'ia.cota.teste': 50,
  'ia.teto.essencial': 1000,
  'ia.teto.profissional': 5000,
  'ia.teto.empresa': 15000,
  'ia.teto.teste': 500,
  'whatsapp.franquia.essencial': null,
  'whatsapp.franquia.profissional': null,
  'whatsapp.franquia.empresa': null,
  'teste.dias': 14,
  'ia.analises.detalhado': 3,
  // etapa 5k
  'planos.desconto.pix': 3,
  'planos.desconto.anual': 10,
  'planos.personalizado.base': '99.00',
  // Plano Grátis (docs/api-plano-gratis.md)
  'gratis.contatos': 100,
  'gratis.envios_mes': 200,
  'gratis.envios_dia': 100,
  'gratis.usuarios': 1,
  'gratis.formularios': 2,
  'ia.cota.gratis': 10,
  'ia.teto.gratis': 100,
  'whatsapp.franquia.gratis': null,
}

type Objeto = Record<string, unknown>
const ehObjeto = (v: unknown): v is Objeto => typeof v === 'object' && v !== null && !Array.isArray(v)

/**
 * Acha o valor de uma chave do §2 no corpo de GET /publico/planos (`{planos: [{chave, preco, contatos, whatsapp,
 * ia_cota, ia_teto}], teste: {dias, plano, whatsapp, ia_teto}, ia_analises: {…}, gratis: {contatos, envios_mes,
 * envios_dia, usuarios, formularios, ia_cota, ia_teto, whatsapp}}`). Chave que não está lá → undefined.
 */
export function valorPublico(corpo: unknown, chave: string): unknown {
  if (!ehObjeto(corpo)) return undefined
  const [grupo, a, b] = chave.split('.')
  const plano = (k: string | undefined): Objeto | undefined =>
    Array.isArray(corpo.planos) ? (corpo.planos as unknown[]).find((p): p is Objeto => ehObjeto(p) && p.chave === k) : undefined
  const teste = ehObjeto(corpo.teste) ? corpo.teste : undefined
  const campo = (o: Objeto | undefined, nome: string) => (o && nome in o ? o[nome] : undefined)
  if (grupo === 'planos' && b === 'preco') return campo(plano(a), 'preco')
  if (grupo === 'planos' && b === 'contatos') return campo(plano(a), 'contatos')
  const gratis = ehObjeto(corpo.gratis) ? corpo.gratis : undefined
  if (grupo === 'gratis') return campo(gratis, a ?? '')
  if (grupo === 'ia' && a === 'cota') return b === 'teste' ? campo(teste, 'ia_cota') : b === 'gratis' ? campo(gratis, 'ia_cota') : campo(plano(b), 'ia_cota')
  if (grupo === 'planos' && a === 'desconto') return ehObjeto(corpo.descontos) ? campo(corpo.descontos, b ?? '') : undefined
  if (grupo === 'planos' && a === 'personalizado') return ehObjeto(corpo.personalizado) ? campo(corpo.personalizado, b ?? '') : undefined
  if (grupo === 'ia' && a === 'teto') return b === 'teste' ? campo(teste, 'ia_teto') : b === 'gratis' ? campo(gratis, 'ia_teto') : campo(plano(b), 'ia_teto')
  if (grupo === 'whatsapp' && a === 'franquia') return b === 'teste' ? campo(teste, 'whatsapp') : b === 'gratis' ? campo(gratis, 'whatsapp') : campo(plano(b), 'whatsapp')
  if (grupo === 'teste' && (a === 'dias' || a === 'plano')) return campo(teste, a)
  if (grupo === 'ia' && a === 'analises') return ehObjeto(corpo.ia_analises) ? campo(corpo.ia_analises, b ?? '') : undefined
  return undefined
}

const fmtInteiro = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 })
const fmtCentavos = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })

/**
 * O texto do `data-p` para o valor: preço inteiro "149" (com centavos, "149,90"); contatos sem limite "sem limite"
 * ("Sem limite" com `data-p-maiuscula`); os outros, inteiros com milhar ("1.500"). Valor que não serve → null (o HTML fica).
 */
export function textoNumeroSite(chave: string, valor: unknown, maiuscula = false): string | null {
  if (chave.endsWith('.preco') || chave === 'planos.personalizado.base') {
    const n = typeof valor === 'number' ? valor : typeof valor === 'string' && valor.trim() ? Number(valor) : Number.NaN
    if (!Number.isFinite(n) || n < 0) return null
    const centavos = Math.round(n * 100)
    return centavos % 100 === 0 ? fmtInteiro.format(centavos / 100) : fmtCentavos.format(centavos / 100)
  }
  if (chave.endsWith('.contatos') && valor === null) return maiuscula ? 'Sem limite' : 'sem limite'
  // etapa 5k: WhatsApp sem franquia (o padrão)
  if (chave.startsWith('whatsapp.franquia.') && valor === null) return maiuscula ? 'Sem franquia' : 'sem franquia'
  if (typeof valor !== 'number' || !Number.isInteger(valor) || valor < 0) return null
  return fmtInteiro.format(valor)
}
