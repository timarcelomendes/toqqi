import { describe, expect, it } from 'vitest'
import { itemAtivo, navegacaoPesquisas, navegacaoPrincipal, configuracaoAtiva, filtrarConfiguracoes } from '@/layouts/navegacao'
import { router } from '@/router'

const item = (rotulo: string) => [...navegacaoPrincipal, ...navegacaoPesquisas].find((i) => i.rotulo === rotulo)!

describe('menu e rotas da etapa 4a', () => {
  it('Respostas e Planos de ação saíram do "em breve" (Relatórios saiu na 4b)', () => {
    expect(item('Respostas').emBreve).toBeFalsy()
    expect(item('Planos de ação').emBreve).toBeFalsy()
    expect(item('Relatórios').emBreve).toBeFalsy()
  })

  it('cada rota nova pede a permissão certa', () => {
    expect(router.resolve('/respostas').meta.permissao).toBe('respostas.ver')
    const acao = router.resolve('/planos-de-acao/12')
    expect(acao.name).toBe('planos-de-acao')
    expect(acao.params.id).toBe('12')
    expect(acao.meta.permissao).toBe('acoes.ver')
    expect(router.resolve('/planos-de-acao').name).toBe('planos-de-acao')
    expect(router.resolve('/configuracoes/acoes').meta.permissao).toBe('acoes.ver')
    expect(router.resolve('/contatos/importar').meta.permissao).toBe('importacao.usar')
  })

  it('item marcado no menu: páginas de dentro e "importar respostas antigas" em Respostas', () => {
    expect(itemAtivo(item('Planos de ação'), '/planos-de-acao/12', {}, false)).toBe(true)
    expect(itemAtivo(item('Contatos'), '/contatos/importar', {}, false)).toBe(true)
    expect(itemAtivo(item('Contatos'), '/contatos/importar', { tipo: 'respostas' }, false)).toBe(false)
    expect(itemAtivo(item('Respostas'), '/contatos/importar', { tipo: 'respostas' }, false)).toBe(true)
    expect(itemAtivo(item('Respostas'), '/respostas', { analisar: '5' }, true)).toBe(true)
    expect(itemAtivo(item('Início'), '/respostas', {}, false)).toBe(false)
  })
})

describe('menu de 20/12/2026', () => {
  it('o dia a dia primeiro; Contatos, Envios e Formulários em "Clientes e pesquisas"', () => {
    expect(navegacaoPrincipal.map((i) => i.rotulo)).toEqual(['Início', 'Decisões', 'Resultado', 'Painel', 'Respostas', 'Planos de ação', 'Crescimento', 'Relatórios'])
    expect(navegacaoPesquisas.map((i) => i.rotulo)).toEqual(['Contatos', 'Envios', 'Formulários'])
  })
})

describe('22/12/2026: o ciclo no menu, as páginas em abas', () => {
  it('cada seção mostra só as páginas que a pessoa pode ver, e some sem nenhuma', async () => {
    const { filtrarSecoes } = await import('@/layouts/navegacao')
    const todas = (p: string) => p !== 'nada'
    expect(filtrarSecoes(todas, false, true).map((s) => [s.rotulo, s.visiveis.length])).toEqual([
      ['Ouvir', 3], ['Entender', 2], ['Agir', 3], ['Resultado', 1], ['Clientes', 2], ['Configurações', 5],
    ])
    const vendedor = (p: string) => ['respostas.ver', 'acoes.ver'].includes(p)
    expect(filtrarSecoes(vendedor, false).map((s) => [s.rotulo, s.visiveis.map((i) => i.rotulo)])).toEqual([
      ['Ouvir', ['Respostas']], ['Agir', ['Início', 'Planos de ação']],
    ])
  })

  it('a página ativa marca a seção (também nas páginas de dentro)', async () => {
    const { paginaAtiva, rotuloAba, secoes } = await import('@/layouts/navegacao')
    const sec = (r: string) => secoes.find((s) => s.rotulo === r)!
    expect(paginaAtiva(sec('Clientes'), '/contatos/12', {})?.rotulo).toBe('Contatos')
    expect(paginaAtiva(sec('Ouvir'), '/contatos/importar', { tipo: 'respostas' })?.rotulo).toBe('Respostas')
    expect(paginaAtiva(sec('Entender'), '/relatorios/temas', {})?.rotulo).toBe('Relatórios')
    expect(paginaAtiva(sec('Clientes'), '/crescimento/oportunidades', {})?.rotulo).toBe('Crescimento')
    expect(paginaAtiva(sec('Configurações'), '/configuracoes/decisoes', {})?.rotulo).toBe('Configurações')
    expect(paginaAtiva(sec('Agir'), '/contatos', {})).toBeNull()
    expect(paginaAtiva(sec('Resultado'), '/resultado', {})?.rotulo).toBe('Resultado')
    expect(rotuloAba(sec('Agir'), sec('Agir').paginas[0]!)).toBe('Hoje')
  })
})

// 22/12/2026: um menu só nas Configurações
describe('Configurações: um menu só', () => {
  const nomes = (pode: string[], admin = false) => filtrarConfiguracoes((p) => pode.includes(p), admin).map((g) => [g.rotulo, g.paginas.map((p) => p.rotulo)])

  it('três grupos, cada página conforme a permissão da rota', () => {
    expect(filtrarConfiguracoes(() => true, true).map((g) => g.paginas.length)).toEqual([3, 5, 4])
    expect(nomes(['configuracoes.gerenciar'])[0]).toEqual(['Sua empresa', ['Empresa']])
    expect(nomes(['envios.ver', 'crescimento.ver'])).toEqual([['Como o Toqqi trabalha', ['Envios', 'Crescimento']]])
    expect(nomes([])).toEqual([])
  })

  it('sabe em qual página a pessoa está', () => {
    expect(configuracaoAtiva('/configuracoes/ia')?.rotulo).toBe('IA')
    expect(configuracaoAtiva('/integracoes')?.rotulo).toBe('Integrações')
    expect(configuracaoAtiva('/inicio')).toBeNull()
  })
})
