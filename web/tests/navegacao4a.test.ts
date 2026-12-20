import { describe, expect, it } from 'vitest'
import { itemAtivo, navegacaoPesquisas, navegacaoPrincipal } from '@/layouts/navegacao'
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
    expect(navegacaoPrincipal.map((i) => i.rotulo)).toEqual(['Início', 'Decisões', 'Respostas', 'Planos de ação', 'Crescimento', 'Relatórios'])
    expect(navegacaoPesquisas.map((i) => i.rotulo)).toEqual(['Contatos', 'Envios', 'Formulários'])
  })
})

describe('20/12/2026: 5 seções no menu, as páginas em abas', () => {
  it('cada seção mostra só as páginas que a pessoa pode ver, e some sem nenhuma', async () => {
    const { filtrarSecoes } = await import('@/layouts/navegacao')
    const todas = (p: string) => p !== 'nada'
    expect(filtrarSecoes(todas, false, true).map((s) => [s.rotulo, s.visiveis.length])).toEqual([
      ['Início', 3], ['Clientes', 3], ['Pesquisas', 2], ['Resultados', 1], ['Ajustes', 5],
    ])
    const vendedor = (p: string) => ['respostas.ver', 'acoes.ver'].includes(p)
    expect(filtrarSecoes(vendedor, false).map((s) => [s.rotulo, s.visiveis.map((i) => i.rotulo)])).toEqual([
      ['Início', ['Início', 'Planos de ação']], ['Clientes', ['Respostas']],
    ])
  })

  it('a página ativa marca a seção (também nas páginas de dentro)', async () => {
    const { paginaAtiva, rotuloAba, secoes } = await import('@/layouts/navegacao')
    const sec = (r: string) => secoes.find((s) => s.rotulo === r)!
    expect(paginaAtiva(sec('Clientes'), '/contatos/12', {})?.rotulo).toBe('Contatos')
    expect(paginaAtiva(sec('Clientes'), '/contatos/importar', { tipo: 'respostas' })?.rotulo).toBe('Respostas')
    expect(paginaAtiva(sec('Resultados'), '/relatorios/temas', {})?.rotulo).toBe('Relatórios')
    expect(paginaAtiva(sec('Clientes'), '/crescimento/oportunidades', {})?.rotulo).toBe('Crescimento')
    expect(paginaAtiva(sec('Ajustes'), '/configuracoes/decisoes', {})?.rotulo).toBe('Configurações')
    expect(paginaAtiva(sec('Início'), '/contatos', {})).toBeNull()
    expect(rotuloAba(sec('Início'), sec('Início').paginas[0]!)).toBe('Visão geral')
  })
})
