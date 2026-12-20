// 0036: o Toqqi decide, o gestor dá o aceite (docs/api-decisoes.md). A lista para decidir e a das tomadas, o resumo
// do Início e do menu, aceitar (como veio ou ajustando), recusar com o motivo, a configuração com as Regras da casa e o
// Boletim do decisor.
import { api } from './cliente'
import type { Pagina } from './tipos'

export type CanalDecisao = 'whatsapp' | 'email' | 'ligacao'
export type SituacaoDecisao = 'pendente' | 'aceita' | 'recusada' | 'expirada' | 'executada' | 'falhou'
export type MotivoRecusa = 'ja_resolvido' | 'eu_mesmo' | 'nao_prioridade' | 'texto' | 'cliente_sensivel' | 'outro'
export type NivelDecisao = 'desligado' | 'caso_a_caso' | 'permanente'
export type TipoDecisao = 'retorno_detrator' | 'retorno_concluido' | (string & {})

export interface ResultadoDecisao {
  voltou: boolean
  voltou_em: string | null
  nota_depois: number | null
  acao_concluida: boolean
  perdida: boolean
  sem_compras: boolean
}

export interface Decisao {
  id: number
  camada: 'cliente' | 'semana' | 'gestao'
  camada_rotulo: string
  tipo: TipoDecisao
  tipo_rotulo: string
  titulo: string
  porque: string
  dados: Record<string, unknown>
  valor_em_jogo: number | null
  canal: CanalDecisao
  canal_rotulo: string
  /** Os canais que servem para o contato (para ajustar), só nas pendentes. */
  canais: { valor: CanalDecisao; rotulo: string }[]
  texto: string | null
  assunto: string | null
  texto_origem: 'modelo' | 'ia'
  /** A IA ainda está escrevendo a mensagem (fica a do modelo até ela terminar). */
  escrevendo: boolean
  alternativa: string | null
  expira_em: string
  situacao: SituacaoDecisao
  ajustada: boolean
  aceite: 'caso_a_caso' | 'permanente' | null
  decidida_por: string | null
  decidida_em: string | null
  motivo_recusa: MotivoRecusa | null
  motivo_rotulo: string | null
  motivo_detalhe: string | null
  executar_em: string | null
  executada_em: string | null
  erro: string | null
  resultado: ResultadoDecisao | null
  criada_em: string
  acao_id: number | null
  resposta_id: number | null
  empresa: { id: number; nome: string } | null
  contato: { id: number; nome: string; telefone: string | null } | null
  responsavel: { id: number; nome: string; tem_email: boolean; tem_teams: boolean } | null
  link_whatsapp: string | null
  /** O texto promete algo (desconto, prazo, reembolso…): sempre caso a caso. */
  pede_caso_a_caso: boolean
  pode_aceitar: boolean
}

export interface ResumoDecisoes {
  pendentes: number
  valor_em_jogo: number
  pausado: boolean
  pode_configurar: boolean
}

export interface ListaDecisoes extends Pagina<Decisao> {
  resumo: ResumoDecisoes
}

export interface ResumoInicioDecisoes extends ResumoDecisoes {
  proximas: Decisao[]
}

export interface AceitarDecisao {
  texto?: string
  assunto?: string
  canal?: CanalDecisao
  /** Guardar o que mudou como regra da casa. */
  regra?: string
}

export interface RecusarDecisao {
  motivo: MotivoRecusa
  detalhe?: string | null
  regra?: string
}

export interface RegraCasa {
  id: number
  texto: string
  origem: 'recusa' | 'ajuste' | 'gestor'
  tipo: TipoDecisao | null
  decisao_id: number | null
  criada_em: string
  criada_por: string | null
}

export interface TipoConfigDecisao {
  tipo: TipoDecisao
  rotulo: string
  descricao: string
  camada: string
  nivel: NivelDecisao
  delegar: boolean
  permanente_por: { id: number; nome: string; em: string } | null
  aceitas_sem_ajuste: number
  sugerir_permanente: boolean
}

export interface ConfigDecisoes {
  pausado: boolean
  valor_caso_a_caso: number | null
  max_por_dia: number
  tipos: TipoConfigDecisao[]
  niveis: { valor: NivelDecisao; rotulo: string }[]
  motivos: { valor: MotivoRecusa; rotulo: string }[]
  min_para_permanente: number
  regras: RegraCasa[]
  max_regras: number
}

export interface SalvarConfigDecisoes {
  pausado?: boolean
  valor_caso_a_caso?: number | null
  max_por_dia?: number
  tipos?: Record<string, { nivel?: NivelDecisao; delegar?: boolean }>
}

export interface ContagensBoletim {
  total: number
  pendentes: number
  aceitas: number
  aceitas_permanente: number
  ajustadas: number
  recusadas: number
  motivos: Partial<Record<MotivoRecusa, number>>
  expiradas: number
  executadas: number
  falharam: number
  horas_ate_decidir: number | null
  resultados: {
    fechados: number
    em_aberto: number
    voltaram: number
    recuperados: number
    valor_recuperado: number
    sem_compras: number
  }
}

export interface BoletimDecisoes extends ContagensBoletim {
  de: string
  ate: string
  por_tipo: (ContagensBoletim & { tipo: TipoDecisao; rotulo: string })[]
  motivos_rotulos: Record<MotivoRecusa, string>
}

/** 0037: a decisão do link do e-mail "Para você decidir" (sem login). */
export interface DecisaoPeloLink {
  conta: string
  /** Primeiro nome de quem recebeu o e-mail. */
  usuario: string
  decisao: Decisao
}

const publico = { autenticar: false, semTratamentoGlobal: true } as const
const seg = (v: string) => encodeURIComponent(v)

export const decisoesApi = {
  abrirLink: (token: string) => api.get<DecisaoPeloLink>(`/publico/decisoes/${seg(token)}`, publico),
  aceitarLink: (token: string) => api.post<DecisaoPeloLink>(`/publico/decisoes/${seg(token)}/aceitar`, {}, publico),
  listar: (aba: 'pendentes' | 'tomadas', pagina = 1, porPagina = 50) =>
    api.get<ListaDecisoes>('/decisoes', { query: { aba, pagina, por_pagina: porPagina } }),
  resumo: () => api.get<ResumoInicioDecisoes>('/decisoes/resumo'),
  obter: (id: number) => api.get<Decisao>(`/decisoes/${id}`),
  aceitar: (id: number, dados: AceitarDecisao = {}) => api.post<Decisao>(`/decisoes/${id}/aceitar`, dados),
  recusar: (id: number, dados: RecusarDecisao) => api.post<Decisao>(`/decisoes/${id}/recusar`, dados),
  configuracao: () => api.get<ConfigDecisoes>('/decisoes/configuracao'),
  salvarConfiguracao: (dados: SalvarConfigDecisoes) => api.put<ConfigDecisoes>('/decisoes/configuracao', dados),
  criarRegra: (texto: string, tipo: TipoDecisao | null = null) =>
    api.post<{ regras: RegraCasa[] }>('/decisoes/regras', { texto, tipo }),
  removerRegra: (id: number) => api.delete<{ regras: RegraCasa[] }>(`/decisoes/regras/${id}`),
  boletim: (de?: string, ate?: string) => api.get<BoletimDecisoes>('/decisoes/boletim', { query: { de, ate } }),
}
