// 0036: o Toqqi decide, o gestor dá o aceite. Textos (logica.ts), o cartão de decisão (aceitar, ajustar, recusar), a tela
// de Decisões, o cartão do Início, a configuração com as Regras da casa e o item no menu.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, RouterView } from 'vue-router'
import { defineComponent, h, type Component } from 'vue'
import type { Decisao } from '@/api'
import { avisos } from '@/composables/avisos'
import { limparDecisoes } from '@/composables/decisoes'
import { filtrarNavegacao, navegacaoPrincipal } from '@/layouts/navegacao'
import { useSessaoStore } from '@/stores/sessao'
import { aoAceitar, quando, resultadoTexto, situacaoTexto, validarAjuste } from '@/modulos/decisoes/logica'
import CartaoDecisao from '@/modulos/decisoes/CartaoDecisao.vue'
import DecisoesView from '@/modulos/decisoes/DecisoesView.vue'
import ParaVoceDecidir from '@/modulos/inicio/ParaVoceDecidir.vue'
import ConfigDecisoesView from '@/modulos/configuracoes/ConfigDecisoesView.vue'
import DecidirView from '@/modulos/decisoes/DecidirView.vue'
import { apiFalsa, erro422 } from './apiFalsa'

/** O texto sem o espaço que não quebra (o R$ do Intl). */
const t = (s: string) => s.replace(/\u00a0/g, ' ')

function entrar(permissoes: string[] = ['decisoes.aceitar', 'acoes.ver', 'acoes.tratar']) {
  useSessaoStore().definirSessao(
    {
      token: 't',
      expira_em: '2099-01-01T00:00:00Z',
      usuario: { id: 1, nome: 'Ana', email: 'ana@alfa.com.br', cargo: null, perfil: 'gestor', situacao: 'ativo', email_confirmado: true, ultimo_acesso: null, superadmin: false },
      conta: { id: 1, nome: 'Alfa', plano: null, situacao: 'ativa', teste_ate: null },
      permissoes,
    },
    false,
  )
}

function decisao(extra: Partial<Decisao> = {}): Decisao {
  return {
    id: 7,
    camada: 'cliente',
    camada_rotulo: 'Cliente',
    tipo: 'retorno_detrator',
    tipo_rotulo: 'Retorno ao cliente insatisfeito',
    titulo: 'Rita manda hoje uma mensagem no WhatsApp para Paula Lima (Atacado Norte)',
    porque: 'Nota 2 (NPS) em 21/12: "A entrega atrasou". Tema: Prazo e entrega.',
    dados: {},
    valor_em_jogo: 6500,
    canal: 'whatsapp',
    canal_rotulo: 'WhatsApp do responsável',
    canais: [
      { valor: 'whatsapp', rotulo: 'WhatsApp do responsável' },
      { valor: 'email', rotulo: 'E-mail' },
    ],
    texto: 'Olá, Paula! Aqui é Rita, da Alfa. Vi a sua avaliação. Podemos conversar hoje?',
    assunto: null,
    texto_origem: 'ia',
    escrevendo: false,
    alternativa: 'E-mail: sai pela plataforma sem depender do responsável.',
    expira_em: '2099-01-02T13:00:00Z',
    situacao: 'pendente',
    ajustada: false,
    aceite: null,
    decidida_por: null,
    decidida_em: null,
    motivo_recusa: null,
    motivo_rotulo: null,
    motivo_detalhe: null,
    executar_em: null,
    executada_em: null,
    erro: null,
    resultado: null,
    criada_em: '2099-01-01T13:00:00Z',
    acao_id: 3,
    resposta_id: 4,
    empresa: { id: 1, nome: 'Atacado Norte' },
    contato: { id: 2, nome: 'Paula Lima', telefone: '5511988887777' },
    responsavel: { id: 5, nome: 'Rita Gomes', tem_email: true, tem_teams: false },
    link_whatsapp: null,
    pede_caso_a_caso: false,
    pode_aceitar: true,
    ...extra,
  }
}

const EXECUTADA = (extra: Partial<Decisao> = {}) =>
  decisao({
    situacao: 'executada',
    aceite: 'caso_a_caso',
    decidida_por: 'Ana',
    decidida_em: '2099-01-01T14:00:00Z',
    executada_em: '2099-01-01T14:00:00Z',
    link_whatsapp: 'https://wa.me/5511988887777?text=Ol%C3%A1',
    pode_aceitar: false,
    ...extra,
  })

async function montar(componente: Component, caminho = '/'): Promise<VueWrapper> {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/decisoes', component: DecisoesView },
      { path: '/configuracoes/decisoes', component: ConfigDecisoesView },
      { path: '/decidir/:token', component: DecidirView },
      { path: '/:qualquer(.*)*', component: componente },
    ],
  })
  await router.push(caminho)
  await router.isReady()
  const w = mount(defineComponent({ render: () => h(RouterView) }), { global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return w
}

beforeEach(() => {
  setActivePinia(createPinia())
  limparDecisoes()
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
  avisos.splice(0)
  document.body.innerHTML = ''
})

describe('textos', () => {
  it('quando vale: hoje, amanhã ou a data', () => {
    const agora = new Date('2026-12-21T12:00:00-03:00')
    expect(quando('2026-12-21T18:30:00-03:00', agora)).toBe('hoje às 18:30')
    expect(quando('2026-12-22T10:00:00-03:00', agora)).toBe('amanhã às 10:00')
    expect(quando('2026-12-23T10:00:00-03:00', agora)).toBe('23/12 às 10:00')
  })

  it('o que acontece ao aceitar, por canal e por quem recebe', () => {
    const d = decisao()
    expect(aoAceitar(d)).toBe('Rita recebe a mensagem pronta e manda do próprio WhatsApp, e o plano de ação começa.')
    expect(aoAceitar({ ...d, responsavel: { ...d.responsavel!, tem_email: false } })).toContain(
      'A mensagem fica pronta aqui para você mandar pelo WhatsApp (Rita não tem e-mail no cadastro)',
    )
    expect(aoAceitar({ ...d, canal: 'email' })).toBe('O Toqqi manda o e-mail para Paula no horário de envios da conta, e o plano de ação começa.')
    expect(aoAceitar({ ...d, canal: 'ligacao' })).toBe('Rita recebe o roteiro e o telefone para ligar, e o plano de ação começa.')
    expect(aoAceitar({ ...d, canal: 'ligacao', responsavel: null })).toBe('O roteiro fica aqui para quem for ligar, e o plano de ação começa.')
  })

  it('situação e resultado das tomadas', () => {
    const agora = new Date('2099-01-01T15:00:00Z')
    expect(situacaoTexto(EXECUTADA({ ajustada: true }), agora)).toBe('Aceita por Ana em 01/01, com ajustes.')
    expect(situacaoTexto(decisao({ situacao: 'recusada', decidida_por: 'Ana', decidida_em: '2099-01-01T14:00:00Z', motivo_rotulo: 'Já foi resolvido' }), agora)).toBe(
      'Recusada por Ana em 01/01: Já foi resolvido.',
    )
    expect(situacaoTexto(decisao({ canal: 'email', situacao: 'aceita', decidida_por: 'Ana', executar_em: '2099-01-02T11:00:00Z' }), agora)).toBe(
      'Aceita por Ana. O e-mail sai amanhã às 08:00, quando abre o horário de envios.',
    )
    expect(situacaoTexto(decisao({ situacao: 'expirada' }), agora)).toBe('Expirou sem decisão.')
    expect(situacaoTexto(decisao({ situacao: 'falhou', erro: 'O contato saiu da lista.' }), agora)).toBe('Não saiu: O contato saiu da lista.')
    expect(resultadoTexto(EXECUTADA())).toBe('Medindo o resultado: o Toqqi confere as compras por até 60 dias.')
    const base = { voltou: true, voltou_em: '2099-01-10T12:00:00Z', nota_depois: 9, acao_concluida: true, perdida: false, sem_compras: false }
    expect(resultadoTexto(EXECUTADA({ resultado: base }))).toBe('Voltou a comprar em 10/01/2099, nota seguinte 9.')
    expect(resultadoTexto(EXECUTADA({ resultado: { ...base, voltou: false, voltou_em: null, nota_depois: null, sem_compras: true } }))).toBe(
      'Sem notas fiscais para medir a compra (conecte o seu ERP).',
    )
    expect(resultadoTexto(decisao())).toBeNull()
  })

  it('o ajuste precisa de mensagem, menos na ligação', () => {
    expect(validarAjuste('whatsapp', 'oi')).toEqual({ texto: 'Escreva a mensagem (pelo menos uma frase).' })
    expect(validarAjuste('ligacao', '')).toEqual({})
    expect(validarAjuste('email', 'Olá, tudo bem? Podemos conversar?')).toEqual({})
  })
})

describe('cartão de decisão', () => {
  it('mostra o porquê, o valor, a mensagem e aceita com um toque', async () => {
    entrar()
    const { chamadas } = apiFalsa({ 'POST /decisoes/:id/aceitar': () => EXECUTADA() })
    const w = await montar(defineComponent({ render: () => h(CartaoDecisao, { decisao: decisao(), onAtualizada: (d: Decisao) => (atualizada = d) }) }))
    let atualizada: Decisao | null = null
    expect(w.get('h3').text()).toBe('Rita manda hoje uma mensagem no WhatsApp para Paula Lima (Atacado Norte)')
    expect(t(w.get('[data-valor-em-jogo]').text())).toContain('R$ 6.500,00/mês em jogo')
    expect(w.get('[data-texto]').text()).toContain('Olá, Paula!')
    expect(w.text()).toContain('escrita pela IA')
    expect(w.get('[data-alternativa]').text()).toContain('Outra opção que o Toqqi pesou')
    expect(w.text()).toContain('Ao aceitar: Rita recebe a mensagem pronta')
    await w.get('[data-aceitar]').trigger('click')
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'POST')?.corpo).toEqual({})
    expect(atualizada).not.toBeNull()
    expect(avisos.at(-1)?.mensagem).toBe('Decisão aceita.')
  })

  it('tomada: a situação, o link do WhatsApp e o plano de ação; sem permissão, sem botões', async () => {
    entrar()
    const w = await montar(defineComponent({ render: () => h(CartaoDecisao, { decisao: EXECUTADA() }) }))
    expect(w.find('[data-aceitar]').exists()).toBe(false)
    expect(w.get('[data-situacao-texto]').text()).toBe('Aceita por Ana em 01/01.')
    expect(w.get('[data-abrir-whatsapp]').attributes('href')).toBe('https://wa.me/5511988887777?text=Ol%C3%A1')
    expect(w.get('[data-resultado]').text()).toContain('Medindo o resultado')
    const semPermissao = await montar(defineComponent({ render: () => h(CartaoDecisao, { decisao: decisao({ pode_aceitar: false }) }) }))
    expect(semPermissao.find('[data-aceitar]').exists()).toBe(false)
    expect(semPermissao.text()).toContain('Só quem aceita as decisões do Toqqi pode decidir esta.')
  })

  it('ajustar: trocar de canal sem escrever usa a mensagem do canal novo; com regra da casa', async () => {
    entrar()
    const { chamadas } = apiFalsa({ 'POST /decisoes/:id/aceitar': () => EXECUTADA({ canal: 'email', ajustada: true }) })
    const w = await montar(defineComponent({ render: () => h(CartaoDecisao, { decisao: decisao() }) }))
    await w.get('[data-ajustar]').trigger('click')
    await flushPromises()
    const modal = document.body.querySelector('[data-modal-ajustar]')!
    const email = [...document.body.querySelectorAll('input[type="radio"]')].find((i) => (i as HTMLInputElement).value === 'email') as HTMLInputElement
    email.click()
    await flushPromises()
    expect(document.body.querySelector('[data-texto-canal-novo]')).not.toBeNull()
    expect(document.body.querySelector('[data-campo-assunto]')).not.toBeNull()
    const caixa = [...modal.querySelectorAll('input[type="checkbox"]')][0] as HTMLInputElement
    caixa.click()
    await flushPromises()
    const regra = document.body.querySelector('textarea[data-campo-regra]') as HTMLTextAreaElement
    regra.value = 'No e-mail, sempre ofereça uma ligação.'
    regra.dispatchEvent(new Event('input'))
    ;(document.body.querySelector('[data-aceitar-ajustes]') as HTMLButtonElement).click()
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'POST')?.corpo).toEqual({ canal: 'email', regra: 'No e-mail, sempre ofereça uma ligação.' })
    expect(avisos.at(-1)?.mensagem).toBe('Decisão aceita com os ajustes.')
  })

  it('recusar pede o motivo; o erro da API aparece no modal', async () => {
    entrar()
    let vez = 0
    const { chamadas } = apiFalsa({
      'POST /decisoes/:id/recusar': () => (vez++ ? decisao({ situacao: 'recusada', motivo_recusa: 'eu_mesmo', motivo_rotulo: 'Eu mesmo vou cuidar' }) : erro422('Confira.', { regra: 'Já tem 30 regras.' })),
    })
    const w = await montar(defineComponent({ render: () => h(CartaoDecisao, { decisao: decisao() }) }))
    await w.get('[data-recusar]').trigger('click')
    await flushPromises()
    const confirmar = () => (document.body.querySelector('[data-confirmar-recusa]') as HTMLButtonElement).click()
    confirmar()
    await flushPromises()
    expect(document.body.textContent).toContain('Escolha o motivo.')
    expect(chamadas).toHaveLength(0)
    ;(document.body.querySelector('[data-motivo="eu_mesmo"] input') as HTMLInputElement).click()
    ;[...document.body.querySelectorAll('[data-modal-recusar] input[type="checkbox"]')].forEach((c) => (c as HTMLInputElement).click())
    await flushPromises()
    const regra = document.body.querySelector('[data-modal-recusar] textarea[data-campo-regra]') as HTMLTextAreaElement
    regra.value = 'Conta grande: o gestor liga.'
    regra.dispatchEvent(new Event('input'))
    confirmar()
    await flushPromises()
    expect(document.body.textContent).toContain('Já tem 30 regras.')
    confirmar()
    await flushPromises()
    expect(chamadas.at(-1)?.corpo).toEqual({ motivo: 'eu_mesmo', detalhe: null, regra: 'Conta grande: o gestor liga.' })
    expect(avisos.at(-1)?.mensagem).toContain('Decisão recusada.')
  })
})

describe('tela de Decisões e Início', () => {
  const RESUMO = { pendentes: 1, valor_em_jogo: 6500, pausado: false, pode_configurar: true }

  it('lista as pendentes; aceitar move para as tomadas; ?abrir mostra a decisão do e-mail', async () => {
    entrar()
    apiFalsa({
      'GET /decisoes': (c) => (c.url.searchParams.get('aba') === 'tomadas' ? { itens: [], total: 0, pagina: 1, por_pagina: 50, resumo: RESUMO } : { itens: [decisao()], total: 1, pagina: 1, por_pagina: 50, resumo: RESUMO }),
      'GET /decisoes/resumo': () => ({ ...RESUMO, proximas: [] }),
      'GET /decisoes/:id': () => EXECUTADA({ id: 99, titulo: 'Decisão antiga' }),
      'POST /decisoes/:id/aceitar': () => EXECUTADA(),
    })
    const w = await montar(defineComponent({ render: () => h('div') }), '/decisoes?abrir=99')
    expect(w.get('[data-destaque]').text()).toContain('Decisão antiga')
    expect(w.text()).toContain('1 decisão espera o seu aceite')
    expect(t(w.text())).toContain('R$ 6.500,00/mês')
    await w.get('[data-aba-pendentes] [data-aceitar]').trigger('click')
    await flushPromises()
    expect(w.find('[data-aba-pendentes] [data-decisao]').exists()).toBe(false)
    expect(w.get('[data-aba-pendentes] [data-vazio]').text()).toContain('Nada esperando você agora.')
    expect(w.findAll('[data-aba-tomadas] [data-decisao]')).toHaveLength(1)
  })

  it('Início: some sem decisões; com 3, mostra 2 e "Ver todas (3)"', async () => {
    entrar()
    apiFalsa({ 'GET /decisoes/resumo': () => ({ ...RESUMO, pendentes: 0, valor_em_jogo: 0, proximas: [] }) })
    const vazio = await montar(ParaVoceDecidir)
    expect(vazio.find('[data-para-voce-decidir]').exists()).toBe(false)
    limparDecisoes()
    apiFalsa({
      'GET /decisoes/resumo': () => ({ ...RESUMO, pendentes: 3, valor_em_jogo: 9000, proximas: [decisao(), decisao({ id: 8 }), decisao({ id: 9 })] }),
    })
    const w = await montar(ParaVoceDecidir)
    expect(w.findAll('[data-decisao]')).toHaveLength(2)
    expect(w.get('[data-ver-todas]').text()).toContain('Ver todas (3)')
    expect(w.text()).toContain('3 decisões do Toqqi esperam o seu aceite')
    // compacto: a mensagem fica recolhida
    expect(w.find('[data-texto]').exists()).toBe(false)
  })

  it('menu: Decisões só para quem aceita', () => {
    const rotulos = (permissoes: string[]) => filtrarNavegacao(navegacaoPrincipal, (p) => permissoes.includes(p), false).map((i) => i.rotulo)
    expect(rotulos(['decisoes.aceitar'])).toContain('Decisões')
    expect(rotulos(['acoes.ver'])).not.toContain('Decisões')
    expect(navegacaoPrincipal.find((i) => i.rotulo === 'Decisões')?.contador).toBe('decisoes')
  })
})

describe('configuração', () => {
  const CONFIG = {
    pausado: false,
    valor_caso_a_caso: null,
    max_por_dia: 20,
    tipos: [
      {
        tipo: 'retorno_detrator',
        rotulo: 'Retorno ao cliente insatisfeito',
        descricao: 'Quando chega uma nota baixa…',
        camada: 'cliente',
        nivel: 'caso_a_caso',
        delegar: false,
        permanente_por: null,
        aceitas_sem_ajuste: 20,
        sugerir_permanente: true,
      },
    ],
    niveis: [
      { valor: 'desligado', rotulo: 'Desligado' },
      { valor: 'caso_a_caso', rotulo: 'Aceite caso a caso' },
      { valor: 'permanente', rotulo: 'Aceite permanente' },
    ],
    motivos: [],
    min_para_permanente: 20,
    regras: [{ id: 1, texto: 'Tom formal com indústrias', origem: 'gestor', tipo: null, decisao_id: null, criada_em: '2026-12-20T12:00:00Z', criada_por: 'Ana' }],
    max_regras: 30,
  }

  it('limites, delegação e regras da casa', async () => {
    entrar()
    const { chamadas } = apiFalsa({
      'GET /decisoes/configuracao': () => CONFIG,
      'PUT /decisoes/configuracao': (c) => ({ ...CONFIG, ...(c.corpo as object), tipos: CONFIG.tipos.map((t) => ({ ...t, delegar: true })), valor_caso_a_caso: 5000 }),
      'POST /decisoes/regras': () => ({ regras: [...CONFIG.regras, { ...CONFIG.regras[0], id: 2, texto: 'Sem emojis' }] }),
    })
    const w = await montar(defineComponent({ render: () => h('div') }), '/configuracoes/decisoes')
    expect(w.get('[data-sugerir-permanente]').text()).toContain('Você aceitou 20 decisões deste tipo sem mudar nada')
    expect(w.get('[data-regras]').text()).toContain('Tom formal com indústrias')
    expect(w.get('[data-regras]').text()).toContain('Escrita por quem aceita as decisões')
    await w.get('input[data-campo-valor]').setValue('5.000,00')
    await w.get('[data-delegar] button[role="switch"]').trigger('click')
    expect(w.get('[data-salvar]').attributes('disabled')).toBeUndefined()
    await w.get('form[data-config-decisoes]').trigger('submit')
    await flushPromises()
    const put = chamadas.find((c) => c.metodo === 'PUT')!
    expect(put.corpo).toEqual({ pausado: false, valor_caso_a_caso: 5000, max_por_dia: 20, tipos: { retorno_detrator: { nivel: 'caso_a_caso', delegar: true } } })
    await w.get('input[data-campo-nova-regra]').setValue('Sem emojis')
    await w.get('[data-adicionar-regra]').trigger('click')
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'POST')?.corpo).toEqual({ texto: 'Sem emojis', tipo: null })
    expect(w.get('[data-regras]').text()).toContain('Sem emojis')
  })

  it('máximo por dia fora da faixa não salva', async () => {
    entrar()
    const { chamadas } = apiFalsa({ 'GET /decisoes/configuracao': () => CONFIG })
    const w = await montar(defineComponent({ render: () => h('div') }), '/configuracoes/decisoes')
    await w.get('input[data-campo-maximo]').setValue('500')
    await w.get('form[data-config-decisoes]').trigger('submit')
    await flushPromises()
    expect(w.text()).toContain('Use um número de 1 a 200.')
    expect(chamadas.some((c) => c.metodo === 'PUT')).toBe(false)
  })
})

describe('0037: retorno do plano concluído e aceitar pelo e-mail', () => {
  it('ao aceitar o retorno: o plano fica com o cliente avisado', () => {
    expect(aoAceitar({ ...decisao({ tipo: 'retorno_concluido', canal: 'email' }) })).toBe(
      'O Toqqi manda o e-mail para Paula no horário de envios da conta, e o plano de ação fica com o cliente avisado.',
    )
  })

  it('o link mostra a decisão e só aceita no botão (sem login)', async () => {
    const { chamadas } = apiFalsa({
      'GET /publico/decisoes/:token': () => ({ conta: 'Alfa', usuario: 'Ana', decisao: decisao() }),
      'POST /publico/decisoes/:token/aceitar': () => ({ conta: 'Alfa', usuario: 'Ana', decisao: EXECUTADA() }),
    })
    const w = await montar(DecidirView, '/decidir/abc.def')
    expect(w.text()).toContain('Ana, o Toqqi decidiu na Alfa:')
    expect(w.get('[data-titulo]').text()).toBe('Rita manda hoje uma mensagem no WhatsApp para Paula Lima (Atacado Norte)')
    expect(w.get('[data-texto]').text()).toContain('Olá, Paula!')
    expect(chamadas.filter((c) => c.metodo === 'POST')).toHaveLength(0)
    expect(chamadas[0]?.caminho).toBe('/publico/decisoes/abc.def')
    await w.get('[data-aceitar]').trigger('click')
    await flushPromises()
    expect(chamadas.find((c) => c.metodo === 'POST')?.caminho).toBe('/publico/decisoes/abc.def/aceitar')
    expect(w.get('[data-situacao-texto]').text()).toBe('Pronto. Rita recebeu a mensagem pronta para mandar do WhatsApp.')
    expect(w.find('[data-abrir-whatsapp]').exists()).toBe(true)
    expect(w.find('[data-aceitar]').exists()).toBe(false)
  })

  it('link inválido: explica e leva a entrar', async () => {
    apiFalsa({})
    const w = await montar(DecidirView, '/decidir/xyz')
    expect(w.get('h1').text()).toBe('Link sem validade')
    expect(w.get('[data-erro-link]').text()).toBe('Não encontrado.')
  })
})
