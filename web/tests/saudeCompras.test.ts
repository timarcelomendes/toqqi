// 19/12/2026: cliente sumindo. O Início lista quem compra menos que o normal (com a nota baixa e o plano de ação) e a
// tela da empresa mostra o ritmo de compra, sugerindo "Marcar como perdida" quando o cliente parou.
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { defineComponent, h } from 'vue'
import { useSessaoStore } from '@/stores/sessao'
import CartaoCarteiraSaude from '@/modulos/saude/CartaoCarteiraSaude.vue'
import { textoRitmo } from '@/modulos/saude/logica'
import { apiFalsa } from './apiFalsa'

const Vazio = defineComponent({ render: () => h('div') })
const faixa = { empresas: 0, receita: '0.00' }
const carteira = (sumindo: object | undefined) => ({
  faixas: { risco: faixa, atencao: faixa, saudavel: { empresas: 3, receita: '11600.00' }, sem_dados: faixa },
  empresas: 3, receita: '11600.00', sem_valor: 0,
  renovacoes_em_risco: { empresas: 0, receita: '0.00', primeira: null },
  sumindo,
})
const sumindo = {
  empresas: 6, receita: '11100.00', parou: 1,
  itens: [
    { empresa: { id: 2, nome: 'Insatisfeita' }, valor_mensal: '2100.00', situacao: 'sumindo', dias_sem_compra: 50, intervalo: 20,
      ultima_compra: '2026-10-30', responsavel: null, detrator: { nota: 4, comentario: 'A entrega atrasou de novo', data: '2026-11-19', resposta_id: 9 }, acao_id: 31 },
    { empresa: { id: 1, nome: 'Grande Sumida' }, valor_mensal: '9000.00', situacao: 'parou', dias_sem_compra: 90, intervalo: 20,
      ultima_compra: '2026-09-20', responsavel: null, detrator: null, acao_id: null },
  ],
}

enableAutoUnmount(afterEach)
beforeEach(() => setActivePinia(createPinia()))

async function abrir(dados: object, permissoes = ['contatos.ver', 'acoes.ver']) {
  useSessaoStore().definirSessao({ token: 't', usuario: { id: 1, nome: 'Ana', email: 'a@x.com', perfil: 'gestor' }, conta: { id: 1, nome: 'Alfa' }, permissoes } as never, false)
  apiFalsa({ 'GET /painel/saude': () => dados })
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: Vazio }] })
  const w = mount(CartaoCarteiraSaude, { props: { grupoId: '' }, global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return w
}

describe('Comprando menos que o normal', () => {
  it('o texto do ritmo é o mesmo da API', () => {
    expect(textoRitmo({ situacao: 'parou', dias_sem_compra: 120, intervalo: 20 })).toBe('Parou de comprar: 120 dias sem comprar (costuma comprar a cada 20 dias)')
    expect(textoRitmo({ situacao: 'sumindo', dias_sem_compra: 1, intervalo: 7 })).toBe('Comprando menos: 1 dia sem comprar (costuma comprar a cada 7 dias)')
    expect(textoRitmo({ situacao: 'em_dia', dias_sem_compra: 0, intervalo: 7 })).toBe('Compra em dia: a cada 7 dias, a última hoje')
  })

  it('o Início mostra o resumo, a nota baixa e o plano de ação', async () => {
    const w = await abrir(carteira(sumindo))
    const texto = (s: string) => w.get(s).text().replace(/\s+/g, ' ').trim()
    expect(texto('[data-sumindo-resumo]')).toMatch(/^6 clientes não compram no ritmo de sempre, somando R\$\s11\.100,00 por mês; 1 parou de vez\.$/)
    const itens = w.findAll('[data-sumindo-item]')
    expect(itens).toHaveLength(2)
    expect(itens[0]!.text()).toContain('Comprando menos: 50 dias sem comprar (costuma a cada 20 dias)')
    expect(itens[0]!.get('[data-sumindo-detrator]').text()).toBe('Deu nota 4: “A entrega atrasou de novo”')
    expect(itens[0]!.get('a[href="/planos-de-acao/31"]').text()).toBe('Ver o plano de ação')
    expect(itens[1]!.text()).toContain('Parou de comprar: 90 dias sem comprar')
    expect(w.text()).toContain('Mais 4 na lista de empresas')
  })

  it('sem ninguém sumindo (ou sem o Bling), o bloco não aparece', async () => {
    expect((await abrir(carteira(undefined))).find('[data-sumindo]').exists()).toBe(false)
    expect((await abrir(carteira({ empresas: 0, receita: '0.00', parou: 0, itens: [] }))).find('[data-sumindo]').exists()).toBe(false)
  })

  it('sem permissão de ver planos, o link do plano não aparece', async () => {
    const w = await abrir(carteira(sumindo), ['contatos.ver'])
    expect(w.find('a[href="/planos-de-acao/31"]').exists()).toBe(false)
  })
})
