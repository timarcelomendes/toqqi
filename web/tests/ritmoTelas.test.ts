// O visual novo: quem vê (a conta de demonstração), Hoje e a linha do cliente no computador e no celular, e Procurar. O que
// a tela mostra é o que sai: a frase trocada, os segundos de desfazer, "Agora não" até amanhã e "Não precisa" com o motivo.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import type { CarteiraRitmo, Decisao, HistoriaCliente, ToquePronto } from '@/api'
import LayoutLogado from '@/layouts/LayoutLogado.vue'
import ClienteCelular from '@/modulos/ritmo/ClienteCelular.vue'
import HojeCelular from '@/modulos/ritmo/HojeCelular.vue'
import Palco from '@/modulos/ritmo/Palco.vue'
import ProcurarView from '@/modulos/ritmo/ProcurarView.vue'
import { limparRitmo } from '@/modulos/ritmo/usarRitmo'
import { useSessaoStore } from '@/stores/sessao'
import { apiFalsa, type Chamada } from './apiFalsa'
import { cliente, decisao } from './ritmoDados'

const t = (s: string) => s.replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim()
const espera = (ms: number) => new Promise((r) => setTimeout(r, ms))
const HOJE = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo' }).format(new Date())
const EQUIPE = [{ id: 6, nome: 'Felipe Reis', tem_email: true }, { id: 5, nome: 'Rita Gomes', tem_email: true }]
const PARADA = { tipo: 'queda_compras', dados: { sinal: 'parou', dias: 32, intervalo: 10, ultima_em: HOJE, normal: 6400, atual: 0 } } as const

let router: Router
function entrar(demonstracao = true, permissoes = ['contatos.ver', 'contatos.editar', 'decisoes.aceitar', 'respostas.ver', 'painel.ver', 'formularios.ver']) {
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
      hoje: HOJE, dias: 120, motivo: null, notas_ate: HOJE, total: 3, situacoes: { no_ritmo: 2, parou: 1 },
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
  await espera(950)
  await flushPromises()
}
const pedido = (chamadas: Chamada[], metodo: string, caminho: string) => chamadas.filter((c) => c.metodo === metodo && c.caminho === caminho)

beforeEach(() => {
  setActivePinia(createPinia())
  limparRitmo()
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
    await vi.waitFor(() => expect(w.find('[data-ritmo]').exists()).toBe(true))
    expect(document.documentElement.classList.contains('ritmo')).toBe(true)
    expect(w.get('#conteudo').text()).toContain('outra')
    const visiveis = w.findAll('nav[aria-label=Toqqi] a[data-lugar]').filter((a) => a.attributes('aria-hidden') !== 'true')
    expect(visiveis.map((a) => a.text())).toEqual(['O que dizem', 'Hoje', 'A pesquisa'].flatMap((n) => (n === 'Hoje' ? ['O que voltou', 'Hoje'] : [n])))
    w.unmount()
    expect(document.documentElement.classList.contains('ritmo')).toBe(false)

    setActivePinia(createPinia())
    entrar(false)
    const antigo = await montar(LayoutLogado, {}, '/respostas')
    expect(antigo.find('[data-ritmo]').exists()).toBe(false)
    expect(antigo.find('#menu-lateral').exists()).toBe(true)
    antigo.unmount()
  })
  it('no visual novo, /inicio é a tela Hoje', async () => {
    api(FILA)
    entrar(true)
    const w = await montar(LayoutLogado)
    await vi.waitFor(() => expect(w.find('[data-palco=hoje]').exists()).toBe(true))
    await vi.waitFor(() => expect(t(w.get('[data-titulo]').text())).toBe('Dois clientes deram sinal e pedem um toque.'))
    expect(w.text()).not.toContain('antigo')
    w.unmount()
  })
})

describe('Hoje, no computador', () => {
  const props = { lugar: 'hoje', empresaId: null, largura: 1440 }
  it('dar um toque manda o que está na frase, passa ao próximo e dá para desfazer', async () => {
    const { chamadas } = api(FILA)
    entrar()
    const w = await montar(Palco, props)
    expect(t(w.get('[data-fato]').text())).toBe('Juntos, compram R$ 6.000 por mês.')
    expect(t(w.get('[data-fala]').text())).toContain('“A entrega atrasou.”')
    expect(t(w.get('[data-frase]').text())).toBe('Rita dá um toque em Paula hoje, por WhatsApp.')
    await trocar(w, 'Quem fala', 'Felipe')
    expect((w.get('[data-mensagem]').element as HTMLTextAreaElement).value).toBe('Olá, Paula! Aqui é Felipe, da Alfa. Podemos conversar?')
    await darToque(w)
    expect(pedido(chamadas, 'POST', '/decisoes/7/aceitar')[0]!.corpo).toEqual({ responsavel_id: 6, texto: 'Olá, Paula! Aqui é Felipe, da Alfa. Podemos conversar?', folga: 20 })
    expect(t(w.get('[data-titulo]').text())).toBe('Um cliente deu sinal e pede um toque.')
    expect(t(w.get('[data-recado]').text())).toBe('Felipe já vai falar com Paula. Desfazer')
    expect(w.text()).toContain('Já vistos hoje')
    expect(t(w.get('[data-frase]').text())).toContain('um toque em Lúcia')
    await w.get('[data-desfazer]').trigger('click')
    await flushPromises()
    expect(pedido(chamadas, 'POST', '/decisoes/7/desfazer')).toHaveLength(1)
    expect(t(w.get('[data-frase]').text())).toContain('um toque em Paula')
  })
  it('"Agora não" guarda até amanhã; "Não precisa" pede o motivo; no fim, por hoje é isso', async () => {
    const { chamadas } = api(FILA)
    entrar()
    let w = await montar(Palco, props)
    await w.get('[data-adiar]').trigger('click')
    expect(t(w.get('[data-recado]').text())).toBe('Atacado Norte fica para amanhã. Desfazer')
    expect(w.text()).toContain('Volto a lembrar amanhã')
    // recarregar a página não traz de volta
    w.unmount()
    limparRitmo()
    w = await montar(Palco, props)
    expect(t(w.get('[data-frase]').text())).toContain('um toque em Lúcia')
    await w.get('[data-nao-precisa]').trigger('click')
    await w.get('[data-motivo=eu_mesmo]').trigger('click')
    await flushPromises()
    expect(pedido(chamadas, 'POST', '/decisoes/8/recusar')[0]!.corpo).toEqual({ motivo: 'eu_mesmo' })
    expect(t(w.get('[data-titulo]').text())).toBe('Tudo visto. Por hoje é isso.')
    expect(t(w.get('[data-fato]').text())).toBe('Um ficou para amanhã.')
    expect(w.text()).toContain('Não precisa: eu mesmo cuido')
    expect(w.find('[data-dar-toque]').exists()).toBe(false)
    // e dá para ver agora o que ficou para amanhã
    await w.findAll('button').find((b) => b.text().includes('Ver agora'))!.trigger('click')
    expect(t(w.get('[data-frase]').text())).toContain('um toque em Paula')
  })
  it('sem ninguém para avisar, a conversa abre no próprio WhatsApp', async () => {
    const abrir = vi.spyOn(window, 'open').mockReturnValue(null)
    api([decisao({ responsavel: null })])
    entrar()
    const w = await montar(Palco, props)
    expect(t(w.get('[data-frase]').text())).toBe('Você dá um toque em Paula hoje, por WhatsApp.')
    expect(w.get('[data-o-que-acontece]').text()).toContain('A conversa abre no seu WhatsApp')
    await darToque(w)
    expect(abrir).toHaveBeenCalledWith(`https://wa.me/5511988887777?text=${encodeURIComponent('Olá, Paula! Aqui é Rita, da Alfa. Podemos conversar?')}`, '_blank', 'noopener')
    expect(w.get('[data-recado]').text()).toContain('está aberta no WhatsApp')
  })
  it('por telefone, o número aparece para ligar; no celular, a ligação abre no próprio toque', async () => {
    const abrir = vi.spyOn(window, 'open').mockReturnValue(null)
    const porTelefone = decisao({ responsavel: null, canal: 'ligacao', canais: [{ valor: 'ligacao', rotulo: 'Ligação' }], celular: null, texto: 'Ligar para Paula e perguntar do pedido.' })
    api([porTelefone])
    entrar()
    const w = await montar(Palco, props)
    expect(t(w.get('[data-frase]').text())).toBe('Você dá um toque em Paula hoje, por telefone.')
    await darToque(w)
    const link = w.get('[data-recado] [data-abrir]')
    expect([link.attributes('href'), link.text()]).toEqual(['tel:+5511988887777', '(11) 98888-7777'])
    expect(abrir).not.toHaveBeenCalled()
    w.unmount()
    limparRitmo()
    api([porTelefone])
    const c = await montar(HojeCelular)
    await darToque(c)
    expect(abrir).toHaveBeenCalledWith('tel:+5511988887777', '_self', 'noopener')
    expect(c.get('[data-aviso-toque] [data-abrir]').text()).toBe('(11) 98888-7777')
  })
  it('se alguém decidiu antes, diz e relê a fila', async () => {
    const conflito = () => new Response(JSON.stringify({ erro: { codigo: 'ja_decidida', mensagem: 'Esta decisão já foi decidida.' } }), { status: 409 })
    const { chamadas } = api(FILA, { 'POST /decisoes/:id/aceitar': conflito })
    entrar()
    const w = await montar(Palco, props)
    await w.get('[data-mensagem]').setValue('Minha mensagem, do meu jeito.')
    await darToque(w)
    expect(w.get('[role=alert]').text()).toBe('Esta decisão já foi decidida.')
    expect(pedido(chamadas, 'GET', '/decisoes/resumo')).toHaveLength(2)
    // reler a fila não apaga o que a pessoa escreveu
    expect((w.get('[data-mensagem]').element as HTMLTextAreaElement).value).toBe('Minha mensagem, do meu jeito.')
  })
  it('mensagem curta demais não sai', async () => {
    const { chamadas } = api(FILA)
    entrar()
    const w = await montar(Palco, props)
    await w.get('[data-mensagem]').setValue('Oi')
    await w.get('[data-dar-toque]').trigger('click')
    expect(w.get('[role=alert]').text()).toContain('Escreva a mensagem')
    expect(pedido(chamadas, 'POST', '/decisoes/7/aceitar')).toHaveLength(0)
  })
  it('conta nova: diz por onde começar', async () => {
    api([], {}, { total: 0, clientes: [], situacoes: {}, motivo: 'sem_notas' })
    entrar(true, ['contatos.ver', 'importacao.usar'])
    const w = await montar(Palco, props)
    expect(t(w.get('[data-titulo]').text())).toBe('Ainda não conheço os seus clientes.')
    expect(w.find('a[href="/contatos/importar"]').exists()).toBe(true)
  })
  it('carteira grande: a fila mostra sete e os números contam todos', async () => {
    const muitos = Array.from({ length: 9 }, (_, i) => decisao({ id: 20 + i, empresa: { id: 100 + i, nome: `Cliente ${i}` } }))
    api(muitos, {}, { total: 160, situacoes: { no_ritmo: 150, parou: 10 }, clientes: Array.from({ length: 40 }, (_, i) => cliente({ id: 100 + i, nome: `Cliente ${i}` })) })
    entrar()
    const w = await montar(Palco, props)
    expect(w.text()).toContain('141 no ritmo, os 31 maiores')
    expect(w.text()).toContain('Ver os 160 clientes')
    await w.findAll('button').find((b) => b.text() === 'Mais 2 esperam')!.trigger('click')
    expect(w.findAll('.modo-fila')).toHaveLength(8)
  })
})

describe('a linha do cliente', () => {
  const pronto = (id: number, nome: string, extra: Partial<ToquePronto> = {}): ToquePronto => ({
    ...decisao({ tipo: 'toque', contato: { id, nome, telefone: '5511988887777' }, texto: `Olá, ${nome.split(' ')[0]}! Aqui é Rita. Precisa de algo?`, mensagens: { whatsapp: { original: `Olá, ${nome.split(' ')[0]}! Aqui é Rita. Precisa de algo?`, assunto: null } } }), id: null, ...extra,
  })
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
    const w = await montar(Palco, { lugar: 'cliente', empresaId: 1, largura: 1440 })
    expect(t(w.get('[data-titulo]').text())).toMatch(/^Atacado Norte volta /)
    await trocar(w, 'Com quem falar', 'Otávio')
    expect((w.get('[data-mensagem]').element as HTMLTextAreaElement).value).toContain('Olá, Otávio!')
    await darToque(w)
    expect(pedido(chamadas, 'POST', '/ritmo/clientes/1/toque')[0]!.corpo).toEqual({ contato_id: 3, folga: 20 })
    expect(t(w.get('[data-titulo]').text())).toBe('Atacado Norte já teve seu toque.')
    await w.get('[data-desfazer]').trigger('click')
    await flushPromises()
    expect(pedido(chamadas, 'POST', '/decisoes/70/desfazer')).toHaveLength(1)
    expect(w.find('[data-dar-toque]').exists()).toBe(true)
  })
  it('trocar quem cuida muda o cadastro; cliente que não existe é dito', async () => {
    const { chamadas } = api([], { 'PATCH /empresas/:id': () => ({}) })
    entrar()
    const w = await montar(Palco, { lugar: 'cliente', empresaId: 1, largura: 1440 })
    await trocar(w, 'Quem cuida', 'Felipe')
    expect(pedido(chamadas, 'PATCH', '/empresas/1')[0]!.corpo).toEqual({ responsavel_id: 6 })
    expect(w.get('[data-ficha]').text()).toContain('(11) 98888-7777')
    w.unmount()
    limparRitmo()
    api([], { 'GET /ritmo/clientes/:id': () => new Response(JSON.stringify({ erro: { codigo: 'nao_encontrado', mensagem: 'x' } }), { status: 404 }) })
    const outro = await montar(Palco, { lugar: 'cliente', empresaId: 99, largura: 1440 })
    expect(t(outro.get('[data-titulo]').text())).toBe('Não achei esse cliente.')
  })
  it('no celular, os acontecimentos vêm do mais antigo ao mais novo, e o toque fica embaixo', async () => {
    api([], {
      'GET /ritmo/clientes/:id': () => historia({
        prontos: [pronto(2, 'Paula Lima')],
        historia: [
          { tipo: 'resposta', id: 9, dia: 5, quem: 'Paula Lima', nota: 9, tipo_nota: 'nps', grupo: 'promotor', texto: 'Ótimo.' },
          { tipo: 'resposta', id: 8, dia: 30, quem: 'Paula Lima', nota: 4, tipo_nota: 'nps', grupo: 'detrator', texto: 'Atrasou.' },
        ],
      }),
    })
    entrar()
    vi.stubGlobal('scrollTo', vi.fn())
    const w = await montar(ClienteCelular, { empresaId: 1 })
    expect(w.get('[data-titulo]').text()).toBe('Atacado Norte')
    const texto = t(w.text())
    expect(texto.indexOf('Atrasou.')).toBeLessThan(texto.indexOf('Ótimo.'))
    expect(texto.indexOf('Ótimo.')).toBeLessThan(texto.indexOf('dá um toque em Paula'))
  })
})

describe('Hoje, no celular', () => {
  it('um por vez, com o aviso no alto; arrastar para o lado é "Agora não"', async () => {
    api(FILA)
    entrar()
    const w = await montar(HojeCelular)
    expect(w.get('[data-canto]').text()).toBe('1 de 2')
    expect(w.get('[data-titulo]').text()).toBe('Atacado Norte')
    await darToque(w)
    expect(t(w.get('[data-aviso-toque]').text())).toContain('Rita já vai falar com Paula.')
    expect(w.get('[data-titulo]').text()).toBe('Pequi Marista')
    expect(w.get('[data-canto]').text()).toBe('2 de 2')
    const el = w.get('[data-hoje-celular]')
    el.element.dispatchEvent(new MouseEvent('pointerdown', { clientX: 300, clientY: 200, bubbles: true }))
    el.element.dispatchEvent(new MouseEvent('pointerup', { clientX: 180, clientY: 210, bubbles: true }))
    await flushPromises()
    expect(t(w.get('[data-titulo]').text())).toBe('Um toque dado.Um ficou para amanhã.Por hoje é isso.Amanhã eu olho de novo.')
    expect(w.text()).toContain('Padaria Sol')
  })
})

describe('Procurar', () => {
  it('acha o cliente pelo nome ou pelo contato e abre com Enter', async () => {
    const { chamadas } = api([], { 'GET /ritmo/procurar': (c) => ({ clientes: c.url.searchParams.get('busca') ? [{ id: 4, nome: 'Padaria Sol', contato: 'Lia Souza' }] : [{ id: 1, nome: 'Atacado Norte', contato: null }] }) })
    entrar()
    const w = await montar(ProcurarView)
    expect(w.get('[data-achados]').text()).toContain('Quem mais compra')
    expect(w.text()).toContain('Quem pede um toque hoje?')
    expect(w.text()).not.toContain('Qual é o meu plano?') // sem permissão
    await w.get('input').setValue('lia')
    await espera(250)
    await flushPromises()
    expect(pedido(chamadas, 'GET', '/ritmo/procurar').at(-1)!.url.searchParams.get('busca')).toBe('lia')
    expect(w.get('[data-achados]').text()).toContain('Lia Souza')
    await w.get('input').trigger('keydown', { key: 'Enter' })
    await flushPromises()
    expect(router.currentRoute.value.path).toBe('/contatos/empresas/4')
  })
})
