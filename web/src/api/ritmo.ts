// O que as telas simples leem (docs/api-ritmo.md): o que cada cliente comprou, o que disse e os toques que levou, em dias
// atrás; todos os clientes; o que eles disseram; e a pesquisa que recebem.
import { api } from './cliente'
import type { AceitarDecisao, CanalDecisao, Decisao } from './decisoes'

/** no_ritmo; parou ou caiu (os mesmos sinais das decisões); voltou (depois de um toque, há pouco); novo (ainda não dá para
 *  saber o costume); sumiu (parou há mais de 120 dias); sem_compras; indefinido (as notas da conta pararam de chegar). */
export type SituacaoRitmo = 'no_ritmo' | 'parou' | 'caiu' | 'voltou' | 'novo' | 'sumiu' | 'sem_compras' | 'indefinido'

export interface ClienteRitmo {
  id: number
  nome: string
  segmento: string | null
  responsavel: { id: number; nome: string } | null
  situacao: SituacaoRitmo
  /** Dias entre as compras, de costume. */
  passo: number | null
  /** O valor de uma compra, de costume. */
  por_compra: number | null
  por_mes: number | null
  /** Em quantos dias deve comprar de novo. */
  proxima: number | null
  /** [dias atrás, valor], da mais recente para a mais antiga. */
  compras: [number, number][]
  /** [dias atrás, nota, tipo da nota]. */
  respostas: [number, number, string][]
  /** Dias atrás. */
  toques: number[]
  /** O toque já marcado: em quantos dias sai. */
  marcado: number | null
}

export interface CarteiraRitmo {
  hoje: string
  dias: number
  motivo: 'sem_notas' | 'notas_paradas' | 'queda_geral' | null
  notas_ate: string | null
  total: number
  situacoes: Partial<Record<SituacaoRitmo, number>>
  /** Quem não pede um toque hoje, mas deu nota baixa há pouco; `nome`: o que mais compra. */
  tristes: { total: number; nome: string | null }
  clientes: ClienteRitmo[]
  /** Como anda a pesquisa: se está saindo, se alguma já saiu e se alguém respondeu (null para quem não vê os envios). */
  pesquisa: { estado: 'ligado' | 'manual' | 'parado' | 'desligado'; mandada: boolean; respondida: boolean } | null
  /** A notícia que ainda falta contar (docs/api-conversas.md); `nome`, quando é a um cliente só. */
  conversa?: { id: number; tipo: 'preco' | 'atraso' | 'vendedor' | 'outra'; faltam: number; nome: string | null } | null
}

/** Um cliente na lista de todos: como ele está, sem a linha das compras. */
export interface ClienteNaLista {
  id: number
  nome: string
  situacao: SituacaoRitmo
  passo: number | null
  proxima: number | null
  por_mes: number | null
  marcado: number | null
  /** A última: [dias atrás, nota, tipo da nota]. */
  nota: [number, number, string] | null
  /** Falso: deixou de ser cliente (só vem na busca). */
  atual: boolean
  /** Na busca: o contato achado pelo nome. */
  contato: string | null
  /** O toque que espera, para quem pode ver. */
  pede: { tipo: string; sinal: 'parou' | 'caiu' | null; dias: number | null } | null
}

export type HumorVoz = 'feliz' | 'neutro' | 'triste'
export interface Vozes {
  hoje: string
  dias: number
  total: number
  humores: Record<HumorVoz, number>
  nps: number | null
  /** Do que quem está triste fala, do mais citado ao menos. */
  temas: { chave: string; rotulo: string; vezes: number }[]
  mais: boolean
  /** `canal` "ima": ele encostou no ímã e mandou por conta própria. */
  vozes: { id: number; dia: number; quem: string | null; nota: number; tipo_nota: string; canal?: string; texto: string; empresa: { id: number; nome: string } | null }[]
}

export type CanalPesquisa = 'email' | 'whatsapp' | 'whatsapp_e_email'
export interface PesquisaToqqi {
  hoje: string
  /** Como o cliente a vê; `tipo_nota` null: a primeira pergunta não é uma nota. */
  pergunta: { texto: string; tipo_nota: 'nps' | 'csat' | null; formulario_id: number; cor?: string | null } | null
  estado: 'ligado' | 'manual' | 'parado' | 'desligado'
  /** O que impede os envios. */
  falta: { mensagem: string; acao: { rotulo: string; rota: string } | null } | null
  regra: { intervalo_dias: number; canal: CanalPesquisa; lembretes: number }
  tem_whatsapp: boolean
  pode_mudar: boolean
  /** O próximo dia em que sai alguma coisa: em quantos dias e quanto. */
  sai: { em: number; pesquisas: number; lembretes: number } | null
  /** Nos últimos 90 dias, como no painel. */
  respostas: { convidados: number; responderam: number; percentual: number | null }
}

export type ItemHistoria = { id: number; dia: number } & (
  | { tipo: 'resposta'; quem: string | null; nota: number | null; tipo_nota: string | null; grupo: string | null; canal?: string; texto: string | null }
  | {
      tipo: 'toque'
      quem: string | null
      com: string | null
      canal: CanalDecisao
      texto: string | null
      resolucao: string | null
      voltou: boolean | null
      voltou_em: number | null
    }
  | { tipo: 'resolvido'; quem: string | null; texto: string }
  | { tipo: 'noticia'; quem: string | null; com: string | null; canal: CanalDecisao; texto: string | null; frase: string; conversa: number | null }
  | { tipo: 'perdida' | 'reativada'; texto: string | null }
)

/** Um toque pronto para dar: uma decisão que ainda não existe (sem id). `recente`: já recebeu mensagem há pouco. */
export type ToquePronto = Omit<Decisao, 'id'> & { id: null; recente?: boolean }

export interface HistoriaCliente {
  hoje: string
  dias: number
  cliente: ClienteRitmo
  empresa: { id: number; ativa: boolean; perdida_em: string | null; cliente_desde: string | null; motivo_perda: string | null }
  historia: ItemHistoria[]
  decisao: Decisao | null
  marcado: Decisao | null
  prontos: ToquePronto[]
  pesquisa_em: string | null
  contatos: { id: number; nome: string; telefone: string | null; email: string | null; ativo: boolean }[]
  equipe: { id: number; nome: string; tem_email: boolean }[]
}

export const ritmoApi = {
  linhas: () => api.get<CarteiraRitmo>('/ritmo'),
  cliente: (id: number) => api.get<HistoriaCliente>(`/ritmo/clientes/${id}`),
  clientes: (busca: string, pagina: number) => api.get<{ hoje: string; total: number; mais: boolean; clientes: ClienteNaLista[] }>('/ritmo/clientes', { query: { busca: busca || undefined, pagina } }),
  vozes: (q: { humor?: HumorVoz; tema?: string; pagina: number }) => api.get<Vozes>('/ritmo/vozes', { query: q }),
  pesquisa: () => api.get<PesquisaToqqi>('/ritmo/pesquisa'),
  darToque: (id: number, dados: AceitarDecisao & { contato_id: number }) => api.post<Decisao>(`/ritmo/clientes/${id}/toque`, dados),
}
