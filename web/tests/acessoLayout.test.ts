// A carinha que recebe quem entra (layouts/AcessoLayout.vue).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createPinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import AcessoLayout from '@/layouts/AcessoLayout.vue'
import Cara from '@/modulos/cara/Cara.vue'

afterEach(() => (document.body.innerHTML = ''))
async function abrir(caminho: string) {
  const tela = { template: '<form><input name="email" autocomplete="email"><input name="senha" type="password" autocomplete="current-password"><p v-if="erro" role="alert">Não</p><button type="button" @click="erro = true">x</button></form>', data: () => ({ erro: false }) }
  const router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/entrar', name: 'entrar', component: tela }, { path: '/termos', name: 'termos', component: tela }, { path: '/privacidade', component: tela }] })
  await router.push(caminho)
  const w = mount(AcessoLayout, { global: { plugins: [router, createPinia()] }, attachTo: document.body })
  await flushPromises()
  return w
}
describe('a carinha de quem entra', () => {
  it('acompanha o e-mail, fecha os olhos na senha, espia se ela está à mostra e fica triste com o erro', async () => {
    const w = await abrir('/entrar')
    const humor = () => w.getComponent(Cara).props('humor')
    expect(humor()).toBe(1)
    const [email, senha] = w.findAll<HTMLInputElement>('input')
    // a carinha fica à esquerda e acima do campo: olha para a direita e para baixo
    vi.spyOn(w.get('[data-carinha]').element, 'getBoundingClientRect').mockReturnValue(new DOMRect(0, 0, 200, 200))
    vi.spyOn(email!.element, 'getBoundingClientRect').mockReturnValue(new DOMRect(500, 400, 400, 50))
    email!.element.focus()
    await email!.setValue('ana@empresa.com.br')
    expect(w.get('[data-carinha]').attributes('style')).toMatch(/--ox: 9px.*--oy: 8px/)
    senha!.element.focus()
    await flushPromises()
    expect(humor()).toBe('cobre')
    senha!.element.type = 'text'
    await flushPromises()
    expect(humor()).toBe('pisca')
    senha!.element.blur()
    await w.get('form button').trigger('click')
    await vi.waitFor(() => expect(humor()).toBe(-0.65))
    w.unmount()
  })
  it('os termos não têm carinha, e as cores saem com a tela', async () => {
    const w = await abrir('/termos')
    expect(w.find('[data-carinha]').exists()).toBe(false)
    expect(document.documentElement.classList.contains('cara')).toBe(true)
    w.unmount()
    expect(document.documentElement.classList.contains('cara')).toBe(false)
  })
})
