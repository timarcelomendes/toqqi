// Contar uma notícia difícil (docs/api-conversas.md): as palavras das telas. A mensagem de cada cliente é a saudação dele e o
// texto da notícia, montada aqui como a API monta (`textos.completo`): o que a tela mostra é o que sai.
import type { CanalDecisao, ClienteEnsaio, ClienteNaConversa, ConversaAberta, ConversaNaLista, Ensaio, GrupoNoticia, MotivoGrupo, PorqueNoticia, TipoNoticia } from '@/api'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { CANAL, diasAtras, horaDe, maiuscula, noDia, pelo, plural, porExtenso, reais } from './frases'
import { daNota, humorDoCliente, type Humor } from './humor'

export const NOTICIAS: { tipo: TipoNoticia; rotulo: string }[] = [
  { tipo: 'preco', rotulo: 'O preço vai subir' },
  { tipo: 'atraso', rotulo: 'A entrega vai atrasar' },
  { tipo: 'vendedor', rotulo: 'Mudou quem atende' },
  { tipo: 'outra', rotulo: 'Outra coisa' },
]
type Porque = PorqueNoticia | ''
export const PORQUES: Record<'preco' | 'atraso', { valor: Porque; rotulo: string }[]> = {
  preco: [
    { valor: 'fornecedor', rotulo: 'porque o custo dos fornecedores subiu' },
    { valor: 'frete', rotulo: 'porque o frete ficou mais caro' },
    { valor: 'custos', rotulo: 'porque os nossos custos subiram' },
    { valor: '', rotulo: 'sem dizer por quê' },
  ],
  atraso: [
    { valor: 'transportadora', rotulo: 'porque a transportadora teve um problema' },
    { valor: 'estoque', rotulo: 'porque faltou produto no estoque' },
    { valor: 'estrada', rotulo: 'porque houve um problema na estrada' },
    { valor: '', rotulo: 'sem dizer por quê' },
  ],
}
export const ATRASOS = ([[1, 'um dia'], [2, 'dois dias'], [3, 'três dias'], [4, 'quatro dias'], [5, 'cinco dias'], [7, 'uma semana'], [14, 'duas semanas']] as const).map(([valor, rotulo]) => ({ valor: valor as number, rotulo }))

// ---- a mensagem de cada um ----

/** A saudação que vem antes da notícia, com quem fala e de onde. */
export function saudacaoDe(canal: CanalDecisao, nome: string, quem: string, conta: string): string {
  const eu = quem ? `Aqui é ${quem}, da ${conta}.` : `Aqui é da ${conta}.`
  return canal === 'ligacao' ? `${nome}, tudo bem? ${eu}` : `Olá, ${nome}! ${eu}`
}
/** A mensagem inteira, como a API a escreve. */
export const mensagemInteira = (texto: string, canal: CanalDecisao, nome: string, quem: string, conta: string) =>
  `${saudacaoDe(canal, nome, quem, conta)}${canal === 'email' ? '\n\n' : ' '}${texto}`

export const conversaNoWhatsApp = (celular: string, texto: string) => `https://wa.me/${celular}?text=${encodeURIComponent(texto.trim())}`

// ---- os três grupos ----

export const GRUPOS: GrupoNoticia[] = ['avisar', 'ligar', 'esperar']
export const quantos = (n: number) => `${n.toLocaleString('pt-BR')} ${plural(n, 'cliente', 'clientes')}`

/** Com este cliente, melhor… */
export function opcoesDeGrupo(c: Pick<ClienteEnsaio, 'canais'>, porOnde: 'email' | 'whatsapp'): { valor: GrupoNoticia; rotulo: string }[] {
  const mensagem = c.canais.includes(porOnde) ? porOnde : c.canais.find((x) => x !== 'ligacao')
  return [
    ...(mensagem ? [{ valor: 'avisar' as const, rotulo: `avisar ${pelo(mensagem)}` }] : []),
    ...(c.canais.includes('ligacao') ? [{ valor: 'ligar' as const, rotulo: 'ligar' }] : []),
    { valor: 'esperar', rotulo: 'esperar' },
  ]
}
/** Por onde um cliente ouve, no grupo em que está (o mesmo caminho da API, em `ligar_contato`). */
export function canalNoGrupo(c: Pick<ClienteEnsaio, 'canais'>, grupo: GrupoNoticia, porOnde: 'email' | 'whatsapp'): CanalDecisao {
  const ordem: CanalDecisao[] = grupo === 'ligar' ? ['ligacao', 'email'] : porOnde === 'email' ? ['email', 'whatsapp', 'ligacao'] : ['whatsapp', 'email', 'ligacao']
  return ordem.find((x) => c.canais.includes(x)) ?? 'ligacao'
}

const haDias = (hoje: string, dias: number) => noDia(hoje, dias)
/** Por que ainda não, e o que fazer antes. */
export function porqueEsperar(c: { motivo: MotivoGrupo | null; dias: number | null; nome: string }, contato: string, hoje: string): string {
  const quem = contato || c.nome
  switch (c.motivo) {
    case 'reclamou':
      return `${quem} reclamou${c.dias === null ? '' : ` ${haDias(hoje, c.dias)}`}. Uma notícia dessas agora vira motivo para ir embora. Resolva primeiro.`
    case 'aberto':
      return `${quem} reclamou, e o problema ainda está em aberto. Resolva primeiro.`
    case 'parou':
      return `${quem} ${c.dias ? `está há ${c.dias} dias sem comprar` : 'parou de comprar'}. Primeiro, um toque para entender o que houve.`
    case 'caiu':
      return `${quem} está pedindo menos. Descubra por que, antes de contar.`
    case 'falta_contar':
      return `Vocês resolveram o que ${quem} reclamou, e ele ainda não sabe. Conte essa notícia boa primeiro.`
    default:
      return `Você deixou ${c.nome} para depois.`
  }
}
/** A mesma coisa em poucas palavras, para quem vai ouvir assim mesmo (o atraso não espera). */
export function cuidado(c: { motivo: MotivoGrupo | null; dias: number | null }, hoje: string): string {
  switch (c.motivo) {
    case 'reclamou':
      return `Reclamou${c.dias === null ? '' : ` ${haDias(hoje, c.dias)}`}: comece por isso.`
    case 'aberto':
      return 'Tem um problema em aberto: comece por ele.'
    case 'parou':
      return c.dias ? `Está há ${c.dias} dias sem comprar.` : 'Parou de comprar.'
    case 'caiu':
      return 'Está pedindo menos.'
    case 'falta_contar':
      return 'Conte primeiro que o problema dele foi resolvido.'
    default:
      return ''
  }
}

/** A carinha de cada um: quem segura a notícia mostra por quê. */
export function humorDe(c: { situacao: string; compras?: string; motivo: MotivoGrupo | null; nota: [number, number, string] | null }): Humor {
  if (c.motivo === 'parou') return 'dormindo'
  if (c.motivo === 'reclamou' || c.motivo === 'aberto') return Math.min(-0.65, c.nota ? daNota(c.nota[1], c.nota[2]) : -0.65)
  if (c.motivo === 'falta_contar') return -0.45
  if (c.motivo === 'caiu') return 0
  return humorDoCliente((c.compras ?? c.situacao) as Parameters<typeof humorDoCliente>[0], c.nota)
}

/** Quanto entra a mais por mês com o aumento: já e quando os outros puderem ouvir. */
export function aMais(clientes: Pick<ClienteEnsaio, 'por_mes' | 'grupo'>[], percentual: number): { agora: number; depois: number } {
  const soma = (grupos: GrupoNoticia[]) => clientes.filter((c) => grupos.includes(c.grupo)).reduce((t, c) => t + (c.por_mes ?? 0), 0)
  return { agora: Math.round((soma(['avisar', 'ligar']) * percentual) / 100), depois: Math.round((soma(['esperar']) * percentual) / 100) }
}

/** O que acontece ao começar, antes de confirmar. */
export function antesDeComecar(e: Ensaio, emails: number, um: boolean, cuida: { quem: string; no_lugar: string } | null): string {
  const passa = cuida ? `${cuida.quem} passa a cuidar dos clientes de ${cuida.no_lugar}` : ''
  const quando = e.saem_em ? ` ${noDia(e.hoje, diasAtras(e.hoje, e.saem_em))}, às ${horaDe(e.saem_em)}` : ' agora'
  const saem = emails ? `${emails === 1 ? 'um e-mail sai' : `${porExtenso(emails)} e-mails saem`}${quando}, em nome de quem cuida de cada cliente` : ''
  const partes = [passa, saem].filter(Boolean).join(', e ')
  const resto = um ? '' : ' Com os outros, vamos um por um.'
  return partes ? `${maiuscula(partes)}.${resto}` : 'Vamos um por um.'
}

// ---- a conversa em andamento ----

export const daVez = (c: Pick<ClienteNaConversa, 'situacao'>) => c.situacao === 'vez' || c.situacao === 'falhou'

/** O que já foi e o que falta, na linha de cima. */
export function andamento(c: ConversaAberta): string {
  const { contado, enviando } = c.soma
  const faltam = c.clientes.filter(daVez).length
  const saem = enviando ? c.clientes.find((x) => x.sai_em)?.sai_em : null
  const partes = [
    contado ? `${contado === 1 ? 'Um já sabe' : `${maiuscula(porExtenso(contado))} já sabem`}.` : '',
    enviando ? (saem ? `${enviando === 1 ? 'Um e-mail sai' : `${maiuscula(porExtenso(enviando))} e-mails saem`} ${noDia(c.hoje, diasAtras(c.hoje, saem))}, às ${horaDe(saem)}.` : `${enviando === 1 ? 'Um e-mail está saindo.' : `${maiuscula(porExtenso(enviando))} e-mails estão saindo.`}`) : '',
    faltam ? `${plural(faltam, 'Falta', 'Faltam')} ${porExtenso(faltam)}.` : '',
  ]
  return partes.filter(Boolean).join(' ')
}

/** Depois de contada: quem continuou comprando. */
export function depoisDeContar(c: Pick<ConversaNaLista, 'depois' | 'soma'>): string {
  const d = c.depois
  if (!d || !c.soma.contado) return ''
  const sabem = d.comprou + d.parou
  if (!sabem) return 'Ainda é cedo. Acompanho as compras de cada um por 60 dias.'
  const continuaram = !d.parou
    ? sabem === 1 ? 'Quem ouviu continuou comprando.' : `${d.cedo ? 'Até agora, os' : 'Os'} ${porExtenso(sabem)} ${d.cedo ? 'que já podiam voltar' : 'que ouviram'} continuaram comprando.`
    : `${maiuscula(porExtenso(d.comprou))} de ${porExtenso(sabem)} ${plural(d.comprou, 'continuou', 'continuaram')} comprando.`
  return `${continuaram}${d.cedo ? ` ${d.cedo === 1 ? 'De um ainda é cedo para dizer.' : `De ${porExtenso(d.cedo)} ainda é cedo para dizer.`}` : ''}`
}

/** Uma conversa na lista: quando foi e no que deu. */
export function resumoDaConversa(c: ConversaNaLista, hoje: string): string {
  const quando = noDia(hoje, diasAtras(hoje, c.criada_em)).replace(/^em /, '')
  const faltam = c.aberta ? c.soma.vez + c.soma.falhou : 0
  if (faltam) return `${quando}, ${plural(faltam, 'falta', 'faltam')} ${porExtenso(faltam)}`
  const d = c.depois
  if (d && d.comprou + d.parou) return `${quando}, ${d.parou ? `${d.comprou} de ${d.comprou + d.parou} continuaram comprando` : 'todos continuaram comprando'}${d.a_mais ? `, ${reais(d.a_mais)} a mais por mês` : ''}`
  return `${quando}, ${c.soma.contado === c.total ? 'todos já sabem' : `${c.soma.contado} de ${c.total} já sabem`}`
}

/** A linha de Hoje enquanto falta contar a alguém. */
export function faltaContar(c: { tipo: TipoNoticia; faltam: number; nome: string | null }): string {
  const oQue = { preco: 'do novo preço', atraso: 'do atraso', vendedor: 'quem cuida deles agora', outra: 'da notícia' }[c.tipo]
  const umSo = c.tipo === 'vendedor' ? 'quem cuida dele agora' : oQue
  return c.nome ? `Falta ${c.nome} saber ${umSo}.` : `Faltam ${porExtenso(c.faltam)} clientes saberem ${oQue}.`
}

export const nomeDoContato = (c: { contato: { nome: string } | null; nome: string }) => (c.contato ? primeiroNome(c.contato.nome) : c.nome)
export const canalEmPalavras = (c: CanalDecisao) => CANAL[c]
