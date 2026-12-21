// 21/12/2026: o Bling recusou a autorização (o app privado trocado pelo público). A tela dizia "Conectado" com um aviso
// "Conecte de novo" e só oferecia "Sincronizar agora" e "Desconectar". Agora mostra que a conexão caiu e o botão certo.
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import SecaoBling from '@/modulos/integracoes/SecaoBling.vue'
import { apiFalsa } from './apiFalsa'

const base = {
  disponivel: true,
  conectado: true,
  pesquisar_ao_faturar: true,
  dias_apos_nota: 0,
  sincronizado_em: '2026-11-11T17:41:00Z',
  resumo: { empresas_novas: 1, empresas_existentes: 0, contatos_novos: 1, contatos_existentes: 0, sem_email_ou_telefone: 0, limite_do_plano: false, cortado: false },
}
const texto = (el: Element | null | undefined) => (el?.textContent ?? '').replace(/\s+/g, ' ').trim()

enableAutoUnmount(afterEach)
beforeEach(() => setActivePinia(createPinia()))

async function abrir(bling: object) {
  apiFalsa({ 'GET /integracoes/conectores': () => ({ bling, omie: { conectado: false }, rdstation_crm: { conectado: false } }) })
  const w = mount(SecaoBling, { attachTo: document.body })
  await flushPromises()
  return w
}

describe('Integrações › Bling, conexão recusada', () => {
  it('mostra que a conexão caiu e “Conectar de novo”, sem “Sincronizar agora”', async () => {
    const w = await abrir({ ...base, erro: 'O Bling recusou a autorização. Conecte de novo.', reconectar: true })
    expect(w.text()).toContain('A conexão caiu')
    expect(w.text()).not.toContain('Conectado')
    const botoes = w.findAll('button').map((b) => texto(b.element))
    expect(botoes).toContain('Conectar de novo')
    expect(botoes).not.toContain('Sincronizar agora')
    expect(texto(w.get('[data-reconectar-bling]').element)).toContain('suas escolhas abaixo continuam valendo')
  })

  it('conectado normal: “Sincronizar agora” e o resumo no singular quando é 1', async () => {
    const w = await abrir({ ...base, erro: null, reconectar: false })
    expect(w.text()).toContain('Conectado')
    expect(w.findAll('button').map((b) => texto(b.element))).toContain('Sincronizar agora')
    expect(w.text()).toContain('Na última vez: 1 empresa e 1 contato novo;')
  })
})
