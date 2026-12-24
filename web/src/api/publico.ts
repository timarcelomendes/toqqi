// Endpoints das páginas públicas (sem login). Importado pela entrada leve `responder.html`:
// não pode puxar Pinia, router nem o resto do app.
import { api } from './cliente'
import type { CanalPublico } from '@/pesquisa/contexto'
import type { Contexto, DadosIndicacao, FormularioPublico, Respostas, TelaFinal, Variaveis } from '@/pesquisa/tipos'
import type { PlanosPublicos } from './tipos'

export interface DescadastroPublico {
  email_mascarado: string
  empresa: string
  descadastrado: boolean
}

export interface PesquisaPublica {
  formulario: FormularioPublico
  variaveis: Partial<Variaveis>
  ja_respondido?: boolean
  /**
   * Convite já respondido que o cliente ainda pode mudar (formulário com a edição ligada, até 7 dias): as respostas de
   * antes, quando respondeu e até quando dá (docs/api-editar-resposta.md). Null ou ausente: não dá.
   */
  edicao?: { ate: string; respondida_em: string; respostas: Respostas } | null
}

/** A página do ímã (docs/api-imas.md): de quem é, quem cuida e se um recado de há pouco ainda espera resposta. */
export interface PaginaDoIma {
  conta: string
  logo_url: string | null
  cliente: string
  quem: string | null
  recebido_em: string | null
  mencao_toqqi: { texto: string; url: string } | null
}
export type CaraDoToque = 'feliz' | 'neutro' | 'triste'

const publico = { autenticar: false, semTratamentoGlobal: true } as const
const seg = (v: string) => encodeURIComponent(v)

export const publicoApi = {
  ima: (codigo: string) => api.get<PaginaDoIma>(`/publico/toque/${seg(codigo)}`, publico),
  /** O toque do cliente (404: o código não vale mais; 429: muitos no mesmo dia). */
  tocar: (codigo: string, dados: { cara: CaraDoToque; texto?: string; nome?: string }) =>
    api.post<{ quem: string | null; junto: boolean }>(`/publico/toque/${seg(codigo)}`, dados, publico),
  convite: (token: string) => api.get<PesquisaPublica>(`/publico/convites/${seg(token)}`, publico),
  /** Etapa 5c: a tela final pode trazer `indicacao` (convite para indicar outra empresa). */
  responderConvite: (token: string, respostas: Respostas) =>
    api.post<TelaFinal | undefined>(`/publico/convites/${seg(token)}/responder`, { respostas }, publico),
  /**
   * Etapa 5c: indicação feita no cartão da tela final (201 `{mensagem}`). 409 `limite_indicacoes` na 4ª e 409
   * `indicacao_indisponivel` quando a pesquisa não aceita mais (ex.: as indicações foram desligadas); 422 com
   * campos. A mesma pessoa indicada de novo (indicação ainda aberta) também volta 201, sem dizer que já existe.
   */
  indicar: (token: string, dados: DadosIndicacao) =>
    api.post<{ mensagem?: string } | undefined>(`/publico/convites/${seg(token)}/indicacoes`, dados, publico),
  /** Melhoria 5: "Pode publicar" o comentário como depoimento (200 `{mensagem}`; 409 `depoimento_indisponivel`). */
  autorizarDepoimento: (token: string) =>
    api.post<{ mensagem?: string } | undefined>(`/publico/convites/${seg(token)}/depoimento`, {}, publico),
  formulario: (codigo: string) => api.get<PesquisaPublica>(`/publico/formularios/${seg(codigo)}`, publico),
  responderFormulario: (
    codigo: string,
    dados: { respostas: Respostas; canal?: CanalPublico; referencia?: string; contexto?: Contexto },
  ) => api.post<TelaFinal | undefined>(`/publico/formularios/${seg(codigo)}/responder`, dados, publico),
  /** Link público: muda a resposta enviada há pouco, com a chave devolvida no envio (409 `edicao_indisponivel`). */
  editarFormulario: (codigo: string, dados: { chave: string; respostas: Respostas }) =>
    api.post<TelaFinal | undefined>(`/publico/formularios/${seg(codigo)}/editar`, dados, publico),
  /**
   * Etapa 5g: preços e limites atuais dos planos, o teste e as análises por nível (sem login; 60/min por IP; cache de
   * 60 s). O site da raiz troca os números do HTML por estes; Cadastro e Plataforma leem os dias do teste.
   */
  planos: (sinal?: AbortSignal) => api.get<PlanosPublicos>('/publico/planos', { ...publico, sinal }),
  descadastro: (token: string) => api.get<DescadastroPublico>(`/publico/descadastro/${seg(token)}`, publico),
  /** Sair da lista (com motivo opcional) ou, com `voltar`, voltar a receber. */
  alterarDescadastro: (token: string, corpo: { motivo?: string } | { voltar: true }) =>
    api.post<{ descadastrado: boolean }>(`/publico/descadastro/${seg(token)}`, corpo, publico),
  /**
   * Página /sair sem token: a Toqqi manda ao e-mail um link por empresa que já lhe mandou pesquisas. Sempre a mesma
   * `{mensagem}`, ache ou não o e-mail (422 com e-mail inválido; 429 depois de 3 pedidos no minuto).
   */
  pedirLinkDescadastro: (email: string) =>
    api.post<{ mensagem: string }>('/publico/descadastro/pedir-link', { email }, publico),
  /**
   * Plano Grátis: "Denunciar esta pesquisa" (201 `{mensagem}`; a mesma pessoa de novo no mesmo dia também volta 201;
   * 429 depois de 3 no minuto). Pelo convite (`token`) ou pelo link público (`codigo`).
   */
  denunciar: (onde: { token: string } | { codigo: string }, dados: { motivo: MotivoDenuncia; detalhe?: string }) =>
    api.post<{ mensagem: string }>(
      'token' in onde ? `/publico/convites/${seg(onde.token)}/denuncia` : `/publico/formularios/${seg(onde.codigo)}/denuncia`,
      dados,
      publico,
    ),
}

export type MotivoDenuncia = 'dados_pessoais' | 'golpe' | 'spam' | 'ofensa' | 'outro'

/** Os motivos da denúncia, na ordem da tela. */
export const MOTIVOS_DENUNCIA: { valor: MotivoDenuncia; rotulo: string }[] = [
  { valor: 'dados_pessoais', rotulo: 'Pede senha, cartão ou dados bancários' },
  { valor: 'golpe', rotulo: 'Finge ser outra empresa' },
  { valor: 'spam', rotulo: 'Não pedi para receber' },
  { valor: 'ofensa', rotulo: 'Tem conteúdo ofensivo' },
  { valor: 'outro', rotulo: 'Outro motivo' },
]
