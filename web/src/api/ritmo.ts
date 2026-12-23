// As linhas dos clientes (docs/api-ritmo.md): o que cada um comprou, o que disse e os toques que levou, em dias atrás.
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
  clientes: ClienteRitmo[]
}

export type ItemHistoria = { id: number; dia: number } & (
  | { tipo: 'resposta'; quem: string | null; nota: number | null; tipo_nota: string | null; grupo: string | null; texto: string | null }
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
  procurar: (busca: string) => api.get<{ clientes: { id: number; nome: string; contato: string | null }[] }>('/ritmo/procurar', { query: { busca } }),
  darToque: (id: number, dados: AceitarDecisao & { contato_id: number }) => api.post<Decisao>(`/ritmo/clientes/${id}/toque`, dados),
}
