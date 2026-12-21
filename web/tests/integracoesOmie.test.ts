// Integrações › Omie: o passo a passo das chaves e do webhook segue o caminho de hoje no Omie (conferido na Central de
// Ajuda do Omie em 13/10/2026). Pedido do Marcelo: "não encontrei essa opção" (o texto antigo mandava a
// Configurações › Integrações, que o Omie não tem).
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import SecaoOmie from '@/modulos/integracoes/SecaoOmie.vue'
import { apiFalsa } from './apiFalsa'

const desconectado = { conectado: false }
const conectado = {
  conectado: true,
  pesquisar_ao_faturar: true,
  url_aviso: 'https://api.toqqi.com/api/v1/publico/omie/segredo',
  eventos: ['VendaProduto.Faturada', 'NFe.NotaAutorizada'],
  sincronizado_em: null,
  resumo: null,
  erro: null,
}
const texto = (el: Element | null | undefined) => (el?.textContent ?? '').replace(/\s+/g, ' ').trim()

enableAutoUnmount(afterEach)
beforeEach(() => setActivePinia(createPinia()))

async function abrir(omie: object) {
  apiFalsa({ 'GET /integracoes/conectores': () => ({ omie, rdstation_crm: { conectado: false }, bling: { conectado: false } }) })
  const w = mount(SecaoOmie, { attachTo: document.body })
  await flushPromises()
  return w
}

describe('Integrações › Omie', () => {
  it('as chaves: Área do Desenvolvedor › Aplicativos, com usuário administrador, sem criar aplicativo', async () => {
    const w = await abrir(desconectado)
    const passos = w.findAll('[data-passos-omie] > li').map((li) => texto(li.element))
    expect(passos).toEqual([
      'No Omie, entre com um usuário administrador e abra a Área do Desenvolvedor: o botão “Developer”, ou developer.omie.com.br com o mesmo e-mail e senha.',
      'Clique em Aplicativos e no aplicativo da sua empresa (no Omie, cada empresa já é um aplicativo: não precisa criar outro). Copie o App Key e o App Secret. Não use “Gerar nova chave de acesso”: as integrações que já usam a chave de agora param.',
      'Cole aqui e conecte. As chaves ficam guardadas cifradas.',
    ])
    const link = w.get<HTMLAnchorElement>('[data-passos-omie] a')
    expect([link.attributes('href'), link.attributes('target'), link.attributes('rel')]).toEqual([
      'https://developer.omie.com.br',
      '_blank',
      'noopener noreferrer',
    ])
    expect(w.text()).not.toContain('Configurações › Integrações')
  })

  it('o webhook, passo a passo (Central de Ajuda do Omie, 21/12/2026): Aplicativos › o aplicativo › “Adicionar novo webhook”, os eventos, “Salvar” e recarregar', async () => {
    const w = await abrir(conectado)
    const passos = w.findAll('[data-passos-webhook-omie] > li').map((li) => texto(li.element))
    expect(passos).toEqual([
      'Copie o endereço acima.',
      'Entre no Omie com um usuário administrador e, em outra aba, abra a Área do Desenvolvedor: developer.omie.com.br.',
      'Clique em Aplicativos e no nome do aplicativo da sua empresa: abrem as credenciais e os webhooks dele.',
      'Clique em Adicionar novo webhook e cole o endereço.',
      'Ligue os eventos VendaProduto.Faturada, NFe.NotaAutorizada.',
      'Desça até o fim da página e clique em Salvar. O Omie manda um aviso de teste, e o Toqqi responde que recebeu.',
      'Recarregue a página do Omie: o webhook só vale para as sessões abertas depois de salvar.',
    ])
    expect(w.get('[data-passos-webhook-omie] a').attributes('target')).toBe('_blank')
  })

  it('as notas: o histórico no meio, lidas até um dia, ou ainda não', async () => {
    let w = await abrir({ ...conectado, notas_lendo: true })
    expect(texto(w.get('[data-notas-omie]').element)).toContain('Trazendo as notas dos últimos 12 meses')
    w.unmount()
    w = await abrir({ ...conectado, notas_ate: '2026-12-20', resumo: { empresas_novas: 0, contatos_novos: 0, contatos_existentes: 3, inativos: 0, sem_email_ou_telefone: 0, limite_do_plano: false, notas_novas: 12 } })
    expect(texto(w.get('[data-notas-omie]').element)).toBe('Notas fiscais lidas até 20/12/2026. Na última vez, 12 notas novas.')
    w.unmount()
    w = await abrir(conectado)
    expect(texto(w.get('[data-notas-omie]').element)).toBe('As notas fiscais entram na primeira sincronização.')
  })
})
