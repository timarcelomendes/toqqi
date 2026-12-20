// WhatsApp, a chave secreta do app da Meta de cada conta (0034, docs/api-whatsapp-chave-app.md): a linha "Avisos da
// Meta", o cartão para salvar ou trocar a chave no painel e o campo novo no guia de conexão.
import { afterEach, describe, expect, it } from 'vitest'
import { enableAutoUnmount, flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { h, type Component } from 'vue'
import PainelWhatsapp from '@/modulos/integracoes/PainelWhatsapp.vue'
import GuiaWhatsapp from '@/modulos/integracoes/GuiaWhatsapp.vue'
import { avisosMeta, chaveAppValida } from '@/modulos/integracoes/logica'
import type { WhatsappIntegracao } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import { apiFalsa, type Chamada } from './apiFalsa'

enableAutoUnmount(afterEach)
afterEach(() => {
  document.body.innerHTML = ''
})

const t = (s: string) => s.replace(/\s+/g, ' ').trim()
const CHAVE = '0123456789abcdef0123456789abcdef'
const ERRADA = 'A Meta diz que esta chave secreta não é do app que gerou o token. Copie a chave do mesmo app (Configurações do app › Básico › Chave secreta do app).'

function dados(extra: Partial<WhatsappIntegracao> = {}): WhatsappIntegracao {
  return {
    conectado: true,
    numero_exibicao: '+55 11 93220-0234',
    nome_verificado: 'Alfa Distribuidora',
    phone_number_id: '1234567890',
    waba_id: '9876543210',
    modelo: { nome: 'pesquisa_toqqi', idioma: 'pt_BR' },
    ativo: true,
    franquia: { plano: 'profissional', limite: null, usadas_mes: 0, excedente_ativo: false, excedentes_mes: 0, valor_excedente: null },
    ultimo_erro: null,
    chave_do_app: false,
    ultimo_aviso_em: null,
    webhook_url: 'https://api.toqqi.com/api/v1/publico/whatsapp/webhook',
    webhook_verificacao: 'abc',
    ...extra,
  } as WhatsappIntegracao
}

async function montar(componente: Component, props: Record<string, unknown>): Promise<VueWrapper> {
  setActivePinia(createPinia())
  useSessaoStore().definirSessao(
    {
      token: 't',
      expira_em: '2099-01-01T00:00:00Z',
      usuario: { id: 1, nome: 'Ana', email: 'ana@alfa.com.br', cargo: null, perfil: 'admin', situacao: 'ativo', email_confirmado: true, ultimo_acesso: null, superadmin: false },
      conta: { id: 1, nome: 'Alfa', plano: null, situacao: 'ativa', teste_ate: null },
      permissoes: ['envios.ver', 'configuracoes.gerenciar'],
    } as never,
    false,
  )
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:qualquer(.*)*', component: { render: () => h('div') } }] })
  await router.push('/integracoes')
  await router.isReady()
  const w = mount(componente, { props, global: { plugins: [router] }, attachTo: document.body })
  await flushPromises()
  return w
}

const registrado = () => ({ situacao: 'registrado', status: 'CONNECTED', codigo_confirmado: true })

describe('regras', () => {
  it('a chave tem 32 letras e números (0 a 9, a a f)', () => {
    expect(chaveAppValida(CHAVE)).toBe(true)
    expect(chaveAppValida(` ${CHAVE.toUpperCase()} `)).toBe(true)
    for (const v of ['', 'curta', 'g'.repeat(32), CHAVE + '0', CHAVE.slice(1)]) expect(chaveAppValida(v), v).toBe(false)
  })

  it('"Avisos da Meta": recebendo, falta a chave ou nenhum aviso ainda', () => {
    const recebendo = avisosMeta({ chave_do_app: false, ultimo_aviso_em: '2026-12-20T13:05:00Z' })
    expect([t(recebendo.rotulo), recebendo.tom, recebendo.explicacao]).toEqual(['Recebendo (o último em 20/12/2026 às 10:05)', 'sucesso', null])
    const semChave = avisosMeta({ chave_do_app: false, ultimo_aviso_em: null })
    expect([semChave.rotulo, semChave.tom]).toEqual(['Falta a chave secreta do app', 'atencao'])
    expect(semChave.explicacao).toContain('não recebe da Meta as confirmações de entrega e leitura nem o SAIR')
    const nenhum = avisosMeta({ chave_do_app: true, ultimo_aviso_em: null })
    expect([nenhum.rotulo, nenhum.tom]).toEqual(['Nenhum aviso recebido ainda', 'neutro'])
  })
})

describe('Integrações › WhatsApp: a chave secreta do app no painel', () => {
  it('sem a chave: o aviso e o cartão; salva com a conferência da Meta e some', async () => {
    const corpos: unknown[] = []
    let tentativa = 0
    apiFalsa({
      'GET /integracoes/whatsapp/numero': registrado,
      'PATCH /integracoes/whatsapp': (c: Chamada) => {
        corpos.push(c.corpo)
        tentativa += 1
        return tentativa === 1
          ? new Response(JSON.stringify({ erro: { codigo: 'dados_invalidos', mensagem: ERRADA, campos: { app_secret: ERRADA } } }), { status: 422 })
          : dados({ chave_do_app: true })
      },
    })
    const w = await montar(PainelWhatsapp, { dados: dados() })
    expect(t(w.get('[data-avisos-meta]').text())).toContain('Falta a chave secreta do app')
    const cartao = w.get('[data-chave-app]')
    expect(t(cartao.text())).toContain('Configurações do app → Básico')
    // vazio e formato errado: nem chega à API
    await cartao.get('form').trigger('submit')
    expect(t(cartao.text())).toContain('Cole a chave secreta do app.')
    await cartao.get('input[data-campo-chave-app]').setValue('curta')
    await cartao.get('form').trigger('submit')
    expect(t(cartao.text())).toContain('A chave secreta do app tem 32 letras e números.')
    expect(corpos).toHaveLength(0)
    // a Meta diz que é de outro app: o erro no campo
    await cartao.get('input[data-campo-chave-app]').setValue(` ${CHAVE} `)
    await cartao.get('form').trigger('submit')
    await flushPromises()
    expect(corpos).toEqual([{ app_secret: CHAVE }])
    expect(t(w.get('[data-chave-app]').text())).toContain(ERRADA)
    // certa: salva, avisa e o painel recebe a conexão nova
    await w.get('[data-chave-app] form').trigger('submit')
    await flushPromises()
    expect(corpos).toHaveLength(2)
    expect(w.emitted('atualizado')![0]![0]).toMatchObject({ chave_do_app: true })
    expect((w.get('input[data-campo-chave-app]').element as HTMLInputElement).value).toBe('')
  })

  it('com a chave salva: sem o cartão, com "Trocar a chave secreta" nos dados do webhook', async () => {
    apiFalsa({ 'GET /integracoes/whatsapp/numero': registrado })
    const w = await montar(PainelWhatsapp, { dados: dados({ chave_do_app: true, ultimo_aviso_em: '2026-12-20T13:05:00Z' }) })
    expect(t(w.get('[data-avisos-meta]').text())).toBe('Recebendo (o último em 20/12/2026 às 10:05)')
    expect(w.find('[data-chave-app]').exists()).toBe(false)
    await w.get('[data-trocar-chave]').trigger('click')
    expect(t(w.get('[data-chave-app] h2').text())).toBe('Trocar a chave secreta do app')
    expect(w.find('[data-trocar-chave]').exists()).toBe(false)
  })
})

describe('Integrações › WhatsApp: a chave no guia de conexão', () => {
  it('o passo 5 explica onde está; o formulário pede a chave e manda junto', async () => {
    const corpos: unknown[] = []
    apiFalsa({
      'PUT /integracoes/whatsapp': (c: Chamada) => {
        corpos.push(c.corpo)
        return dados({ chave_do_app: true })
      },
    })
    const w = await montar(GuiaWhatsapp, { dados: dados({ conectado: false }) })
    expect(t(w.get('[data-nota-chave-app]').text())).toContain('Configurações do app → Básico')
    const f = w.get('#form-whatsapp')
    await f.get('input[inputmode="numeric"]').setValue('1234567890')
    const ids = f.findAll('input[inputmode="numeric"]')
    await ids[1]!.setValue('9876543210')
    await f.get('input[type="password"]:not([data-campo-chave-app])').setValue('EAAGtokenpermanente' + 'x'.repeat(40))
    await f.trigger('submit')
    expect(t(f.text())).toContain('Informe a chave secreta do app.')
    await f.get('input[data-campo-chave-app]').setValue('não é uma chave')
    await f.trigger('submit')
    expect(t(f.text())).toContain('A chave secreta do app tem 32 letras e números.')
    expect(corpos).toHaveLength(0)
    await f.get('input[data-campo-chave-app]').setValue(CHAVE)
    await f.trigger('submit')
    await flushPromises()
    expect(corpos).toHaveLength(1)
    expect(corpos[0]).toMatchObject({ phone_number_id: '1234567890', waba_id: '9876543210', app_secret: CHAVE })
    expect(w.emitted('conectado')).toHaveLength(1)
  })
})
