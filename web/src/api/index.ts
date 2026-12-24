import type { HomologacaoBling } from './etapa5jConectores'
import { api } from './cliente'
import type {
  Aceite,
  AdministradorConta,
  CadastroGooglePendente,
  ContaPlataforma,
  DadosSessao,
  DenunciaPlataforma,
  Gravidade,
  ListaDenuncias,
  Mensagem,
  PaginaAuditoria,
  Perfil,
  Permissao,
  PermissoesEquipe,
  RegrasSenha,
  Seguranca,
  Sessao,
  SessaoAparelho,
  SituacaoDenuncia,
  SituacaoUsuario,
  Usuario,
} from './tipos'
// Etapa 5h: Plataforma › Visão geral e Erros (em `plataformaApi`, abaixo).
import type { ErroPlataforma, OrigemErro, SituacaoErros, VisaoPlataforma } from './tipos'

export * from './tipos'
export { ApiError, mensagemDoErro } from './erros'
export { API_URL, baixarArquivo, configurarCliente, obterBlob, salvarBlob } from './cliente'
export * from './etapa2'
export * from './etapa3'
export * from './etapa3b'
export * from './etapa4a'
export * from './etapa4b'
export * from './etapa5a'
export * from './etapa5b'
export * from './etapa5c'
export * from './etapa5d'
export * from './etapa5e'
export * from './etapa5f'
export * from './etapa5g'
export * from './empresa'
export * from './feedback'
export * from './decisoes'
export * from './ritmo'
export * from './conversas'

const publico = { autenticar: false } as const

export const authApi = {
  cadastrar: (dados: {
    empresa: string
    nome: string
    email: string
    senha: string
    telefone?: string
    aceite_termos: true
    /** Etapa 5i: utm da visita (site/origem.ts). */
    origem?: Partial<Record<'utm_source' | 'utm_medium' | 'utm_campaign', string>> | null
  }) => api.post<Mensagem>('/auth/cadastro', dados, publico),
  entrar: (dados: { email: string; senha: string; lembrar: boolean }) =>
    api.post<Sessao>('/auth/entrar', dados, publico),
  confirmarEmail: (token: string) => api.post<Mensagem>('/auth/confirmar-email', { token }, publico),
  reenviarConfirmacao: (email: string) => api.post<Mensagem>('/auth/reenviar-confirmacao', { email }, publico),
  esqueciSenha: (email: string) => api.post<Mensagem>('/auth/esqueci-senha', { email }, publico),
  redefinirSenha: (token: string, senha: string) =>
    api.post<Mensagem>('/auth/redefinir-senha', { token, senha }, publico),
  pedirAcesso: (dados: { nome: string; email: string; senha: string }) =>
    api.post<Mensagem>('/auth/pedir-acesso', dados, publico),
  regrasSenha: () => api.get<RegrasSenha>('/auth/regras-senha', publico),
  /** Entrar com o Google (docs/api-login-google.md): o ID do cliente para o botão; null = sem o botão. */
  googleConfig: () => api.get<{ client_id: string | null }>('/auth/google/config', publico),
  /**
   * Com o token de acesso da janela do Google (a API confere com o Google): a sessão (como em `entrar`) ou, para quem
   * ainda não tem conta, o token para terminar o cadastro.
   */
  entrarGoogle: (tokenAcesso: string, lembrar: boolean) =>
    api.post<Sessao | CadastroGooglePendente>('/auth/google', { token_acesso: tokenAcesso, lembrar }, publico),
  cadastrarGoogle: (dados: {
    cadastro: string
    empresa: string
    nome: string
    telefone?: string
    aceite_termos: true
    origem?: Partial<Record<'utm_source' | 'utm_medium' | 'utm_campaign', string>> | null
  }) => api.post<Sessao>('/auth/google/cadastro', dados, publico),
  /** Não aciona o tratamento global: se a sessão já caiu, sair continua valendo. */
  sair: () => api.post<void>('/auth/sair', undefined, { semTratamentoGlobal: true }),
}

export const euApi = {
  obter: () => api.get<DadosSessao>('/eu'),
  /** Etapa 4b: também as preferências de e-mail (resumo semanal e alerta de pico). */
  atualizar: (dados: { nome?: string; cargo?: string | null; recebe_resumo_semanal?: boolean; recebe_alertas?: boolean; recebe_relatorio_mensal?: boolean; recebe_decisoes?: boolean }) =>
    api.patch<Usuario>('/eu', dados),
  trocarSenha: (senha_atual: string, senha_nova: string) =>
    api.post<Mensagem | undefined>('/eu/senha', { senha_atual, senha_nova }),
  sessoes: () => api.get<SessaoAparelho[]>('/eu/sessoes'),
  encerrarSessao: (id: SessaoAparelho['id']) => api.delete(`/eu/sessoes/${encodeURIComponent(String(id))}`),
  encerrarOutras: () => api.post<void>('/eu/sessoes/encerrar-outras'),
  /** Aceita os Termos de uso e a Política de privacidade na versão informada (409 versao_desatualizada se mudou). */
  aceitar: (versao: number) => api.post<Aceite>('/eu/aceite', { versao }),
  /**
   * Retira o aceite em vigor (docs/api-aceite-lgpd.md §5). A API encerra todas as sessões, inclusive esta: depois disso
   * o site só limpa a sessão local (não chama /auth/sair). 409 `sem_aceite` se não houver aceite em vigor.
   */
  revogarAceite: () => api.post<Mensagem>('/eu/aceite/revogar', { confirmar: true }),
}

export const equipeApi = {
  listar: () => api.get<Usuario[]>('/equipe'),
  /** Pedidos de acesso esperando aprovação (o número ao lado de Equipe no menu). */
  pendentes: () => api.get<{ total: number }>('/equipe/pendentes'),
  criar: (dados: { nome: string; email: string; cargo?: string; perfil: Perfil; senha: string }) =>
    api.post<Usuario>('/equipe', dados),
  atualizar: (
    id: Usuario['id'],
    dados: { nome?: string; cargo?: string | null; perfil?: Perfil; situacao?: SituacaoUsuario },
  ) => api.patch<Usuario>(`/equipe/${encodeURIComponent(String(id))}`, dados),
  excluir: (id: Usuario['id']) => api.delete(`/equipe/${encodeURIComponent(String(id))}`),
  reenviarConfirmacao: (id: Usuario['id']) =>
    api.post<Mensagem | undefined>(`/equipe/${encodeURIComponent(String(id))}/reenviar-confirmacao`),
  permissoes: () => api.get<PermissoesEquipe>('/equipe/permissoes'),
  salvarPermissoes: (dados: { gestor: Permissao[]; consulta: Permissao[] }) =>
    api.put<PermissoesEquipe>('/equipe/permissoes', dados),
}

export const contaApi = {
  seguranca: () => api.get<Seguranca>('/conta/seguranca'),
  salvarSeguranca: (dados: Seguranca) => api.put<Seguranca>('/conta/seguranca', dados),
  /** Quem administra a conta (Minha conta), para qualquer perfil. */
  administradores: () => api.get<AdministradorConta[]>('/conta/administradores'),
}

export interface FiltrosAuditoria {
  de?: string
  ate?: string
  gravidade?: Gravidade | ''
  /** Etapa 5f: chave de GET /auditoria/grupos (vazio = todos; outra chave → 422). */
  grupo?: string
  busca?: string
  pagina?: number
}

export const auditoriaApi = {
  listar: (filtros: FiltrosAuditoria, sinal?: AbortSignal) =>
    api.get<PaginaAuditoria>('/auditoria', { query: { ...filtros }, sinal }),
}

export interface FiltrosErros {
  /** Vazio = todas as origens. */
  origem?: OrigemErro | ''
  situacao?: SituacaoErros
  dias?: 7 | 30
}

export const plataformaApi = {
  /** Teste de homologação do Bling (para publicar na Central de Extensões), com o Bling da conta de quem pede. */
  homologacaoBling: () => api.post<HomologacaoBling>('/plataforma/bling/homologacao'),
  /** Etapa 5h: a visão geral do negócio (totais, conversão, testes acabando e as contas). */
  visao: (sinal?: AbortSignal) => api.get<VisaoPlataforma>('/plataforma/visao', { sinal }),
  /** Etapa 5h: os erros da API, do site e das tarefas (até 500), a última ocorrência mais recente primeiro. */
  erros: (filtros: FiltrosErros = {}, sinal?: AbortSignal) =>
    api.get<ErroPlataforma[]>('/plataforma/erros', { query: { ...filtros }, sinal }),
  resolverErro: (id: ErroPlataforma['id']) =>
    api.post<ErroPlataforma>(`/plataforma/erros/${encodeURIComponent(String(id))}/resolver`),
  reabrirErro: (id: ErroPlataforma['id']) =>
    api.post<ErroPlataforma>(`/plataforma/erros/${encodeURIComponent(String(id))}/reabrir`),
  contas: () => api.get<ContaPlataforma[]>('/plataforma/contas'),
  /** 0039: uma sessão na conta de demonstração (a mesma forma do login). */
  entrarNaDemonstracao: () => api.post<Sessao>('/plataforma/demonstracao/entrar'),
  /** 0039: joga fora o que foi feito na demonstração e volta ao começo. */
  recomecarDemonstracao: () => api.post<void>('/plataforma/demonstracao/recomecar'),
  criarConta: (dados: {
    empresa: string
    admin_nome: string
    admin_email: string
    admin_senha: string
    situacao: 'teste' | 'cortesia'
  }) => api.post<unknown>('/plataforma/contas', dados),
  estenderTeste: (id: ContaPlataforma['id'], dias = 14) =>
    api.post<ContaPlataforma>(`/plataforma/contas/${encodeURIComponent(String(id))}/estender-teste`, { dias }),
  cortesia: (id: ContaPlataforma['id']) =>
    api.post<ContaPlataforma>(`/plataforma/contas/${encodeURIComponent(String(id))}/cortesia`),
  /** Plano Grátis: libera os envios da conta pausada pela nota de risco (409 `nao_pausada`). */
  liberarEnvios: (id: ContaPlataforma['id']) =>
    api.post<ContaPlataforma>(`/plataforma/contas/${encodeURIComponent(String(id))}/liberar-envios`),
  /** Plano Grátis: as denúncias das pesquisas ("abertas" ou "todas"). */
  denuncias: (situacao: 'abertas' | 'todas' = 'abertas', sinal?: AbortSignal) =>
    api.get<ListaDenuncias>('/plataforma/denuncias', { query: { situacao }, sinal }),
  alterarDenuncia: (id: DenunciaPlataforma['id'], dados: { situacao?: SituacaoDenuncia; nota_interna?: string | null }) =>
    api.patch<DenunciaPlataforma>(`/plataforma/denuncias/${encodeURIComponent(String(id))}`, dados),
}
export * from './etapa5iSaude'
export * from './etapa5jConectores'
