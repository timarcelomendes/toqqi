// Os cinco lugares do menu. Cada um tem a tela simples, nova, e as páginas de sempre com mais detalhes, que continuam nos
// endereços delas e aparecem embaixo de cada tela (MaisDetalhes). `atalhos`: o que se faz a partir dali, no alto da tela. As
// Configurações ficam no menu da conta.
import type { Permissao } from '@/api'

export type IdLugar = 'hoje' | 'clientes' | 'respostas' | 'pesquisas' | 'resultado'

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
  para: string
  permissao?: Permissao
  /** O traço do ícone, no celular (26 por 26). */
  icone: string
  paginas: PaginaLugar[]
  atalhos?: PaginaLugar[]
}

export const LUGARES: Lugar[] = [
  {
    id: 'hoje', nome: 'Hoje', para: '/inicio', icone: 'M13 3a10 10 0 1 0 0 20a10 10 0 1 0 0-20M9.2 11.4h.01M16.8 11.4h.01M9.6 15.4q3.4 3 6.8 0',
    paginas: [
      { rotulo: 'Todos os toques', para: '/decisoes', permissao: 'decisoes.aceitar' },
      { rotulo: 'Planos de ação', para: '/planos-de-acao', permissao: 'acoes.ver' },
    ],
  },
  {
    id: 'clientes', nome: 'Clientes', para: '/clientes', permissao: 'contatos.ver', icone: 'M9.5 4.5a6 6 0 1 0 0 12a6 6 0 1 0 0-12M17 6.2a5.4 5.4 0 0 1 0 10.4M3 22q6.5-3.4 13 0M19.4 20.4q2 .4 3.6 1.4',
    paginas: [
      { rotulo: 'Lista completa', para: '/contatos', permissao: 'contatos.ver' },
      { rotulo: 'Indicações e ofertas', para: '/crescimento/indicacoes', prefixo: '/crescimento', permissao: 'crescimento.ver' },
    ],
    atalhos: [
      { rotulo: 'Contar uma notícia', para: '/contar', permissao: 'decisoes.aceitar' },
      { rotulo: 'Fazer os ímãs', para: '/imas', permissao: 'decisoes.aceitar' },
      { rotulo: 'Se alguém sair', para: '/se-alguem-sair', permissao: 'decisoes.aceitar' },
    ],
  },
  {
    id: 'respostas', nome: 'Respostas', para: '/disseram', permissao: 'respostas.ver', icone: 'M4 6.5a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3h-7l-5 4.5v-4.5a3 3 0 0 1-3-3z',
    paginas: [
      { rotulo: 'Todas as respostas', para: '/respostas', permissao: 'respostas.ver' },
      { rotulo: 'Painel', para: '/painel', permissao: 'painel.ver' },
      { rotulo: 'Relatórios', para: '/relatorios/empresas', prefixo: '/relatorios', permissao: 'relatorios.ver' },
    ],
  },
  {
    id: 'pesquisas', nome: 'Pesquisas', para: '/pesquisa', permissao: 'envios.ver', icone: 'M22.5 3.5L3.5 11l7 3.5l3.5 7z M10.5 14.5l5-5',
    paginas: [
      { rotulo: 'Formulários', para: '/formularios', permissao: 'formularios.ver' },
      { rotulo: 'Envios', para: '/envios', permissao: 'envios.ver' },
    ],
  },
  {
    id: 'resultado', nome: 'Resultado', para: '/voltaram', permissao: 'decisoes.aceitar', icone: 'M4 19q6-1 9-6.5T22 5M16.5 4.5L22 5l-.5 5.5',
    paginas: [{ rotulo: 'Mês a mês', para: '/resultado', permissao: 'decisoes.aceitar' }],
  },
]

type Pode = (p: Permissao) => boolean
const libera = (pode: Pode) => (x: { permissao?: Permissao }) => !x.permissao || pode(x.permissao)
const dela = (p: PaginaLugar, caminho: string) => caminho === p.para || caminho.startsWith(`${p.prefixo ?? p.para}/`)

export const paginasDe = (l: Lugar, pode: Pode) => l.paginas.filter(libera(pode))
export const atalhosDe = (id: IdLugar, pode: Pode) => (LUGARES.find((l) => l.id === id)?.atalhos ?? []).filter(libera(pode))
/** Os lugares que a pessoa abre; sem a tela simples, o lugar abre na primeira página que ela pode ver. */
export const lugaresDe = (pode: Pode): Lugar[] =>
  LUGARES.flatMap((l) => {
    const para = libera(pode)(l) ? l.para : paginasDe(l, pode)[0]?.para
    return para ? [{ ...l, para }] : []
  })
export const lugarDe = (caminho: string): Lugar | null => LUGARES.find((l) => caminho === l.para || [...l.paginas, ...(l.atalhos ?? [])].some((p) => dela(p, caminho))) ?? null
export const paginaDe = (l: Lugar, caminho: string): PaginaLugar | null => l.paginas.find((p) => dela(p, caminho)) ?? null
