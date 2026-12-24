// 0041: contar uma notícia difícil aos clientes (docs/api-conversas.md) e o ímã de cada um (docs/api-imas.md).
import { api } from './cliente'
import type { CanalDecisao } from './decisoes'
import type { SituacaoRitmo } from './ritmo'

export type TipoNoticia = 'preco' | 'atraso' | 'vendedor' | 'outra'
/** Pode ser avisado, melhor ligar, ainda não. */
export type GrupoNoticia = 'avisar' | 'ligar' | 'esperar'
/** O que segura (reclamou, parou, caiu, falta_contar, aberto) ou por que ligar (pesa); `pedido`: a pessoa escolheu. */
export type MotivoGrupo = 'reclamou' | 'parou' | 'caiu' | 'falta_contar' | 'aberto' | 'pesa' | 'pedido'
export type PorqueNoticia = 'fornecedor' | 'frete' | 'custos' | 'transportadora' | 'estoque' | 'estrada'

export interface Noticia {
  tipo: TipoNoticia
  /** preco */
  percentual?: number
  a_partir?: string
  motivo?: PorqueNoticia | null
  /** atraso: a entrega que atrasa e quantos dias */
  dia?: string
  dias?: number
  /** vendedor */
  sai_id?: number
  entra_id?: number
  /** outra */
  escrito?: string
  /** `semana`: só quem comprou nos últimos sete dias. */
  para?: 'todos' | 'semana'
  por_onde?: 'email' | 'whatsapp'
}

interface Alguem {
  id: number
  nome: string
  por_mes: number | null
  /** A última: [dias atrás, nota, tipo da nota]. */
  nota: [number, number, string] | null
  grupo: GrupoNoticia
  motivo: MotivoGrupo | null
  /** Há quantos dias reclamou ou não compra. */
  dias: number | null
  canal: CanalDecisao | null
  canais: CanalDecisao[]
}
export interface ClienteEnsaio extends Alguem {
  situacao: SituacaoRitmo
  contato: { id: number; nome: string }
  responsavel: { id: number; nome: string } | null
}
/** Antes de contar: os textos e os três grupos, sem gravar nada. */
export interface Ensaio {
  hoje: string
  frase: string
  /** O que vai na mensagem e o que dizer ao telefone, sem a saudação (a tela põe a de cada cliente). */
  texto: string
  roteiro: string
  assunto: string
  conta: string
  /** O primeiro nome de quem está contando: assina quando ninguém cuida do cliente. */
  eu: string
  clientes: ClienteEnsaio[]
  sem_contato: { total: number; nomes: string[] }
  /** Quantos ficaram de fora por não comprarem há mais de quatro meses. */
  antigos: number
  tem_compras: boolean
  /** Os e-mails só saem na janela de envios: quando, se não for agora. */
  saem_em: string | null
}

/** `vez`: falta contar. `espera`: ainda não pode ouvir. `enviando`: o e-mail vai sair. */
export type SituacaoNaConversa = 'contado' | 'enviando' | 'vez' | 'falhou' | 'espera' | 'fora'
export interface ClienteNaConversa extends Alguem {
  compras: SituacaoRitmo
  situacao: SituacaoNaConversa
  /** Esperava e já pode ouvir. */
  ja_pode: boolean
  /** O que as compras contam depois da notícia. */
  depois: 'comprou' | 'cedo' | 'parou' | null
  contato: { id: number; nome: string; telefone: string | null; celular: string | null } | null
  /** Quem assina. */
  quem: string
  erro: string | null
  contado_em: string | null
  sai_em: string | null
}
interface Resumo {
  id: number
  tipo: TipoNoticia
  frase: string
  criada_em: string
  criada_por: string | null
  encerrada_em: string | null
  aberta: boolean
  total: number
  soma: Record<SituacaoNaConversa, number>
  depois: { comprou: number; cedo: number; parou: number; a_mais: number | null } | null
}
export type ConversaNaLista = Resumo
export interface ConversaAberta extends Resumo {
  hoje: string
  dados: { percentual?: number; a_partir?: string; para?: string }
  texto: string
  roteiro: string
  conta: string
  clientes: ClienteNaConversa[]
}

export const conversasApi = {
  listar: () => api.get<{ hoje: string; conversas: ConversaNaLista[] }>('/conversas'),
  ensaiar: (n: Noticia) => api.post<Ensaio>('/conversas/ensaio', n),
  comecar: (n: Noticia & { texto?: string; roteiro?: string; grupos?: Record<number, GrupoNoticia> }) => api.post<ConversaAberta>('/conversas', n),
  ver: (id: number) => api.get<ConversaAberta>(`/conversas/${id}`),
  cliente: (id: number, empresaId: number, dados: { acao: 'contei' | 'fora' | 'voltar'; canal?: CanalDecisao; texto?: string }) =>
    api.post<ConversaAberta>(`/conversas/${id}/clientes/${empresaId}`, dados),
  encerrar: (id: number) => api.post<ConversaAberta>(`/conversas/${id}/encerrar`),
}

export interface ClienteDoIma {
  id: number
  nome: string
  /** O endereço do ímã é /t/{codigo}; null: ainda não foi feito. */
  codigo: string | null
  quem: string | null
  toques: number
  ultimo: string | null
}
export interface Imas {
  conta: string
  logo_url: string | null
  /** Quantos ficam de fora por não terem um contato. */
  sem_contato: number
  clientes: ClienteDoIma[]
}
export const imasApi = {
  listar: () => api.get<Imas>('/imas'),
  /** Cria o código de quem ainda não tem: todos, ou só os da lista. */
  fazer: (empresas?: number[]) => api.post<Imas>('/imas', empresas ? { empresas } : {}),
  trocar: (empresaId: number) => api.post<{ codigo: string }>(`/imas/${empresaId}/trocar`),
}

// ---- se alguém sair (docs/api-ritmo.md §8) ----
interface Soma {
  clientes: number
  por_mes: number
}
export interface ClienteDaPonte {
  id: number
  nome: string
  por_mes: number | null
  situacao: SituacaoRitmo
  nota: [number, number, string] | null
  /** Quem mais da equipe já falou com ele no último ano. */
  ponte: { id: number; nome: string } | null
  contato: { id: number; nome: string; telefone: string | null } | null
  canais: CanalDecisao[]
  /** Já há um toque esperando para ele. */
  espera: boolean
}
export interface PessoaDaPonte {
  id: number
  nome: string
  total: Soma
  /** O que só esta pessoa conhece. */
  so: Soma
  clientes: ClienteDaPonte[]
  com_ponte: ClienteDaPonte[]
}
export interface Pontes {
  hoje: string
  conta: string
  equipe: { id: number; nome: string; tem_email: boolean }[]
  pessoas: PessoaDaPonte[]
  sem_ninguem: Soma
  tem_compras: boolean
}
export const pontesApi = { ver: () => api.get<Pontes>('/ritmo/pontes') }
