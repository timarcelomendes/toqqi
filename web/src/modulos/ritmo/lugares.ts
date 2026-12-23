// Os lugares do menu novo e as telas de cada um. À esquerda da costura, o que já aconteceu; à direita, o que vem. As telas
// que ainda não foram redesenhadas continuam nos endereços de sempre, dentro do lugar delas.
import type { Permissao } from '@/api'

export type IdLugar = 'dizem' | 'voltou' | 'hoje' | 'vem' | 'pesquisa' | 'combinado'

export interface PaginaLugar {
  rotulo: string
  para: string
  /** Também é dela tudo o que começa por aqui (padrão: `para`). */
  prefixo?: string
  permissao?: Permissao
}
export interface Lugar {
  id: IdLugar
  nome: string
  /** No celular. */
  curto: string
  /** Onde fica no menu, em % da largura: diz de que lado da costura ele está. */
  onde: number
  paginas: PaginaLugar[]
}

export const LUGARES: Lugar[] = [
  {
    id: 'dizem', nome: 'O que dizem', curto: 'Dizem', onde: 43,
    paginas: [
      { rotulo: 'Respostas', para: '/respostas', permissao: 'respostas.ver' },
      { rotulo: 'Painel', para: '/painel', permissao: 'painel.ver' },
      { rotulo: 'Relatórios', para: '/relatorios/empresas', prefixo: '/relatorios', permissao: 'relatorios.ver' },
    ],
  },
  { id: 'voltou', nome: 'O que voltou', curto: 'Voltou', onde: 52, paginas: [{ rotulo: 'O que voltou', para: '/resultado', permissao: 'decisoes.aceitar' }] },
  {
    id: 'hoje', nome: 'Hoje', curto: 'Hoje', onde: 60,
    paginas: [
      { rotulo: 'Hoje', para: '/inicio' },
      { rotulo: 'Todos os toques', para: '/decisoes', permissao: 'decisoes.aceitar' },
      { rotulo: 'Planos de ação', para: '/planos-de-acao', permissao: 'acoes.ver' },
    ],
  },
  { id: 'vem', nome: 'O que vem', curto: 'Vem aí', onde: 67, paginas: [{ rotulo: 'O que vem', para: '/envios', permissao: 'envios.ver' }] },
  { id: 'pesquisa', nome: 'A pesquisa', curto: 'Pesquisa', onde: 75, paginas: [{ rotulo: 'A pesquisa', para: '/formularios', permissao: 'formularios.ver' }] },
  {
    id: 'combinado', nome: 'O combinado', curto: 'Combinado', onde: 84,
    // a lista ao lado (NavConfiguracoes) mostra as páginas; aqui basta por onde entrar
    paginas: [
      { rotulo: 'O combinado', para: '/configuracoes/empresa', prefixo: '/configuracoes', permissao: 'configuracoes.gerenciar' },
      { rotulo: 'Integrações', para: '/integracoes', permissao: 'configuracoes.gerenciar' },
      { rotulo: 'Equipe', para: '/equipe', permissao: 'equipe.gerenciar' },
      { rotulo: 'Assinatura', para: '/assinatura', permissao: 'assinatura.gerenciar' },
      { rotulo: 'Auditoria', para: '/auditoria', permissao: 'auditoria.ver' },
    ],
  },
]
/** O que se acha por "Procurar": os cadastros e as indicações. */
export const CLIENTES: PaginaLugar[] = [
  { rotulo: 'Clientes e contatos', para: '/contatos', permissao: 'contatos.ver' },
  { rotulo: 'Indicações e ofertas', para: '/crescimento/indicacoes', prefixo: '/crescimento', permissao: 'crescimento.ver' },
]

const dela = (p: PaginaLugar, caminho: string) => caminho === p.para || caminho.startsWith(`${p.prefixo ?? p.para}/`)
export const paginaDe = (paginas: PaginaLugar[], caminho: string) => paginas.find((p) => dela(p, caminho)) ?? null
export const lugarDe = (caminho: string): Lugar | null => LUGARES.find((l) => paginaDe(l.paginas, caminho)) ?? null
export const visiveis = (paginas: PaginaLugar[], pode: (p: Permissao) => boolean) => paginas.filter((p) => !p.permissao || pode(p.permissao))

/** Onde a costura fica, em % da largura, em cada tela nova. As outras telas são só do dia. */
export const COSTURA: Record<string, number> = { inicio: 60, empresa: 60, procurar: 46 }
