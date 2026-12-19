// Etapa 5i: saúde da conta (nota 0–100 por empresa, com os porquês), a carteira por saúde no Início e as renovações.
import { api } from './cliente'
import type { Id, Referencia, ValorDecimal } from './tipos'

export type FaixaSaude = 'saudavel' | 'atencao' | 'risco' | 'sem_dados'
export type TomPorque = 'positivo' | 'neutro' | 'negativo'

/** O resumo que vem em cada item de GET /empresas (null: pausada, perdida ou sem permissão de números). */
export interface SaudeResumo {
  faixa: FaixaSaude
  nota: number | null
  destaque: boolean
  porque: string | null
}

/** 19/12/2026: o ritmo de compra pelas notas fiscais do ERP (só com pelo menos 3 dias de compra em 2 anos). */
export interface RitmoCompras {
  situacao: 'em_dia' | 'sumindo' | 'parou'
  dias_sem_compra: number
  /** O intervalo normal entre compras, em dias (no mínimo 7). */
  intervalo: number
  ultima_compra: string
  compras: number
}

export interface SaudeEmpresa {
  faixa: FaixaSaude
  nota: number | null
  criterios: { criterio: string; rotulo: string; pontos: number; maximo: number; texto: string | null; tom: TomPorque }[]
  porques: { texto: string; tom: TomPorque }[]
  renovacao: { em: string; dias: number } | null
  destaque: boolean
  compras?: RitmoCompras | null
}

/** Um cliente que parou de comprar no ritmo de sempre (Início › Carteira por saúde). */
export interface ClienteSumindo {
  empresa: Referencia
  valor_mensal: ValorDecimal | null
  situacao: 'sumindo' | 'parou'
  dias_sem_compra: number
  intervalo: number
  ultima_compra: string
  responsavel: Referencia | null
  /** A nota baixa mais recente (NPS 0–6, últimos 180 dias): o porquê provável. */
  detrator: { nota: number; comentario: string | null; data: string; resposta_id: Id } | null
  acao_id: Id | null
}

export interface CarteiraSaude {
  faixas: Record<FaixaSaude, { empresas: number; receita: ValorDecimal }>
  empresas: number
  receita: ValorDecimal
  sem_valor: number
  renovacoes_em_risco: {
    empresas: number
    receita: ValorDecimal
    primeira: { empresa: Referencia; renovacao_em: string; dias: number; valor_mensal: ValorDecimal | null } | null
  }
  /** 19/12/2026: quem parou de comprar no ritmo de sempre (até 5 em `itens`; a nota baixa recente primeiro). */
  sumindo?: { empresas: number; receita: ValorDecimal; parou: number; itens: ClienteSumindo[] }
}

export interface RenovacaoProxima {
  empresa: Referencia
  renovacao_em: string
  dias: number
  valor_mensal: ValorDecimal | null
  responsavel: Referencia | null
  saude: { faixa: FaixaSaude; nota: number | null; porques: { texto: string; tom: TomPorque }[] }
  destaque: boolean
}

export const saudeApi = {
  empresa: (id: Id) => api.get<{ empresa_id: Id; saude: SaudeEmpresa | null }>(`/empresas/${encodeURIComponent(String(id))}/saude`),
  carteira: (grupo_id?: Id | '', sinal?: AbortSignal) =>
    api.get<CarteiraSaude>('/painel/saude', { query: grupo_id ? { grupo_id } : {}, sinal }),
  renovacoes: (grupo_id?: Id | '', sinal?: AbortSignal) =>
    api.get<{ itens: RenovacaoProxima[]; resumo: { empresas: number; receita: ValorDecimal } }>('/relatorios/renovacoes', {
      query: grupo_id ? { grupo_id } : {},
      sinal,
    }),
}
