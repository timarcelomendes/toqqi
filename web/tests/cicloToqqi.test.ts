// 0038: a versão 2 do Início. A decisão em foco (frase com trechos trocáveis, mensagem, aceitar, adiar, desfazer), a fila
// do dia, os números do ciclo no menu, os três gráficos, a tela Resultado e o "Começar" em 3 escolhas.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import type { CicloToqqi, Decisao, GraficoCompras, ResultadoToqqi } from '@/api'
import { limparCiclo, textosDoCiclo } from '@/composables/ciclo'
import { limparDecisoes } from '@/composables/decisoes'
import { useSessaoStore } from '@/stores/sessao'
import { aoAceitarFoco, corpoDoAceite, lerCompras, opcoesQuando, trocarNome } from '@/modulos/decisoes/foco'
import { semAchados } from '@/modulos/comecar/logica'
import ComecarView from '@/modulos/comecar/ComecarView.vue'
import InicioSimples from '@/modulos/inicio/InicioSimples.vue'
import PulsoNegocio from '@/modulos/inicio/PulsoNegocio.vue'
import ResultadoView from '@/modulos/resultado/ResultadoView.vue'
import { apiFalsa, type Chamada } from './apiFalsa'

const t = (s: string) => s.replace(/\u00a0/g, ' ')
const GRAFICO: GraficoCompras = {
  meses: [{ mes: '2026-10', valor: 32000 }, { mes: '2026-11', valor: 30000 }, { mes: '2026-12', valor: 9000 }],
  normal: 31000,
  normal_ate_hoje: 22000,
  ate: '2026-12-22',
  ultima_em: '2026-12-09',
}

function decisao(extra: Partial<Decisao> = {}): Decisao {
  return {
    id: 7, camada: 'cliente', camada_rotulo: 'Cliente', tipo: 'retorno_detrator', tipo_rotulo: 'Retorno ao cliente insatisfeito',
    titulo: 'Rita manda hoje uma mensagem no WhatsApp para Paula Lima (Atacado Norte)', manchete: 'Atacado Norte deu nota 2.',
    porque: 'A entrega atrasou.', dados: {}, valor_em_jogo: 6500, canal: 'whatsapp', canal_rotulo: 'WhatsApp do responsável',
    canais: [{ valor: 'whatsapp', rotulo: 'WhatsApp' }, { valor: 'email', rotulo: 'E-mail' }],
    mensagens: {
      whatsapp: { original: 'Olá, Paula! Aqui é Rita, da Alfa. Podemos conversar hoje?', assunto: null, curta: 'Oi, Paula! Rita, da Alfa. Podemos falar?', formal: 'Prezado(a) Paula, Aqui é Rita, da Alfa.' },
      email: { original: 'Olá, Paula!\n\nQueremos resolver.\n\nRita, Alfa', assunto: 'Sobre a sua avaliação' },
    },
    grafico: GRAFICO, texto: 'Olá, Paula! Aqui é Rita, da Alfa. Podemos conversar hoje?', assunto: null, texto_origem: 'ia', escrevendo: false,
    alternativa: null, expira_em: '2099-01-02T13:00:00Z', situacao: 'pendente', ajustada: false, aceite: null, decidida_por: null, decidida_em: null,
    motivo_recusa: null, motivo_rotulo: null, motivo_detalhe: null, executar_em: null, executada_em: null, erro: null, resultado: null,
    criada_em: '2099-01-01T13:00:00Z', acao_id: 3, resposta_id: 4, empresa: { id: 1, nome: 'Atacado Norte' },
    contato: { id: 2, nome: 'Paula Lima', telefone: '5511988887777' }, responsavel: { id: 5, nome: 'Rita Gomes', tem_email: true, tem_teams: false },
    link_whatsapp: null, pede_caso_a_caso: false, pode_aceitar: true, ...extra,
  }
}
const RESPONSAVEIS = [{ id: 6, nome: 'Felipe Reis', tem_email: false }, { id: 5, nome: 'Rita Gomes', tem_email: true }]
const CICLO: CicloToqqi = {
  ouvir: { percentual: 61.2, responderam: 61, convidados: 100 },
  entender: { motivos: [{ chave: 'prazo_entrega', rotulo: 'Prazo e entrega', reclamacoes: 7, pct: 58 }, { chave: 'preco', rotulo: 'Preço', reclamacoes: 5, pct: 42 }] },
  nps: [{ mes: '2026-10', nps: 24, total: 5 }, { mes: '2026-11', nps: null, total: 0 }, { mes: '2026-12', nps: 38, total: 9 }],
  agir: { pendentes: 2, valor_em_jogo: 9000 },
  resultado: { clientes: 2, valor: 18600, por_mes: [{ mes: '2026-11', valor: 0 }, { mes: '2026-12', valor: 18600 }] },
}

function entrar(permissoes = ['painel.ver', 'decisoes.aceitar', 'relatorios.ver', 'formularios.ver'], perfil = 'gestor') {
  useSessaoStore().definirSessao(
    {
      token: 't', expira_em: '2099-01-01T00:00:00Z',
      usuario: { id: 1, nome: 'Ana Prado', email: 'ana@alfa.com.br', cargo: null, perfil, situacao: 'ativo', email_confirmado: true, ultimo_acesso: null, superadmin: false } as never,
      conta: { id: 1, nome: 'Alfa', plano: null, situacao: 'ativa', teste_ate: null },
      permissoes,
    },
    false,
  )
}
let router: Router
async function montar(componente: object, props: Record<string, unknown> = {}, caminho = '/inicio'): Promise<VueWrapper> {
  router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }] })
  await router.push(caminho)
  const w = mount(componente, { props, global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return w
}
const painel = (primeira = true) => ({ primeiros_passos: { contatos: true, envios_ligados: true, primeiro_envio: true, primeira_resposta: primeira } })

/** Uma fila que anda: aceitar tira da lista de pendentes, desfazer devolve. */
function fila(itens: Decisao[], extra: Record<string, (c: Chamada) => unknown> = {}) {
  const l = itens.map((d) => ({ ...d }))
  const id = (c: Chamada) => Number(c.caminho.split('/')[2])
  const pendentes = () => l.filter((d) => d.situacao === 'pendente')
  return apiFalsa({
    'GET /decisoes/ciclo': () => CICLO,
    'GET /decisoes/resumo': () => ({ pendentes: pendentes().length, valor_em_jogo: pendentes().reduce((s, d) => s + (d.valor_em_jogo ?? 0), 0), pausado: false, pode_configurar: true, proximas: pendentes().slice(0, 3), responsaveis: RESPONSAVEIS }),
    'GET /painel': () => painel(),
    'POST /decisoes/:id/aceitar': (c) => {
      const d = l.find((x) => x.id === id(c))!
      const depois = !!(c.corpo as { quando?: string }).quando
      Object.assign(d, { situacao: depois ? 'aceita' : 'executada', decidida_por: 'Ana', decidida_em: '2026-12-22T12:00:00Z', executar_em: depois ? '2099-01-02T12:00:00Z' : null, pode_desfazer: depois, pode_aceitar: false })
      return d
    },
    'POST /decisoes/:id/desfazer': (c) => Object.assign(l.find((x) => x.id === id(c))!, { situacao: 'pendente', executar_em: null, pode_desfazer: false, pode_aceitar: true }),
    ...extra,
  })
}
const trocar = async (w: VueWrapper, rotulo: string, texto: string) => {
  const s = w.get(`select[aria-label="${rotulo}"]`)
  await s.findAll('option').find((o) => o.text() === texto)!.setValue()
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  limparDecisoes()
  limparCiclo()
  sessionStorage.clear()
})
afterEach(() => {
  vi.unstubAllGlobals()
  document.body.innerHTML = ''
})

describe('as regras da decisão em foco', () => {
  it('quando: amanhã só se for dia útil; segunda, quando não é amanhã', () => {
    const rot = (iso: string) => opcoesQuando(new Date(iso)).map((o) => o.valor)
    expect(rot('2026-12-22T12:00:00-03:00')).toEqual(['agora', 'amanha', 'segunda']) // terça
    expect(rot('2026-12-25T12:00:00-03:00')).toEqual(['agora', 'segunda']) // sexta
    expect(rot('2026-12-27T12:00:00-03:00')).toEqual(['agora', 'amanha']) // domingo
  })

  it('troca o nome inteiro, com acento, sem mexer no meio das palavras', () => {
    expect(trocarNome('Aqui é Ana, da Anadia. Ana', 'Ana Prado', 'José Reis')).toBe('Aqui é José, da Anadia. José')
    expect(trocarNome('Oi, José!', 'José Reis', 'Ana')).toBe('Oi, Ana!')
    expect(trocarNome('Oi', null, 'Ana')).toBe('Oi')
  })

  it('só manda o que mudou', () => {
    const d = decisao()
    const base = { responsavelId: 5, quando: 'agora' as const, canal: 'whatsapp' as const, texto: d.texto!, assunto: '' }
    expect(corpoDoAceite(d, base)).toEqual({})
    expect(corpoDoAceite(d, { ...base, responsavelId: 6, quando: 'amanha', texto: 'Oi, tudo bem com você?' })).toEqual({ responsavel_id: 6, quando: 'amanha', texto: 'Oi, tudo bem com você?' })
  })

  it('diz o que acontece, também para quem não tem e-mail', () => {
    const d = decisao()
    expect(aoAceitarFoco(d, 'whatsapp', 'agora', RESPONSAVEIS[1]!)).toContain('Ao aceitar, Rita recebe a mensagem pronta')
    expect(aoAceitarFoco(d, 'whatsapp', 'amanha', RESPONSAVEIS[0]!)).toBe(
      'Amanhã, às 9h, a mensagem fica pronta para você mandar pelo WhatsApp, porque Felipe não tem e-mail no cadastro. Até lá, dá para desfazer. Depois eu acompanho as compras e conto se voltou.',
    )
  })

  it('o mês que não acabou se compara com o mesmo dia dos outros meses', () => {
    const g = lerCompras(GRAFICO)
    expect(g.abaixo).toBe(true)
    expect(t(g.frase)).toBe('Neste mês, até o dia 22, comprou R$ 9 mil. O costume até aqui é R$ 22 mil. Última compra em 09/12.')
    expect(g.colunas.at(-1)!.falta).toBeGreaterThan(0)
    const bem = lerCompras({ ...GRAFICO, normal_ate_hoje: 9500 })
    expect(bem.abaixo).toBe(false)
    expect(bem.frase).toContain('dentro do costume')
  })

  it('os números do ciclo no menu', () => {
    const x = textosDoCiclo(CICLO)
    expect(Object.fromEntries(Object.entries(x).map(([k, v]) => [k, t(v)]))).toEqual({ ouvir: '61% respondem', entender: 'Prazo e entrega: 58%', agir: 'R$ 9.000 em jogo', resultado: 'R$ 18.600 por mês' })
    expect(textosDoCiclo({ ouvir: null, entender: null, nps: null, resultado: null, agir: { pendentes: 0, valor_em_jogo: 0 } })).toEqual({})
  })
})

describe('Início: uma decisão por vez', () => {
  it('mostra o caso, aceita como veio e passa para a próxima; no fim, "Por hoje é isso."', async () => {
    entrar()
    const { chamadas } = fila([decisao(), decisao({ id: 8, valor_em_jogo: 2500, empresa: { id: 2, nome: 'Padaria Sol' }, manchete: 'Padaria Sol não compra há 40 dias.' })])
    const w = await montar(InicioSimples, { sempreCompleto: false })
    expect(t(w.get('[data-titulo-dia]').text())).toBe('2 decisões para hoje valem R$ 9.000 por mês.')
    expect(w.findAll('[data-foco]')).toHaveLength(1)
    expect(w.get('[data-foco]').text()).toContain('Atacado Norte deu nota 2.')
    expect(w.find('[data-grafico-compras]').exists()).toBe(true)
    await w.get('[data-aceitar]').trigger('click')
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'POST')?.corpo).toEqual({})
    expect(w.get('[data-foco]').attributes('data-foco')).toBe('8')
    expect(w.get('[data-ultima]').text()).toContain('Atacado Norte. Aceita por Ana')
    expect(document.activeElement).toBe(w.get('[data-ultima]').element)
    await w.get('[data-aceitar]').trigger('click')
    await flushPromises()
    expect(w.get('[data-por-hoje]').text()).toContain('Por hoje é isso.')
  })

  it('trocar na frase muda a mensagem, e é ela que sai; desfazer traz de volta', async () => {
    entrar()
    const { chamadas } = fila([decisao()])
    const w = await montar(InicioSimples, { sempreCompleto: false })
    await trocar(w, 'Quem fala com o cliente', 'Felipe')
    const area = () => w.get('[data-texto-foco]').element as HTMLTextAreaElement
    expect(area().value).toContain('Aqui é Felipe, da Alfa')
    await w.get('[data-variante="curta"]').trigger('click')
    expect(area().value).toBe('Oi, Paula! Felipe, da Alfa. Podemos falar?')
    const depois = w.get('select[aria-label="Quando"]').findAll('option').at(-1)!
    await depois.setValue()
    await w.get('[data-aceitar]').trigger('click')
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'POST')?.corpo).toMatchObject({ responsavel_id: 6, texto: 'Oi, Paula! Felipe, da Alfa. Podemos falar?' })
    await w.get('[data-desfazer]').trigger('click')
    await flushPromises()
    expect(w.get('[data-foco]').attributes('data-foco')).toBe('7')
  })

  it('por e-mail: o Toqqi escreve, com o assunto; mensagem vazia não sai', async () => {
    entrar()
    const { chamadas } = fila([decisao()])
    const w = await montar(InicioSimples, { sempreCompleto: false })
    await trocar(w, 'Por onde falar', 'e-mail')
    expect(w.get('[data-frase-decisao]').text()).toContain('Eu escrevo')
    await w.get('[data-texto-foco]').setValue('oi')
    await w.get('[data-aceitar]').trigger('click')
    expect(w.text()).toContain('Escreva a mensagem (pelo menos uma frase).')
    expect(chamadas.some((c) => c.metodo === 'POST')).toBe(false)
    await w.get('[data-texto-foco]').setValue('Queremos resolver isso com você.')
    await w.get('[data-aceitar]').trigger('click')
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'POST')?.corpo).toEqual({ canal: 'email', texto: 'Queremos resolver isso com você.', assunto: 'Sobre a sua avaliação' })
  })

  it('"Agora não" não decide nada: fica para depois e dá para voltar', async () => {
    entrar()
    const { chamadas } = fila([decisao()])
    const w = await montar(InicioSimples, { sempreCompleto: false })
    await w.get('[data-adiar]').trigger('click')
    expect(w.get('[data-resumo-fim]').text()).toContain('Você deixou 1 decisão para depois.')
    expect(chamadas.some((c) => c.metodo === 'POST')).toBe(false)
    await w.get('[data-reabrir="7"]').trigger('click')
    expect(w.find('[data-foco]').exists()).toBe(true)
  })

  it('sem nenhuma resposta: com decisão pelas compras, ela aparece; sem nada, quem cuida é o "Comece por aqui"', async () => {
    entrar()
    fila([decisao({ tipo: 'queda_compras' })], { 'GET /painel': () => painel(false) })
    const com = await montar(InicioSimples, { sempreCompleto: false })
    expect(com.find('[data-foco]').exists()).toBe(true)
    expect(com.emitted('semRespostas')).toBeUndefined()
    limparDecisoes()
    fila([], { 'GET /painel': () => painel(false) })
    const sem = await montar(InicioSimples, { sempreCompleto: false })
    expect(sem.emitted('semRespostas')).toHaveLength(1)
  })
})

describe('os gráficos e o resultado', () => {
  it('três gráficos com a conclusão no título; sem dado, nada', async () => {
    const w = await montar(PulsoNegocio, { ciclo: CICLO })
    expect(w.get('[data-pulso-item="nps"]').text()).toContain('Subiu de 24 para 38 desde outubro')
    expect(w.get('[data-pulso-motivos]').text()).toContain('Prazo e entrega pesa 58%')
    expect(t(w.get('[data-pulso-item="volta"]').text())).toContain('R$ 18.600 por mês')
    const vazio = await montar(PulsoNegocio, { ciclo: { ...CICLO, nps: null, entender: { motivos: [] }, resultado: null } })
    expect(vazio.find('[data-pulso]').exists()).toBe(false)
  })

  const R: ResultadoToqqi = {
    valor: 18600, clientes: 1, por_mes: CICLO.resultado!.por_mes, medindo: 2, executadas: 3, pendentes: 0, tem_notas: true, comparacao: { com: { total: 6, voltaram: 4 }, sem: { total: 5, voltaram: 1 } }, plano_mensal: 149,
    voltaram: [{ decisao_id: 1, tipo_rotulo: 'x', valor: 18600, voltou_em: '2026-12-10', conversa_em: '2026-12-01', empresa: { id: 1, nome: 'Atacado Norte' } }],
  }
  it('Resultado: o valor, quem comprou de novo e a comparação', async () => {
    entrar()
    apiFalsa({ 'GET /decisoes/resultado': () => R })
    const w = await montar(ResultadoView)
    expect(t(w.get('[data-valor]').text())).toBe('R$ 18.600')
    expect(w.text()).toContain('São 124 vezes a mensalidade do Toqqi.')
    expect(w.get('[data-comparacao]').text()).toContain('4 de 6 compraram de novo')
    expect(w.get('[data-quem-voltou]').text()).toContain('10/12/2026')
  })
  it('Resultado vazio diz o que falta', async () => {
    entrar()
    apiFalsa({ 'GET /decisoes/resultado': () => ({ ...R, valor: 0, clientes: 0, voltaram: [], medindo: 0, tem_notas: false }) })
    expect((await montar(ResultadoView)).get('[data-sem-resultado]').text()).toContain('Conecte o Bling ou o Omie.')
  })
})

describe('Começar em 3 perguntas', () => {
  const ACHADOS = { empresas: 248, notas: 1180, comparaveis: 90, motivo: null, clientes: 9, valor: 52300, maiores: [{ empresa: { id: 1, nome: 'Atacado Norte' }, sinal: 'parou', valor: 9000, dias: 40 }] }
  const conectores = (omie: boolean) => ({ rdstation_crm: { conectado: false }, omie: { conectado: omie, notas_lendo: false }, bling: { disponivel: true, conectado: false }, pipedrive: { conectado: false }, hubspot: { conectado: false } })
  const base = (omie: boolean) => ({
    'GET /integracoes/conectores': () => conectores(omie),
    'GET /decisoes/achados': () => (omie ? ACHADOS : { ...ACHADOS, empresas: 0, notas: 0, clientes: 0, valor: 0, comparaveis: 0, maiores: [], motivo: 'sem_notas' }),
    'GET /envios/configuracao': () => ({ envios_ativos: false, canal: 'email', descanso_dias: 30 }),
    'GET /responsaveis': () => [{ id: 5, nome: 'Rita Gomes' }, { id: 6, nome: 'Felipe Reis' }],
  })

  it('com o ERP conectado: liga a pergunta, confere as decisões e mostra o dinheiro em jogo', async () => {
    entrar(['decisoes.aceitar'], 'admin')
    const { chamadas } = apiFalsa({ ...base(true), 'PATCH /integracoes/conectores/omie': () => ({ conectado: true }), 'PUT /envios/configuracao': () => ({ envios_ativos: true, canal: 'email', descanso_dias: 30 }) })
    const w = await montar(ComecarView, {}, '/comecar')
    expect(w.get('[data-voz]').text()).toBe('Já li 248 clientes e 1.180 notas fiscais do Omie. Faltam duas perguntas.')
    await w.get('button[aria-label^="Quando perguntar"]').trigger('click')
    await w.findAll('[role=option]').find((o) => o.text() === '7 dias depois')!.trigger('click')
    await w.get('[data-ligar]').trigger('click')
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'PATCH')?.corpo).toEqual({ pesquisar_ao_faturar: true, dias_apos_nota: 7 })
    expect(chamadas.find((c) => c.metodo === 'PUT')?.corpo).toEqual({ envios_ativos: true })
    expect(w.get('[data-passo-comecar="3"]').text()).toContain('ana@alfa.com.br')
    await w.get('[data-terminar]').trigger('click')
    await flushPromises()
    expect(t(w.get('[data-achado]').text())).toBe('Pronto. Já achei R$ 52.300 por mês em jogo.')
    expect(w.get('[data-maiores]').text()).toContain('parou há 40 dias')
    expect(w.get('[data-ir-inicio]').attributes('href')).toBe('/inicio')
  })

  it('sem sistema: um botão por caminho; ir à planilha não liga envio nenhum', async () => {
    entrar(['decisoes.aceitar'], 'admin')
    const { chamadas } = apiFalsa(base(false))
    const w = await montar(ComecarView, {}, '/comecar')
    expect(w.findAll('[data-fonte]').map((f) => f.attributes('data-fonte'))).toEqual(['bling', 'omie', 'rdstation', 'pipedrive', 'hubspot', 'planilha', 'api'])
    await w.get('[data-fonte="planilha"]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/contatos/importar')
    expect(chamadas.every((c) => c.metodo === 'GET')).toBe(true)
  })

  it('quem já tem os clientes aqui vai direto para a pesquisa (?passo=2); "Agora não" não liga nada', async () => {
    entrar(['decisoes.aceitar'], 'admin')
    const { chamadas } = apiFalsa({ ...base(false), 'GET /decisoes/achados': () => ({ ...ACHADOS, notas: 0, clientes: 0, maiores: [], motivo: 'sem_notas' }) })
    const w = await montar(ComecarView, {}, '/comecar?passo=2')
    expect(w.get('[data-voz]').text()).toBe('Você já tem 248 clientes. Faltam duas perguntas.')
    await w.get('[data-pular]').trigger('click')
    expect(w.find('[data-passo-comecar="3"]').exists()).toBe(true)
    expect(chamadas.every((c) => c.metodo === 'GET')).toBe(true)
  })

  it('sem achados, o motivo é dito como ele é', () => {
    const a = { ...ACHADOS, clientes: 0, valor: 0, maiores: [] }
    expect(semAchados({ ...a, motivo: 'notas_paradas' }, false)).toContain('mais de 7 dias')
    expect(semAchados({ ...a, motivo: 'queda_geral' }, false)).toContain('não acuso ninguém')
    expect(semAchados(a, false)).toContain('ninguém está comprando bem menos')
    expect(semAchados(a, true)).toContain('Ainda estou lendo')
  })
})
