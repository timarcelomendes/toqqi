// 19/12/2026: "Quando enviar a pesquisa" no Bling e no Omie (salva ao escolher; no e-commerce a nota sai antes de o
// cliente receber), as notas dos últimos 12 meses que entraram no valor mensal e o "pelas notas fiscais" da empresa.
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { avisos } from '@/composables/avisos'
import SecaoBling from '@/modulos/integracoes/SecaoBling.vue'
import SecaoOmie from '@/modulos/integracoes/SecaoOmie.vue'
import { OPCOES_DIAS_APOS_NOTA } from '@/modulos/integracoes/logicaCrm'
import { apiFalsa } from './apiFalsa'

const bling = {
  disponivel: true, conectado: true, pesquisar_ao_faturar: true, dias_apos_nota: 0, notas_importadas: 37,
  sincronizando: false, sincronizado_em: null, resumo: null, erro: null,
}
const omie = { conectado: true, pesquisar_ao_faturar: true, dias_apos_nota: 3, url_aviso: null, eventos: [], resumo: null, erro: null }

enableAutoUnmount(afterEach)
beforeEach(() => {
  setActivePinia(createPinia())
  avisos.splice(0)
})

function ver(b: object, o: object) {
  return () => ({ bling: b, omie: o, rdstation_crm: { conectado: false } })
}

describe('Quando enviar a pesquisa', () => {
  it('as opções são as mesmas da API', () => {
    expect(OPCOES_DIAS_APOS_NOTA.map((o) => o.valor)).toEqual([0, 1, 2, 3, 5, 7, 10, 15])
    expect(OPCOES_DIAS_APOS_NOTA.slice(0, 3).map((o) => o.rotulo)).toEqual(['Na hora', '1 dia depois', '2 dias depois'])
  })

  it('Bling: escolher salva só o atraso e mostra as notas que entraram no valor', async () => {
    const { chamadas } = apiFalsa({
      'GET /integracoes/conectores': ver(bling, { conectado: false }),
      'PATCH /integracoes/conectores/bling': (c) => ({ ...bling, ...(c.corpo as object) }),
    })
    const w = mount(SecaoBling, { attachTo: document.body })
    await flushPromises()
    expect(w.get('[data-notas-importadas]').text()).toBe('37 notas dos últimos 12 meses entraram no valor mensal das empresas.')
    await w.get('[data-dias-apos-nota] select').setValue('5')
    await flushPromises()
    expect(chamadas.filter((c) => c.metodo === 'PATCH').map((c) => c.corpo)).toEqual([{ dias_apos_nota: 5 }])
    expect(avisos.at(-1)?.mensagem).toBe('A pesquisa vai sair 5 dias depois da nota.')
  })

  it('Bling: com a pesquisa desligada, a escolha some', async () => {
    apiFalsa({ 'GET /integracoes/conectores': ver({ ...bling, pesquisar_ao_faturar: false }, { conectado: false }) })
    const w = mount(SecaoBling, { attachTo: document.body })
    await flushPromises()
    expect(w.find('[data-dias-apos-nota]').exists()).toBe(false)
  })

  it('Omie: mostra o atraso guardado e volta se a API recusar', async () => {
    apiFalsa({
      'GET /integracoes/conectores': ver({ conectado: false, disponivel: true }, omie),
      'PATCH /integracoes/conectores/omie': () =>
        new Response(JSON.stringify({ erro: { codigo: 'x', mensagem: 'Falhou.' } }), { status: 502 }),
    })
    const w = mount(SecaoOmie, { attachTo: document.body })
    await flushPromises()
    const select = w.get<HTMLSelectElement>('[data-dias-apos-nota] select')
    expect(select.element.value).toBe('3')
    await select.setValue('0')
    await flushPromises()
    expect(select.element.value).toBe('3')
    expect(avisos.at(-1)?.tipo).toBe('erro')
  })
})
