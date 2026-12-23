// O visual "cara a cara": quem vê (a conta de demonstração), Hoje, um cliente, todos eles, o que disseram, a pesquisa e o que
// voltou. O que a tela mostra é o que sai: a frase trocada, os segundos de desfazer, "Agora não" até amanhã e "Não precisa"
// com o motivo.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import type { CarteiraRitmo, ClienteNaLista, Decisao, HistoriaCliente, PesquisaToqqi, ToquePronto, Vozes } from '@/api'
import LayoutLogado from '@/layouts/LayoutLogado.vue'
import { querProcurar } from '@/modulos/cara/busca'
import ClientesView from '@/modulos/cara/ClientesView.vue'
import ClienteTela from '@/modulos/cara/ClienteTela.vue'
import DisseramView from '@/modulos/cara/DisseramView.vue'
import HojeTela from '@/modulos/cara/HojeTela.vue'
import PesquisaView from '@/modulos/cara/PesquisaView.vue'
import VoltaramView from '@/modulos/cara/VoltaramView.vue'
import { limparDia } from '@/modulos/cara/usarDia'
import { limparPaginas } from '@/modulos/cara/usarPaginas'
import { useSessaoStore } from '@/stores/sessao'
import { apiFalsa, type Chamada } from './apiFalsa'
import { cliente, decisao } from './caraDados'

const t = (s: string) => s.replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim()
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))
const HOJE = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo' }).format(new Date())
const EQUIPE = [{ id: 6, nome: 'Felipe Reis', tem_email: true }, { id: 5, nome: 'Rita Gomes', tem_email: true }]
const PARADA = { tipo: 'queda_compras', dados: { sinal: 'parou', dias: 32, intervalo: 10, ultima_em: HOJE, normal: 6400, atual: 0 } } as const

let router: Router
function entrar(demonstracao = true, permissoes = ['contatos.ver', 'contatos.editar', 'decisoes.aceitar', 'respostas.ver', 'painel.ver', 'formularios.ver', 'envios.ver']) {
  useSessaoStore().definirSessao(
    {
      token: 't', expira_em: '2099-01-01T00:00:00Z',
      usuario: { id: 1, nome: 'Marcelo Mendes', email: 'm@x.com.br', cargo: null, perfil: 'gestor', situacao: 'ativo', email_confirmado: true, ultimo_acesso: null, superadmin: false } as never,
      conta: { id: 1, nome: 'Aurora', plano: null, situacao: 'cortesia', teste_ate: null, demonstracao }, permissoes: permissoes as never,
    },
    false,
  )
}
async function montar(componente: object, props: Record<string, unknown> = {}, caminho = '/inicio'): Promise<VueWrapper> {
  router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/inicio', name: 'inicio', component: { template: '<p>antigo</p>' } }, { path: '/:p(.*)*', component: { template: '<p>outra</p>' } }] })
  await router.push(caminho)
  const w = mount(componente, { props, global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return w
}

/** Uma API que anda: aceitar, recusar e desfazer mudam a fila. */
function api(itens: Decisao[], extra: Record<string, (c: Chamada) => unknown> = {}, carteira: Partial<CarteiraRitmo> = {}) {
  const l = itens.map((d) => ({ ...d }))
  const achar = (c: Chamada) => l.find((x) => x.id === Number(c.caminho.split('/')[2]))!
  const agora = () => new Date().toISOString()
  return apiFalsa({
    'GET /ritmo': () => ({
      hoje: HOJE, dias: 120, motivo: null, notas_ate: HOJE, total: 3, situacoes: { no_ritmo: 2, parou: 1 }, tristes: { total: 0, nome: null },
      clientes: [cliente(), cliente({ id: 2, nome: 'Pequi Marista', situacao: 'parou', proxima: null, compras: [[32, 900], [42, 900]] }), cliente({ id: 3, nome: 'Padaria Sol' })], ...carteira,
    }),
    'GET /decisoes/resumo': () => {
      const p = l.filter((d) => d.situacao === 'pendente')
      return { pendentes: p.length, valor_em_jogo: 0, pausado: false, pode_configurar: true, proximas: p, responsaveis: EQUIPE }
    },
    'GET /decisoes': () => ({ itens: l.filter((d) => d.situacao !== 'pendente'), total: 0, pagina: 1, por_pagina: 30, resumo: {} }),
    'GET /ritmo/clientes/:id': (c) => historia({ cliente: cliente({ id: Number(c.caminho.split('/')[3]) }) }),
    'POST /decisoes/:id/aceitar': (c) => {
      const { quando } = c.corpo as { quando?: string }
      return Object.assign(achar(c), { situacao: 'aceita', decidida_em: agora(), executar_em: new Date(Date.now() + (quando ? 86_400_000 : 20_000)).toISOString(), pode_aceitar: false })
    },
    'POST /decisoes/:id/recusar': (c) => Object.assign(achar(c), { situacao: 'recusada', motivo_recusa: (c.corpo as { motivo: string }).motivo, decidida_em: agora() }),
    'POST /decisoes/:id/desfazer': (c) => Object.assign(achar(c), { situacao: 'pendente', decidida_em: null, executar_em: null, motivo_recusa: null, pode_aceitar: true }),
    ...extra,
  })
}
function historia(extra: Partial<HistoriaCliente> = {}): HistoriaCliente {
  return {
    hoje: HOJE, dias: 180, cliente: cliente(), empresa: { id: 1, ativa: true, perdida_em: null, cliente_desde: null, motivo_perda: null }, historia: [], decisao: null, marcado: null, prontos: [],
    pesquisa_em: null, contatos: [{ id: 2, nome: 'Paula Lima', telefone: '5511988887777', email: 'paula@x.com.br', ativo: true }], equipe: EQUIPE, ...extra,
  }
}
const FILA = [decisao(), decisao({ ...PARADA, id: 8, empresa: { id: 2, nome: 'Pequi Marista' }, contato: { id: 9, nome: 'Lúcia Prado', telefone: null }, texto: 'Olá, Lúcia! Aqui é Rita. Está tudo bem?' })]
const trocar = async (w: VueWrapper, rotulo: string, opcao: string) => {
  await w.get(`button[aria-label^="${rotulo}"]`).trigger('click')
  await w.findAll('[role=option]').find((o) => o.text() === opcao)!.trigger('click')
  await flushPromises()
}
const darToque = async (w: VueWrapper) => {
  await w.get('[data-dar-toque]').trigger('click')
  await espera(1200)
  await flushPromises()
}
const pedido = (chamadas: Chamada[], metodo: string, caminho: string) => chamadas.filter((c) => c.metodo === metodo && c.caminho === caminho)

beforeEach(() => {
  setActivePinia(createPinia())
  limparDia()
  limparPaginas()
  querProcurar.value = false
  localStorage.clear()
  sessionStorage.clear()
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  document.body.innerHTML = ''
  document.documentElement.className = ''
})

describe('quem vê o visual novo', () => {
  it('a conta de demonstração, com as telas antigas dentro da moldura; as outras ficam como estão', async () => {
    api(FILA)
    entrar(true)
    const w = await montar(LayoutLogado, {}, '/respostas')
    await vi.waitFor(() => expect(w.find('[data-cara]').exists()).toBe(true))
    expect(document.documentElement.classList.contains('cara')).toBe(true)
    expect(w.get('#conteudo').text()).toContain('outra')
    expect(w.findAll('.menu [data-lugar]').map((a) => a.text())).toEqual(['Hoje', 'Clientes', 'Respostas', 'Pesquisas', 'Resultado'])
    expect(w.get('[data-lugar][aria-current=page]').text()).toBe('Respostas')
    expect(w.findAll('[data-mais-detalhes] a').map((a) => a.text())).toEqual(['Todas as respostas', 'Painel'])
    w.unmount()
    expect(document.documentElement.classList.contains('cara')).toBe(false)

    setActivePinia(createPinia())
    entrar(false)
    const antigo = await montar(LayoutLogado, {}, '/respostas')
    expect(antigo.find('[data-cara]').exists()).toBe(false)
    expect(antigo.find('#menu-lateral').exists()).toBe(true)
    antigo.unmount()
  })
  it('no visual novo, /inicio é a tela Hoje', async () => {
    api(FILA)
    entrar(true)
    const w = await montar(LayoutLogado)
    await vi.waitFor(() => expect(w.find('[data-hoje] [data-titulo]').exists()).toBe(true))
    expect(w.text()).not.toContain('antigo')
    w.unmount()
  })
})

describe('Hoje', () => {
  const titulo = (w: VueWrapper) => t(w.get('[data-titulo]').text())
  const voz = (w: VueWrapper) => t(w.get('[data-voz]').text())
  it('dar um toque manda o que está na tela, passa ao próximo e dá para desfazer', async () => {
    const { chamadas } = api(FILA)
    entrar()
    const w = await montar(HojeTela)
    expect(voz(w)).toMatch(/^(Bom dia|Boa tarde|Boa noite), Marcelo\. São dois hoje\.$/)
    expect(titulo(w)).toBe('Atacado Norte')
    expect(t(w.get('[data-fala]').text())).toBe('“A entrega atrasou.”')
    expect(t(w.get('[data-frase]').text())).toBe('Rita manda hoje, pelo WhatsApp.')
    await trocar(w, 'Quem fala', 'Felipe')
    expect((w.get('[data-mensagem]').element as HTMLTextAreaElement).value).toBe('Olá, Paula! Aqui é Felipe, da Alfa. Podemos conversar?')
    await darToque(w)
    expect(pedido(chamadas, 'POST', '/decisoes/7/aceitar')[0]!.corpo).toEqual({ responsavel_id: 6, texto: 'Olá, Paula! Aqui é Felipe, da Alfa. Podemos conversar?', folga: 20 })
    expect(voz(w)).toBe('Felipe já vai falar com Paula. Desfazer')
    expect(titulo(w)).toBe('Pequi Marista')
    // quem recebeu o toque continua na fila, à esquerda, com a marca
    expect(w.findAll('[data-na-roda]').map((x) => [x.attributes('data-na-roda'), x.attributes('data-em-cena') !== undefined])).toEqual([['Atacado Norte', false], ['Pequi Marista', true]])
    await w.get('[data-desfazer]').trigger('click')
    await flushPromises()
    expect(pedido(chamadas, 'POST', '/decisoes/7/desfazer')).toHaveLength(1)
    expect(titulo(w)).toBe('Atacado Norte')
  })
  it('por e-mail quem manda é o Toqqi, com o assunto na mensagem', async () => {
    const { chamadas } = api(FILA)
    entrar()
    const w = await montar(HojeTela)
    await trocar(w, 'Por onde falar', 'e-mail')
    expect(t(w.get('[data-frase]').text())).toBe('Eu mando hoje, por e-mail, em nome de Rita.')
    await w.get('[data-assunto]').setValue('Sobre a sua entrega')
    await darToque(w)
    expect(pedido(chamadas, 'POST', '/decisoes/7/aceitar')[0]!.corpo).toMatchObject({ canal: 'email', assunto: 'Sobre a sua entrega', texto: 'Olá, Paula!\n\nQueremos resolver.\n\nRita, Alfa' })
  })
  it('"Agora não" guarda até amanhã; "Não precisa" pede o motivo; no fim, tudo em dia', async () => {
    const { chamadas } = api(FILA)
    entrar()
    let w = await montar(HojeTela)
    await w.get('[data-adiar]').trigger('click')
    expect(voz(w)).toBe('Atacado Norte fica para amanhã. Desfazer')
    // recarregar a página não traz de volta
    w.unmount()
    limparDia()
    w = await montar(HojeTela)
    expect(titulo(w)).toBe('Pequi Marista')
    expect(voz(w)).toBe('Falta um.')
    await w.get('[data-nao-precisa]').trigger('click')
    expect(w.findAll('[data-motivos] button').map((b) => b.text())).toEqual(['Já resolvi', 'Eu mesmo cuido', 'Não é prioridade', 'Outro motivo', 'Voltar'])
    await w.get('[data-motivo=eu_mesmo]').trigger('click')
    await flushPromises()
    expect(pedido(chamadas, 'POST', '/decisoes/8/recusar')[0]!.corpo).toEqual({ motivo: 'eu_mesmo' })
    expect(titulo(w)).toBe('Tudo em dia')
    expect(w.find('[data-dar-toque]').exists()).toBe(false)
    expect(w.get('[data-turma-legenda]').text()).toBe('Seus 3 clientes.')
    // e dá para ver agora o que ficou para amanhã
    await w.get('[data-ver-adiado]').trigger('click')
    expect(titulo(w)).toBe('Atacado Norte')
  })
  it('a turma mostra os outros, cada um com o nome, e leva à tela dele', async () => {
    api(FILA)
    entrar()
    const w = await montar(HojeTela)
    expect(w.findAll('[data-turma] a').map((a) => [a.attributes('aria-label'), a.attributes('href')])).toEqual([['Padaria Sol', '/contatos/empresas/3']])
    expect(w.get('[data-turma-legenda]').text()).toBe('O outro está bem.')
  })
  it('sem ninguém para avisar, a conversa abre no próprio WhatsApp', async () => {
    const abrir = vi.spyOn(window, 'open').mockReturnValue(null)
    api([decisao({ responsavel: null })])
    entrar()
    const w = await montar(HojeTela)
    expect(t(w.get('[data-frase]').text())).toBe('Você manda hoje, pelo WhatsApp.')
    await darToque(w)
    expect(abrir).toHaveBeenCalledWith(`https://wa.me/5511988887777?text=${encodeURIComponent('Olá, Paula! Aqui é Rita, da Alfa. Podemos conversar?')}`, '_blank', 'noopener')
    expect(voz(w)).toContain('A conversa com Paula está aberta no WhatsApp.')
  })
  it('quem não tem e-mail no cadastro não é avisado: a tela diz que a conversa abre aqui', async () => {
    api([decisao({ responsavel: { id: 9, nome: 'Bia Lopes', tem_email: false, tem_teams: false } })])
    entrar()
    const w = await montar(HojeTela)
    expect(w.get('[data-nota]').text()).toBe('Bia não tem e-mail no cadastro, então a conversa abre aqui.')
  })
  it('por telefone, o número aparece para ligar', async () => {
    const abrir = vi.spyOn(window, 'open').mockReturnValue(null)
    api([decisao({ responsavel: null, canal: 'ligacao', canais: [{ valor: 'ligacao', rotulo: 'Ligação' }], celular: null, texto: 'Ligar para Paula e perguntar do pedido.' })])
    entrar()
    const w = await montar(HojeTela)
    expect(t(w.get('[data-frase]').text())).toBe('Você fala hoje, por telefone.')
    await darToque(w)
    const link = w.get('[data-voz] [data-abrir]')
    expect([link.attributes('href'), link.text()]).toEqual(['tel:+5511988887777', '(11) 98888-7777'])
    expect(abrir).not.toHaveBeenCalled()
  })
  it('se alguém decidiu antes, diz e relê a fila, sem apagar o que a pessoa escreveu', async () => {
    const conflito = () => new Response(JSON.stringify({ erro: { codigo: 'ja_decidida', mensagem: 'Esta decisão já foi decidida.' } }), { status: 409 })
    const { chamadas } = api(FILA, { 'POST /decisoes/:id/aceitar': conflito })
    entrar()
    const w = await montar(HojeTela)
    await w.get('[data-mensagem]').setValue('Minha mensagem, do meu jeito.')
    await darToque(w)
    expect(w.get('[role=alert]').text()).toBe('Esta decisão já foi decidida.')
    expect(pedido(chamadas, 'GET', '/decisoes/resumo')).toHaveLength(2)
    expect((w.get('[data-mensagem]').element as HTMLTextAreaElement).value).toBe('Minha mensagem, do meu jeito.')
  })
  it('mensagem curta demais não sai', async () => {
    const { chamadas } = api(FILA)
    entrar()
    const w = await montar(HojeTela)
    await w.get('[data-mensagem]').setValue('Oi')
    await w.get('[data-dar-toque]').trigger('click')
    expect(w.get('[role=alert]').text()).toContain('Escreva a mensagem')
    expect(pedido(chamadas, 'POST', '/decisoes/7/aceitar')).toHaveLength(0)
  })
  it('conta nova: diz por onde começar', async () => {
    api([], {}, { total: 0, clientes: [], situacoes: {}, motivo: 'sem_notas' })
    entrar(true, ['contatos.ver', 'importacao.usar'])
    const w = await montar(HojeTela)
    expect(titulo(w)).toBe('Ainda não conheço os seus clientes.')
    expect(w.find('a[href="/contatos/importar"]').exists()).toBe(true)
  })
  it('ninguém pede um toque: tudo em dia desde cedo', async () => {
    api([])
    entrar()
    const w = await montar(HojeTela)
    expect(titulo(w)).toBe('Tudo em dia')
    expect(w.text()).toContain('Ninguém precisa de um toque hoje.')
  })
})

describe('um cliente', () => {
  const pronto = (id: number, nome: string, extra: Partial<ToquePronto> = {}): ToquePronto => ({
    ...decisao({ tipo: 'toque', contato: { id, nome, telefone: '5511988887777' }, texto: `Olá, ${nome.split(' ')[0]}! Aqui é Rita. Precisa de algo?`, mensagens: { whatsapp: { original: `Olá, ${nome.split(' ')[0]}! Aqui é Rita. Precisa de algo?`, assunto: null } } }), id: null, ...extra,
  })
  const fala = (w: VueWrapper) => t(w.get('[data-fala]').text())
  it('qualquer cliente recebe um toque: escolhe com quem, dá e desfaz', async () => {
    let dado: Decisao | null = null
    const { chamadas } = api([], {
      'GET /ritmo/clientes/:id': () => historia(dado ? { cliente: cliente({ marcado: 0 }), marcado: dado } : { prontos: [pronto(2, 'Paula Lima'), pronto(3, 'Otávio Reis')] }),
      'POST /ritmo/clientes/:id/toque': () => (dado = decisao({ id: 70, tipo: 'toque', situacao: 'aceita', decidida_em: new Date().toISOString(), executar_em: new Date(Date.now() + 20_000).toISOString() })),
      'POST /decisoes/:id/desfazer': () => {
        const d = dado
        dado = null
        return { ...d, situacao: 'desfeita' }
      },
    })
    entrar()
    const w = await montar(ClienteTela, { empresaId: 1 })
    expect(t(w.get('[data-titulo]').text())).toBe('Atacado Norte')
    expect(fala(w)).toMatch(/^Deve comprar de novo /)
    expect(w.find('[data-mensagem]').exists()).toBe(false)
    await w.get('[data-abrir-toque]').trigger('click')
    expect(t(w.get('[data-frase]').text())).toBe('Rita manda hoje para Paula, pelo WhatsApp.')
    expect(w.find('[data-nao-precisa]').exists()).toBe(false)
    await trocar(w, 'Com quem falar', 'Otávio')
    expect((w.get('[data-mensagem]').element as HTMLTextAreaElement).value).toContain('Olá, Otávio!')
    await darToque(w)
    expect(pedido(chamadas, 'POST', '/ritmo/clientes/1/toque')[0]!.corpo).toEqual({ contato_id: 3, folga: 20 })
    expect(fala(w)).toBe('O toque está dado. Agora é com Paula.')
    await w.get('[data-desfazer]').trigger('click')
    await flushPromises()
    expect(pedido(chamadas, 'POST', '/decisoes/70/desfazer')).toHaveLength(1)
    expect(w.find('[data-abrir-toque]').exists()).toBe(true)
  })
  it('o que espera aparece aberto; a resposta que o pediu não se repete na conversa', async () => {
    const respostas = [
      { tipo: 'resposta' as const, id: 4, dia: 1, quem: 'Paula Lima', nota: 4, tipo_nota: 'nps', grupo: 'detrator', texto: 'A entrega atrasou.' },
      { tipo: 'resposta' as const, id: 3, dia: 60, quem: 'Paula Lima', nota: 9, tipo_nota: 'nps', grupo: 'promotor', texto: 'Ótimo.' },
    ]
    api(FILA, { 'GET /ritmo/clientes/:id': () => historia({ decisao: decisao(), historia: respostas }) })
    entrar()
    const w = await montar(ClienteTela, { empresaId: 1 })
    expect(w.find('[data-dar-toque]').exists()).toBe(true)
    expect(w.findAll('[data-conversa] li')).toHaveLength(1)
    expect(w.get('[data-seis-meses]').text()).toContain('Compra a cada 10 dias.')
  })
  it('trocar quem cuida muda o cadastro; cliente que não existe é dito', async () => {
    const { chamadas } = api([], { 'PATCH /empresas/:id': () => ({}) })
    entrar()
    const w = await montar(ClienteTela, { empresaId: 1 })
    await trocar(w, 'Quem cuida', 'Felipe')
    expect(pedido(chamadas, 'PATCH', '/empresas/1')[0]!.corpo).toEqual({ responsavel_id: 6 })
    expect(w.get('[data-ficha]').text()).toContain('(11) 98888-7777')
    w.unmount()
    limparDia()
    api([], { 'GET /ritmo/clientes/:id': () => new Response(JSON.stringify({ erro: { codigo: 'nao_encontrado', mensagem: 'x' } }), { status: 404 }) })
    const outro = await montar(ClienteTela, { empresaId: 99 })
    expect(t(outro.get('[data-titulo]').text())).toBe('Não achei esse cliente.')
  })
})

describe('todos os clientes', () => {
  const na = (id: number, nome: string, extra: Partial<ClienteNaLista> = {}): ClienteNaLista => ({ id, nome, situacao: 'no_ritmo', passo: 10, proxima: 1, por_mes: 100, marcado: null, nota: null, atual: true, contato: null, pede: null, ...extra })
  it('uma carinha por cliente; a busca acha pelo contato, e Enter abre', async () => {
    const { chamadas } = api([], {
      'GET /ritmo/clientes': (c) => {
        const busca = c.url.searchParams.get('busca')
        if (busca) return { hoje: HOJE, total: 1, mais: false, clientes: [na(4, 'Padaria Sol', { contato: 'Lia Souza' })] }
        const segunda = c.url.searchParams.get('pagina') === '2'
        return { hoje: HOJE, total: 3, mais: !segunda, clientes: segunda ? [na(3, 'Bar do Zé')] : [na(2, 'Pequi Marista', { situacao: 'parou', proxima: null, pede: { tipo: 'queda_compras', sinal: 'parou', dias: 32 } }), na(1, 'Atacado Norte')] }
      },
    })
    entrar()
    let w = await montar(ClientesView)
    expect(w.findAll('[data-cliente-na-lista]').map((x) => t(x.text()))).toEqual(['Pequi Maristaparou há 32 dias', 'Atacado Nortevolta amanhã'])
    expect(w.findAll('.rosto.laranja')).toHaveLength(1)
    await w.get('[data-mostrar-mais]').trigger('click')
    await flushPromises()
    expect(w.findAll('[data-cliente-na-lista]')).toHaveLength(3)
    // abrir um cliente e voltar: a lista aparece como estava, e só o começo é lido de novo
    w.unmount()
    const antes = pedido(chamadas, 'GET', '/ritmo/clientes').length
    w = await montar(ClientesView, {}, '/clientes')
    expect(w.findAll('[data-cliente-na-lista]')).toHaveLength(3)
    expect(w.find('[data-mostrar-mais]').exists()).toBe(false)
    expect(pedido(chamadas, 'GET', '/ritmo/clientes')).toHaveLength(antes + 1)
    querProcurar.value = true
    await espera(10)
    expect(document.activeElement).toBe(w.get('input').element)
    await w.get('input').setValue('lia')
    await espera(250)
    await flushPromises()
    expect(pedido(chamadas, 'GET', '/ritmo/clientes').at(-1)!.url.searchParams.get('busca')).toBe('lia')
    expect(w.text()).toContain('fala com Lia Souza')
    expect(router.currentRoute.value.query).toEqual({ busca: 'lia' })
    await w.get('input').trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/contatos/empresas/4')
  })
})

describe('o que eles disseram', () => {
  const vozes = (extra: Partial<Vozes> = {}): Vozes => ({
    hoje: HOJE, dias: 180, total: 99, humores: { feliz: 53, neutro: 22, triste: 24 }, nps: 29, mais: false,
    temas: [{ chave: 'prazo_entrega', rotulo: 'Prazo e entrega', vezes: 9 }, { chave: 'preco_condicoes', rotulo: 'Preço e condições', vezes: 5 }, { chave: 'atendimento', rotulo: 'Atendimento', vezes: 3 }],
    vozes: [{ id: 1, dia: 1, quem: 'Marcos Teles', nota: 4, tipo_nota: 'nps', texto: 'Atrasou.', empresa: { id: 1, nome: 'Meia Ponte' } }], ...extra,
  })
  it('tocar numa carinha ou num assunto mostra só os dela', async () => {
    const { chamadas } = api([], { 'GET /ritmo/vozes': () => vozes() })
    entrar()
    const w = await montar(DisseramView)
    expect(t(w.text())).toContain('99 respostas em seis meses. NPS 29.')
    expect(t(w.get('[data-temas]').text())).toBe('Quem está triste fala de entrega, preço e atendimento.')
    expect(t(w.get('[data-vozes]').text())).toBe('Atrasou.Marcos, Meia Ponte, ontem')
    const busca = () => Object.fromEntries(pedido(chamadas, 'GET', '/ritmo/vozes').at(-1)!.url.searchParams)
    await w.get('[data-humor=feliz]').trigger('click')
    await flushPromises()
    expect(busca()).toEqual({ humor: 'feliz', pagina: '1' })
    await w.findAll('[data-temas] button')[1]!.trigger('click')
    await flushPromises()
    expect(busca()).toEqual({ humor: 'triste', tema: 'preco_condicoes', pagina: '1' })
    expect(router.currentRoute.value.query).toEqual({ humor: 'triste', tema: 'preco_condicoes' })
    // de novo, volta a mostrar todos
    await w.get('[data-humor=triste]').trigger('click')
    await flushPromises()
    expect(busca()).toEqual({ pagina: '1' })
  })
  it('sem resposta nenhuma, leva à pesquisa', async () => {
    api([], { 'GET /ritmo/vozes': () => vozes({ total: 0, humores: { feliz: 0, neutro: 0, triste: 0 }, nps: null, temas: [], vozes: [] }) })
    entrar()
    const w = await montar(DisseramView)
    expect(w.text()).toContain('Ninguém respondeu ainda.')
    expect(w.find('a[href="/pesquisa"]').exists()).toBe(true)
  })
})

describe('a pesquisa', () => {
  const dados = (extra: Partial<PesquisaToqqi> = {}): PesquisaToqqi => ({
    hoje: HOJE, pergunta: { texto: 'De 0 a 10, quanto você recomendaria a Aurora?', tipo_nota: 'nps', formulario_id: 3 }, estado: 'ligado', falta: null, regra: { intervalo_dias: 90, canal: 'email', lembretes: 3 },
    tem_whatsapp: false, pode_mudar: true, sai: { em: 0, pesquisas: 1, lembretes: 3 }, respostas: { convidados: 40, responderam: 25, percentual: 63 }, ...extra,
  })
  it('a carinha muda com a nota e a regra se troca na frase', async () => {
    let regra = dados().regra
    const { chamadas } = api([], {
      'GET /ritmo/pesquisa': () => dados({ regra }),
      'PUT /envios/configuracao': (c) => {
        regra = { ...regra, lembretes: (c.corpo as { lembretes: number }).lembretes }
        return {}
      },
    })
    entrar()
    const w = await montar(PesquisaView)
    const boca = () => w.get('[data-cara-da-nota] .olhar > path').attributes('d')
    const antes = boca()
    await w.get('[data-nota="0"]').trigger('click')
    expect(boca()).not.toBe(antes)
    expect(t(w.get('[data-regra]').text())).toBe('Seus clientes recebem a pergunta a cada 90 dias, por e-mail. Quem não responde, eu lembro até 3 vezes.')
    expect(t(w.get('[data-embaixo]').text())).toBe('Hoje saem uma pesquisa e três lembretes. De cada dez clientes, seis respondem.')
    await trocar(w, 'Quantos lembretes', 'lembro uma vez')
    expect(pedido(chamadas, 'PUT', '/envios/configuracao')[0]!.corpo).toEqual({ lembretes: 1 })
    expect(t(w.get('[data-regra]').text())).toContain('eu lembro uma vez.')
    expect(w.get('[data-embaixo]').text()).toContain('Guardado.')
  })
  it('fora do automático, diz o que acontece e o que fazer; quem não pode mudar só lê', async () => {
    api([], { 'GET /ritmo/pesquisa': () => dados({ estado: 'desligado', falta: { mensagem: 'Os envios estão desligados.', acao: null } }) })
    entrar()
    const w = await montar(PesquisaView)
    expect(w.get('[data-regra]').text()).toBe('A pesquisa está desligada.')
    expect(w.get('[data-resolver]').attributes('href')).toBe('/configuracoes/envios')
    w.unmount()
    api([], { 'GET /ritmo/pesquisa': () => dados({ pode_mudar: false }) })
    const so = await montar(PesquisaView)
    expect(so.findAll('[data-regra] button')).toHaveLength(0)
  })
})

describe('o que voltou', () => {
  const resultado = (extra: object = {}) => ({
    valor: 18000, clientes: 2, por_mes: [], medindo: 1, executadas: 8, pendentes: 4, tem_notas: true, plano_mensal: null, comparacao: { com: { total: 6, voltaram: 4 }, sem: { total: 5, voltaram: 1 } },
    voltaram: [{ decisao_id: 1, tipo_rotulo: 'x', valor: 2100, voltou_em: HOJE, conversa_em: HOJE, empresa: { id: 3, nome: 'Padaria Sol' } }, { decisao_id: 2, tipo_rotulo: 'x', valor: 4400, voltou_em: HOJE, conversa_em: HOJE, empresa: { id: 4, nome: 'Farmácia Vida' } }], ...extra,
  })
  it('quanto, quem e a diferença que o toque fez', async () => {
    api([], { 'GET /decisoes/resultado': () => resultado() })
    entrar()
    const w = await montar(VoltaramView)
    expect(t(w.get('[data-valor]').text())).toBe('R$ 18 mil por mês')
    expect(w.findAll('[data-quem-voltou] li').map((x) => t(x.text()))).toEqual(['Farmácia VidaR$ 4.400', 'Padaria SolR$ 2.100'])
    expect(t(w.get('[data-comparacao]').text())).toBe('Com um toquequatro de seis voltaramSem toqueum de cinco voltou')
    expect(w.findAll('[data-comparacao] .rosto')).toHaveLength(11)
  })
  it('sem resultado ainda, diz o que falta', async () => {
    api([], { 'GET /decisoes/resultado': () => resultado({ clientes: 0, valor: 0, voltaram: [], comparacao: null, medindo: 3 }) })
    entrar()
    const w = await montar(VoltaramView)
    expect(w.get('[data-titulo]').text()).toBe('Ainda estou medindo.')
    expect(w.text()).toContain('três clientes por 60 dias')
  })
})
