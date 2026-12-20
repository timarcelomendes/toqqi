// Revisão de usabilidade de 20/12/2026: senha sem regra de composição (só tamanho e não ser comum) e o passo 1 do
// "Comece por aqui" com "Conectar seu sistema" para o administrador.
import { describe, expect, it } from 'vitest'
import { montarPassos } from '@/modulos/painel/logica'
import { REGRAS_PADRAO, senhaComum, senhaValida, verificarSenha } from '@/utils/senha'

describe('senha', () => {
  it('aceita frase longa sem maiúscula, número ou símbolo; recusa as muito usadas, repetidas e sequências', () => {
    expect(senhaValida('girassol na janela')).toBe(true)
    expect(senhaValida('Senha@123')).toBe(true)
    for (const s of ['12345678', 'Senha123', 'aaaaaaaa', 'abababab', 'abcdefgh', 'QWERTYUIOP', '98765432']) {
      expect(senhaComum(s), s).toBe(true)
      expect(senhaValida(s), s).toBe(false)
    }
    expect(senhaValida('curta')).toBe(false)
  })

  it('as regras mostradas: tamanho e "não ser uma senha muito usada"', () => {
    expect(REGRAS_PADRAO.exige).toEqual(['incomum'])
    expect(verificarSenha('', REGRAS_PADRAO).map((i) => [i.chave, i.ok])).toEqual([['minimo', false], ['incomum', false]])
    expect(verificarSenha('girassol na janela', REGRAS_PADRAO).every((i) => i.ok)).toBe(true)
  })
})

describe('passo 1 do Comece por aqui', () => {
  const todas = () => true
  it('administrador: "Conectar seu sistema" na frente e a planilha como segundo caminho', () => {
    const [p] = montarPassos({}, todas, true)
    expect(p).toMatchObject({ para: '/integracoes', acao: 'Conectar seu sistema', outro: { para: '/contatos/importar', acao: 'Importar planilha' } })
    expect(p!.descricao).toContain('Bling')
  })

  it('quem não é administrador (não abre Integrações) segue com a planilha', () => {
    const [p] = montarPassos({}, todas, false)
    expect(p).toMatchObject({ para: '/contatos/importar', acao: 'Importar planilha' })
    expect(p!.outro).toBeUndefined()
  })
})

describe('grade dos indicadores do Início', () => {
  it('com 5 cartões: 6 colunas no computador, 3 em cima e os 2 últimos de meia largura', async () => {
    const { mount } = await import('@vue/test-utils')
    const { createPinia, setActivePinia } = await import('pinia')
    const { createMemoryHistory, createRouter } = await import('vue-router')
    const CartoesIndicadores = (await import('@/modulos/painel/CartoesIndicadores.vue')).default
    setActivePinia(createPinia())
    const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<div />' } }] })
    const montar = (gerada: unknown) =>
      mount(CartoesIndicadores, { props: { atencao: null, gerada, csat: null, taxa: null } as never, global: { plugins: [router] } })
    const cinco = montar({ valor: 0, indicacoes: 0, ofertas: 0 })
    const sec = cinco.get('section')
    expect(sec.findAll(':scope > div')).toHaveLength(5)
    expect(sec.attributes('data-quantos')).toBe('5')
    expect(sec.classes()).toContain('lg:grid-cols-6')
    const quatro = montar(null).get('section')
    expect(quatro.findAll(':scope > div')).toHaveLength(4)
    expect(quatro.classes()).toContain('lg:grid-cols-4')
  })
})
