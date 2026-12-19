// O placar completo (19/12/2026): os clientes recuperados no panorama de Crescimento (regras e componente) e o custo
// por tema em Relatórios › Temas.
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import type { PanoramaCrescimento, RecuperacaoCrescimento, TemaRelatorio } from '@/api/tipos'
import { useSessaoStore } from '@/stores/sessao'
import PanoramaView from '@/modulos/crescimento/PanoramaCrescimento.vue'
import { barrasMeses, comparacaoRecuperacao, detalheMes, origemReceita, temMovimento, temRecuperacao, trilhaRecuperacao } from '@/modulos/crescimento/panorama'
import { riscoDoTema } from '@/modulos/relatorios/logica'
import { apiFalsa } from './apiFalsa'

const t = (s: string) => s.replace(/ /g, ' ').replace(/\s+/g, ' ').trim()

const RECUPERACAO: RecuperacaoCrescimento = {
  em_risco: 8,
  tratados: 5,
  voltaram: 3,
  recuperados: 3,
  tratados_fechados: 4,
  nao_tratados: 3,
  nao_tratados_voltaram: 1,
  nao_tratados_fechados: 3,
  itens: [
    { empresa: { id: 7, nome: 'Mercado Central' }, valor_mensal: '2100.00', nota: 4, tipo_nota: 'nps', data_resposta: '2026-11-02T12:00:00-03:00', voltou_em: '2026-11-20T10:00:00-03:00', acao_id: 3 },
    { empresa: { id: 8, nome: 'Padaria Sol' }, valor_mensal: null, nota: 2, tipo_nota: 'nps', data_resposta: '2026-11-03T12:00:00-03:00', voltou_em: '2026-11-21T10:00:00-03:00', acao_id: 4 },
  ],
}

function panorama(extra: Partial<PanoramaCrescimento> = {}): PanoramaCrescimento {
  return {
    periodo: { de: '2026-09-21', ate: '2026-12-19' },
    anterior: { de: '2026-06-23', ate: '2026-09-20' },
    receita: { total: '3100.00', indicacoes: '1000.00', ofertas: '0', recuperada: '2100.00', anterior: '0' },
    recuperacao: RECUPERACAO,
    indicacoes: { promotores: 0, recebidas: 1, novas: 0, em_contato: 0, clientes: 1, nao_avancou: 0, abordadas: 1, esperando_contato: 0 },
    ofertas: { feitas: 0, aceitas: 0, recusadas: 0, sem_resposta: 0, aguardando: 0, prontas: 0, sem_oferta: 0 },
    fas: [],
    depoimentos: { aprovados: 0, pendentes: 0, destaque: null },
    meses: Array.from({ length: 12 }, (_, i) => ({ mes: `2026-${String(i + 1).padStart(2, '0')}`, indicacoes: 0, ofertas: 0, recuperada: i === 10 ? '2100.00' : 0, total: i === 10 ? '2100.00' : 0 })),
    tem_historico: true,
    ...extra,
  }
}

describe('Placar: regras', () => {
  it('a trilha dos recuperados, com a taxa só dos casos fechados, e a comparação com quem não foi tratado', () => {
    const p = panorama()
    expect(temRecuperacao(p)).toBe(true)
    expect(trilhaRecuperacao(p).map((e) => [e.chave, e.valor, e.rotulo, e.detalhe, e.largura, e.resultado])).toEqual([
      ['em_risco', 8, 'Em risco', 'nota baixa de quem já comprava', 100, false],
      ['tratados', 5, 'Tratados', 'plano de ação concluído', 63, false],
      ['voltaram', 3, 'Voltaram a comprar', '75% dos tratados', 38, true],
    ])
    expect(comparacaoRecuperacao(p)).toBe('Sem plano de ação, 1 de 3 voltou a comprar (33%).')
    expect(comparacaoRecuperacao(panorama({ recuperacao: { ...RECUPERACAO, nao_tratados_fechados: 0 } }))).toBeNull()
    expect(temRecuperacao(panorama({ recuperacao: null }))).toBe(false)
    expect(trilhaRecuperacao(panorama({ recuperacao: null }))).toEqual([])
  })

  it('a receita conta os recuperados: a origem, o mês a mês e o movimento', () => {
    const p = panorama()
    expect(origemReceita(p)).toBe('1 indicação virou cliente e 3 clientes em risco foram recuperados.')
    expect(origemReceita(panorama({ ofertas: { ...p.ofertas, aceitas: 2 } }))).toBe(
      '1 indicação virou cliente, 2 ofertas foram aceitas e 3 clientes em risco foram recuperados.',
    )
    const b = barrasMeses(p, '90', '2026-12-19')[10]!
    expect([b.recuperada, t(detalheMes(b))]).toEqual([2100, 'R$ 2.100,00 de clientes recuperados'])
    expect(t(detalheMes({ ...b, indicacoes: 1000 }))).toBe('R$ 1.000,00 de indicações e R$ 2.100,00 de clientes recuperados')
    const parado = panorama({ indicacoes: { ...p.indicacoes, recebidas: 0 } })
    expect(temMovimento(parado)).toBe(true)
    expect(temMovimento({ ...parado, recuperacao: null })).toBe(false)
  })

  it('custo por tema: o valor curto, as empresas e as sem valor', () => {
    const base: TemaRelatorio = { tema: 'prazo_entrega', rotulo: 'Prazo e entrega', mencoes: 4, reclamacoes: 3, elogios: 0, nota_media: 4, variacao: null, sentimento: { positivo: 0, neutro: 0, negativo: 0, sem_analise: 4 } }
    expect(riscoDoTema(base)).toBeNull()
    expect(riscoDoTema({ ...base, em_risco: { valor: 0, empresas: 0, sem_valor: 0 } })).toBeNull()
    const r = riscoDoTema({ ...base, em_risco: { valor: '9200.00', empresas: 3, sem_valor: 1 } })!
    expect({ ...r, descricao: t(r.descricao) }).toEqual({
      valor: 'R$ 9,2 mil',
      detalhe: '3 empresas com nota baixa, 1 sem valor mensal',
      descricao: 'R$ 9.200,00 por mês em risco, de 3 empresas com nota baixa, 1 sem valor mensal',
      linha: 'R$ 9,2 mil/mês em risco (3 empresas com nota baixa, 1 sem valor mensal)',
    })
    expect(riscoDoTema({ ...base, em_risco: { valor: 0, empresas: 1, sem_valor: 1 } })).toMatchObject({
      valor: '—',
      linha: '1 empresa com nota baixa, sem valor mensal',
    })
  })
})

enableAutoUnmount(afterEach)
beforeEach(() => setActivePinia(createPinia()))
afterEach(() => {
  document.body.innerHTML = ''
})

describe('Placar: componente do panorama', () => {
  it('a terceira trilha, a comparação e os recuperados com link para a empresa', async () => {
    useSessaoStore().definirSessao(
      {
        token: 't',
        expira_em: '2099-01-01T00:00:00Z',
        usuario: { id: 1, nome: 'Marina', email: 'm@a.com.br', cargo: null, perfil: 'admin', situacao: 'ativo', email_confirmado: true, ultimo_acesso: null, superadmin: false },
        conta: { id: 1, nome: 'Aurora', plano: null, situacao: 'ativa', teste_ate: null },
        permissoes: ['crescimento.ver', 'contatos.ver'],
      },
      false,
    )
    apiFalsa({ 'GET /crescimento/panorama': () => panorama() })
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:x(.*)*', name: 'crescimento', component: { render: () => null } }] })
    await router.push('/crescimento/indicacoes')
    const w = mount(PanoramaView, { props: { config: null }, global: { plugins: [router] }, attachTo: document.body })
    await flushPromises()
    const trilha = w.get('[data-trilha="recuperacao"]')
    expect(t(trilha.get('h3').text())).toBe('Clientes em risco recuperados')
    expect(t(trilha.get('[data-receita-trilha]').text())).toContain('R$ 2,1 mil')
    expect(t(trilha.get('[data-comparacao]').text())).toBe('Sem plano de ação, 1 de 3 voltou a comprar (33%).')
    expect(t(trilha.get('[data-recuperados]').text())).toBe('Recuperados: Mercado Central (R$ 2,1 mil/mês), Padaria Sol.')
    expect(trilha.get('[data-recuperados] a').attributes('href')).toBe('/contatos/empresas/7')
    expect(t(w.get('[data-origem]').text())).toBe('1 indicação virou cliente e 3 clientes em risco foram recuperados.')
  })
})
