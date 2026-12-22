import type { Component } from 'vue'
import {
  BarChart3,
  Scale,
  CircleQuestionMark,
  ClipboardList,
  CreditCard,
  FileText,
  History,
  Home,
  LayoutDashboard,
  MessageSquareText,
  Plug,
  Send,
  ShieldCheck,
  Sprout,
  TrendingUp,
  Building2,
  Settings,
  Users,
  UsersRound,
} from 'lucide-vue-next'
import type { Permissao } from '@/api/tipos'

export interface ItemNavegacao {
  rotulo: string
  para: string
  icone: Component
  permissao?: Permissao
  superadmin?: boolean
  /** Só para o perfil administrador da conta. */
  admin?: boolean
  /** Marca o item como ativo em qualquer página que comece com este caminho (padrão: `para`). */
  prefixo?: string
  /** Ainda não existe nesta etapa. */
  emBreve?: boolean
  /** Número ao lado do item (ex.: pedidos de acesso esperando aprovação, em Equipe; feedbacks que pedem atenção, em
   *  Plataforma). */
  contador?: 'pedidosAcesso' | 'feedbackPlataforma' | 'decisoes'
}

/**
 * 20/12/2026 ("não sei se o menu faz sentido"): primeiro o que se usa todo dia (acompanhar e agir), depois o que se
 * configura de vez em quando (quem recebe, como e com que formulário), e a administração embaixo, com Integrações no
 * topo (é por ela que o ERP entra).
 */
export const navegacaoPrincipal: ItemNavegacao[] = [
  { rotulo: 'Início', para: '/inicio', icone: Home },
  // 0036: as decisões do Toqqi que esperam o aceite (o número ao lado)
  { rotulo: 'Decisões', para: '/decisoes', icone: Scale, permissao: 'decisoes.aceitar', contador: 'decisoes' },
  { rotulo: 'Resultado', para: '/resultado', icone: TrendingUp, permissao: 'decisoes.aceitar' },
  { rotulo: 'Painel', para: '/painel', icone: LayoutDashboard, permissao: 'painel.ver' },
  { rotulo: 'Respostas', para: '/respostas', icone: MessageSquareText, permissao: 'respostas.ver' },
  { rotulo: 'Planos de ação', para: '/planos-de-acao', icone: ClipboardList, permissao: 'acoes.ver' },
  // Etapa 5c: indicações dos promotores e oportunidades de oferta.
  { rotulo: 'Crescimento', para: '/crescimento/indicacoes', prefixo: '/crescimento', icone: Sprout, permissao: 'crescimento.ver' },
  { rotulo: 'Relatórios', para: '/relatorios/empresas', prefixo: '/relatorios', icone: BarChart3, permissao: 'relatorios.ver' },
]

/** A carteira, os envios e os formulários (no menu, nas seções Clientes e Ouvir). */
export const navegacaoPesquisas: ItemNavegacao[] = [
  { rotulo: 'Contatos', para: '/contatos', icone: UsersRound, permissao: 'contatos.ver' },
  { rotulo: 'Envios', para: '/envios', icone: Send, permissao: 'envios.ver' },
  { rotulo: 'Formulários', para: '/formularios', icone: FileText, permissao: 'formularios.ver' },
]

export const navegacaoAdministracao: ItemNavegacao[] = [
  { rotulo: 'Integrações', para: '/integracoes', icone: Plug, admin: true },
  { rotulo: 'Configurações', para: '/configuracoes/empresa', prefixo: '/configuracoes', icone: ShieldCheck, permissao: 'configuracoes.gerenciar' },
  { rotulo: 'Equipe', para: '/equipe', icone: Users, permissao: 'equipe.gerenciar', contador: 'pedidosAcesso' },
  { rotulo: 'Assinatura', para: '/assinatura', icone: CreditCard, permissao: 'assinatura.gerenciar' },
  { rotulo: 'Auditoria', para: '/auditoria', icone: History, permissao: 'auditoria.ver' },
  { rotulo: 'Plataforma', para: '/plataforma', icone: Building2, superadmin: true, contador: 'feedbackPlataforma' },
]

// ── Seções (22/12/2026, "dá pra ser muito melhor") ──────────────────────────────────────────────────────────────
// O menu é o ciclo do Toqqi, na ordem em que o dinheiro volta: ouvir → entender → agir → resultado, cada um com o número
// de agora embaixo do nome. Depois, os clientes; Configurações e Plataforma embaixo. As páginas de cada seção viram abas no
// topo da tela (AbasSecao). As listas acima continuam sendo o catálogo das páginas (permissão, prefixo, contador).

export type EtapaCiclo = 'ouvir' | 'entender' | 'agir' | 'resultado'

export interface Secao {
  rotulo: string
  icone: Component
  /** As páginas da seção, na ordem das abas. A seção abre na primeira que a pessoa pode ver. */
  paginas: ItemNavegacao[]
  /** Rótulo da página na aba, quando difere do nome dela no catálogo (ex.: o Início vira "Hoje"). */
  rotulosAba?: Record<string, string>
  /** A etapa do ciclo que ela mostra (o número embaixo do nome). */
  etapa?: EtapaCiclo
  /** Fica embaixo, separada (ajustes e plataforma). */
  rodape?: boolean
}

const todas = [...navegacaoPrincipal, ...navegacaoPesquisas, ...navegacaoAdministracao]
const pagina = (para: string) => todas.find((i) => i.para === para)!

export const secoes: Secao[] = [
  { rotulo: 'Ouvir', icone: MessageSquareText, etapa: 'ouvir', paginas: [pagina('/respostas'), pagina('/envios'), pagina('/formularios')] },
  { rotulo: 'Entender', icone: BarChart3, etapa: 'entender', paginas: [pagina('/painel'), pagina('/relatorios/empresas')] },
  {
    rotulo: 'Agir',
    icone: Scale,
    etapa: 'agir',
    paginas: [pagina('/inicio'), pagina('/decisoes'), pagina('/planos-de-acao')],
    rotulosAba: { '/inicio': 'Hoje', '/decisoes': 'Todas as decisões' },
  },
  { rotulo: 'Resultado', icone: TrendingUp, etapa: 'resultado', paginas: [pagina('/resultado')] },
  // Crescimento (indicações, ofertas e depoimentos dos clientes satisfeitos) é ação sobre clientes, não relatório
  { rotulo: 'Clientes', icone: UsersRound, paginas: [pagina('/contatos'), pagina('/crescimento/indicacoes')] },
  {
    rotulo: 'Configurações',
    icone: Settings,
    paginas: [pagina('/configuracoes/empresa'), pagina('/integracoes'), pagina('/equipe'), pagina('/assinatura'), pagina('/auditoria')],
    rodape: true,
  },
  { rotulo: 'Plataforma', icone: Building2, paginas: [pagina('/plataforma')], rodape: true },
]

// ── Configurações: um menu só (NavConfiguracoes) ─────────────────────────────
export interface PaginaConfiguracao {
  rotulo: string
  para: string
  /** Basta uma; sem nenhuma, só o administrador. */
  permissoes?: Permissao[]
}

export const configuracoes: { rotulo: string; paginas: PaginaConfiguracao[] }[] = [
  {
    rotulo: 'Sua empresa',
    paginas: [
      { rotulo: 'Empresa', para: '/configuracoes/empresa', permissoes: ['configuracoes.gerenciar'] },
      { rotulo: 'Equipe', para: '/equipe', permissoes: ['equipe.gerenciar'] },
      { rotulo: 'Assinatura', para: '/assinatura', permissoes: ['assinatura.gerenciar'] },
    ],
  },
  {
    rotulo: 'Como o Toqqi trabalha',
    paginas: [
      { rotulo: 'Toqqi decide', para: '/configuracoes/decisoes', permissoes: ['decisoes.aceitar'] },
      { rotulo: 'Envios', para: '/configuracoes/envios', permissoes: ['envios.ver'] },
      { rotulo: 'Planos de ação', para: '/configuracoes/acoes', permissoes: ['acoes.ver'] },
      { rotulo: 'Crescimento', para: '/configuracoes/crescimento', permissoes: ['configuracoes.gerenciar', 'crescimento.ver'] },
      { rotulo: 'IA', para: '/configuracoes/ia', permissoes: ['configuracoes.gerenciar'] },
    ],
  },
  {
    rotulo: 'Dados e segurança',
    paginas: [
      { rotulo: 'Integrações', para: '/integracoes' },
      { rotulo: 'Segurança', para: '/configuracoes/seguranca', permissoes: ['configuracoes.gerenciar'] },
      { rotulo: 'Auditoria', para: '/auditoria', permissoes: ['auditoria.ver'] },
      { rotulo: 'Dados da conta', para: '/configuracoes/dados-da-conta' },
    ],
  },
]

export function filtrarConfiguracoes(pode: (p: Permissao) => boolean, admin: boolean) {
  return configuracoes
    .map((g) => ({ ...g, paginas: g.paginas.filter((p) => (p.permissoes ? p.permissoes.some(pode) : admin)) }))
    .filter((g) => g.paginas.length > 0)
}

/** A página das Configurações em que a pessoa está (ou null, fora delas). */
export function configuracaoAtiva(caminho: string): PaginaConfiguracao | null {
  return configuracoes.flatMap((g) => g.paginas).find((p) => caminho === p.para || caminho.startsWith(`${p.para}/`)) ?? null
}

export interface SecaoVisivel extends Secao {
  /** Só as páginas que a pessoa pode ver (a seção some sem nenhuma). */
  visiveis: ItemNavegacao[]
}

export function filtrarSecoes(pode: (p: Permissao) => boolean, superadmin: boolean, admin = false): SecaoVisivel[] {
  return secoes
    .map((s) => ({ ...s, visiveis: filtrarNavegacao(s.paginas, pode, superadmin, admin) }))
    .filter((s) => s.visiveis.length > 0)
}

/** A página da seção em que a pessoa está (ou null). */
export function paginaAtiva(s: Secao, caminho: string, query: Record<string, unknown>): ItemNavegacao | null {
  return s.paginas.find((i) => itemAtivo(i, caminho, query, caminho === i.para || caminho === (i.prefixo ?? i.para))) ?? null
}

export function rotuloAba(s: Secao, i: ItemNavegacao): string {
  return s.rotulosAba?.[i.para] ?? i.rotulo
}

/** Etapa 5b: no rodapé da barra, acima de "Recolher menu" (para todos os logados). */
export const navegacaoRodape: ItemNavegacao[] = [{ rotulo: 'Ajuda', para: '/ajuda', icone: CircleQuestionMark }]

/**
 * O item fica marcado na própria página e nas de dentro (ex.: /contatos/123 marca Contatos).
 * "Importar respostas antigas" (/contatos/importar?tipo=respostas) marca Respostas, de onde a pessoa veio.
 */
export function itemAtivo(i: ItemNavegacao, caminho: string, query: Record<string, unknown>, ativoNoLink: boolean): boolean {
  const tipo = Array.isArray(query.tipo) ? query.tipo[0] : query.tipo
  if (caminho === '/contatos/importar' && tipo === 'respostas') return i.para === '/respostas'
  return ativoNoLink || caminho.startsWith(`${i.prefixo ?? i.para}/`)
}

export function filtrarNavegacao(
  itens: ItemNavegacao[],
  pode: (p: Permissao) => boolean,
  superadmin: boolean,
  admin = false,
): ItemNavegacao[] {
  return itens.filter((i) => (i.superadmin ? superadmin : i.admin ? admin : !i.permissao || pode(i.permissao)))
}
