// Contar uma notícia, o ímã de cada cliente e "Se alguém sair" (docs/api-conversas.md, api-imas.md e api-ritmo.md §8): as
// frases, e as telas com o que cada clique manda para a API.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter, type Router } from 'vue-router'
import type { ClienteEnsaio, ClienteNaConversa, ConversaAberta, Decisao, Ensaio, Pontes } from '@/api'
import ContandoView from '@/modulos/cara/ContandoView.vue'
import ContarView from '@/modulos/cara/ContarView.vue'
import HojeTela from '@/modulos/cara/HojeTela.vue'
import ImasView from '@/modulos/cara/ImasView.vue'
import PontesView from '@/modulos/cara/PontesView.vue'
import { aMais, andamento, antesDeComecar, canalNoGrupo, depoisDeContar, faltaContar, humorDe, mensagemInteira, opcoesDeGrupo, porqueEsperar, resumoDaConversa } from '@/modulos/cara/contar'
import { cenaDoToque, nomesCurtos } from '@/modulos/cara/frases'
import { conversa as historiaEmFalas } from '@/modulos/cara/historia'
import { humorDaDecisao } from '@/modulos/cara/humor'
import { atalhosDe, lugarDe } from '@/modulos/cara/lugares'
import { apresentacao, dosClientes, soConhecem } from '@/modulos/cara/pontes'
import { limparDia } from '@/modulos/cara/usarDia'
import PaginaToque from '@/publico/PaginaToque.vue'
import { useSessaoStore } from '@/stores/sessao'
import { apiFalsa, type Chamada } from './apiFalsa'
import { cliente, decisao } from './caraDados'

const HOJE = '2026-12-24'
const t = (s: string) => s.replace(/\u00a0/g, ' ').replace(/\s+/g, ' ').trim()
const alguem = (extra: Partial<ClienteEnsaio> = {}): ClienteEnsaio => ({
  id: 1, nome: 'Atacado Norte', por_mes: 20000, situacao: 'no_ritmo', nota: null, grupo: 'ligar', motivo: 'pesa', dias: null, canal: 'ligacao', canais: ['email', 'whatsapp', 'ligacao'],
  contato: { id: 11, nome: 'Paula Lima' }, responsavel: { id: 5, nome: 'Felipe Reis' }, ...extra,
})
const ensaio = (extra: Partial<Ensaio> = {}): Ensaio => ({
  hoje: HOJE, frase: 'O preço sobe 6% a partir de 1º de fevereiro.', texto: 'A partir de 1º de fevereiro, os nossos preços sobem 6%.', roteiro: 'Quis falar com você antes. Como isso fica para você?',
  assunto: 'Os nossos preços', conta: 'Aurora', eu: 'Marcelo', sem_contato: { total: 0, nomes: [] }, antigos: 0, tem_compras: true, saem_em: null,
  clientes: [
    alguem(),
    alguem({ id: 2, nome: 'Padaria Sol', por_mes: 2000, grupo: 'avisar', motivo: null, canal: 'email', contato: { id: 12, nome: 'Lia Souza' }, responsavel: null }),
    alguem({ id: 3, nome: 'Mercado Bom Preço', por_mes: 3000, grupo: 'avisar', motivo: null, canal: 'email', contato: { id: 13, nome: 'Túlio Barros' } }),
    alguem({ id: 4, nome: 'Embalagens', por_mes: 30000, grupo: 'esperar', motivo: 'reclamou', dias: 1, canal: 'email', nota: [1, 4, 'nps'], contato: { id: 14, nome: 'Marcos Teles' } }),
  ],
  ...extra,
})
const naConversa = (extra: Partial<ClienteNaConversa> = {}): ClienteNaConversa => ({
  id: 1, nome: 'Atacado Norte', por_mes: 20000, nota: null, grupo: 'ligar', motivo: 'pesa', dias: null, canal: 'ligacao', canais: ['email', 'whatsapp', 'ligacao'], compras: 'no_ritmo', situacao: 'vez',
  ja_pode: false, depois: null, contato: { id: 11, nome: 'Paula Lima', telefone: '5562988887777', celular: '5562988887777' }, quem: 'Felipe', erro: null, contado_em: null, sai_em: null, ...extra,
})
function aberta(clientes: ClienteNaConversa[], extra: Partial<ConversaAberta> = {}): ConversaAberta {
  const soma = { contado: 0, enviando: 0, vez: 0, falhou: 0, espera: 0, fora: 0 }
  for (const c of clientes) soma[c.situacao]++
  return {
    id: 9, tipo: 'preco', frase: 'O preço sobe 6% a partir de 1º de fevereiro.', criada_em: '2026-12-24T13:00:00Z', criada_por: 'Marcelo', encerrada_em: null, aberta: true, total: clientes.length, soma,
    depois: { comprou: 0, cedo: soma.contado, parou: 0, a_mais: 0 }, hoje: HOJE, dados: { percentual: 6 }, texto: 'Os preços sobem 6%.', roteiro: 'Quis falar com você antes.', conta: 'Aurora', clientes, ...extra,
  }
}

let router: Router
function entrar(pode = ['contatos.ver', 'contatos.editar', 'decisoes.aceitar', 'respostas.ver']) {
  useSessaoStore().definirSessao({
    token: 't', expira_em: '2099-01-01T00:00:00Z',
    usuario: { id: 1, nome: 'Marcelo Mendes', email: 'm@x.com.br', cargo: null, perfil: 'gestor', situacao: 'ativo', email_confirmado: true, ultimo_acesso: null, superadmin: false } as never,
    conta: { id: 1, nome: 'Aurora', plano: null, situacao: 'cortesia', teste_ate: null, demonstracao: false }, permissoes: pode as never,
  }, false)
}
async function montar(componente: object, props: Record<string, unknown> = {}, caminho = '/contar'): Promise<VueWrapper> {
  router = createRouter({ history: createMemoryHistory(), routes: [{ path: '/:p(.*)*', component: { template: '<p>outra</p>' } }] })
  await router.push(caminho)
  const w = mount(componente, { props, global: { plugins: [router] }, attachTo: document.body })
  await vi.waitFor(() => flushPromises())
  await new Promise((r) => setTimeout(r, 5))
  await flushPromises()
  return w
}
const pedidos = ({ chamadas }: { chamadas: Chamada[] }, metodo: string, caminho: string) => chamadas.filter((c) => c.metodo === metodo && c.caminho === caminho)
const trocar = async (w: VueWrapper, rotulo: string, opcao: string, qual = 0) => {
  await w.findAll(`button[aria-label^="${rotulo}"]`)[qual]!.trigger('click')
  await w.findAll('[role=option]').find((o) => o.text() === opcao)!.trigger('click')
  await flushPromises()
}

beforeEach(() => {
  setActivePinia(createPinia())
  limparDia()
  localStorage.clear()
  sessionStorage.clear()
})
afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  vi.useRealTimers()
  document.body.innerHTML = ''
})

describe('as palavras da notícia', () => {
  it('a mensagem inteira é a que a API manda', () => {
    expect(mensagemInteira('O preço sobe.', 'whatsapp', 'Paula', 'Felipe', 'Aurora')).toBe('Olá, Paula! Aqui é Felipe, da Aurora. O preço sobe.')
    expect(mensagemInteira('O preço sobe.', 'email', 'Paula', 'Felipe', 'Aurora')).toBe('Olá, Paula! Aqui é Felipe, da Aurora.\n\nO preço sobe.')
    expect(mensagemInteira('Quis falar antes.', 'ligacao', 'Paula', '', 'Aurora')).toBe('Paula, tudo bem? Aqui é da Aurora. Quis falar antes.')
  })
  it('por que ainda não', () => {
    const c = (motivo: ClienteEnsaio['motivo'], dias: number | null = null) => porqueEsperar({ motivo, dias, nome: 'Pequi' }, 'Lúcia', HOJE)
    expect(c('reclamou', 1)).toBe('Lúcia reclamou ontem. Uma notícia dessas agora vira motivo para ir embora. Resolva primeiro.')
    expect(c('aberto')).toContain('ainda está em aberto')
    expect(c('parou', 32)).toBe('Lúcia está há 32 dias sem comprar. Primeiro, um toque para entender o que houve.')
    expect(c('falta_contar')).toContain('Conte essa notícia boa primeiro')
    expect(c(null)).toBe('Você deixou Pequi para depois.')
  })
  it('a carinha mostra o que segura, e só o motivo pinta de triste', () => {
    expect(humorDe({ situacao: 'parou', motivo: 'parou', nota: null })).toBe('dormindo')
    expect(humorDe({ situacao: 'no_ritmo', motivo: 'reclamou', nota: [1, 4, 'nps'] })).toBeLessThan(-0.6)
    expect(humorDe({ situacao: 'no_ritmo', motivo: null, nota: null })).toBe(0.5)
  })
  it('quem muda de grupo muda de caminho, só pelos que servem', () => {
    expect(opcoesDeGrupo({ canais: ['email', 'ligacao'] }, 'whatsapp').map((o) => o.rotulo)).toEqual(['avisar por e-mail', 'ligar', 'esperar'])
    expect(opcoesDeGrupo({ canais: ['ligacao'] }, 'email').map((o) => o.valor)).toEqual(['ligar', 'esperar'])
    expect(canalNoGrupo({ canais: ['email', 'ligacao'] }, 'ligar', 'email')).toBe('ligacao')
    expect(canalNoGrupo({ canais: ['email'] }, 'ligar', 'email')).toBe('email')
    expect(canalNoGrupo({ canais: ['email', 'whatsapp'] }, 'avisar', 'whatsapp')).toBe('whatsapp')
  })
  it('quanto entra a mais, e o que acontece ao começar', () => {
    expect(aMais(ensaio().clientes, 6)).toEqual({ agora: 1500, depois: 1800 })
    expect(antesDeComecar(ensaio(), 2, false, null)).toBe('Dois e-mails saem agora, em nome de quem cuida de cada cliente. Com os outros, vamos um por um.')
    expect(antesDeComecar(ensaio({ saem_em: '2026-12-26T11:00:00Z' }), 1, true, null)).toBe('Um e-mail sai no sábado, às 8h, em nome de quem cuida de cada cliente.')
    expect(antesDeComecar(ensaio(), 2, true, { quem: 'Ana', no_lugar: 'Felipe' })).toBe('Ana passa a cuidar dos clientes de Felipe, e dois e-mails saem agora, em nome de quem cuida de cada cliente.')
    expect(antesDeComecar(ensaio(), 0, false, null)).toBe('Vamos um por um.')
  })
  it('como anda, e no que deu', () => {
    const c = aberta([naConversa(), naConversa({ id: 2, situacao: 'enviando', sai_em: '2026-12-26T11:30:00Z' }), naConversa({ id: 3, situacao: 'contado' }), naConversa({ id: 4, situacao: 'contado' })])
    expect(andamento(c)).toBe('Dois já sabem. Um e-mail sai no sábado, às 8h30. Falta um.')
    const deu = (comprou: number, cedo: number, parou: number) => depoisDeContar({ depois: { comprou, cedo, parou, a_mais: null }, soma: { ...c.soma, contado: comprou + cedo + parou } })
    expect(deu(0, 5, 0)).toBe('Ainda é cedo. Acompanho as compras de cada um por 60 dias.')
    expect(deu(19, 0, 1)).toBe('19 de 20 continuaram comprando.')
    expect(deu(20, 0, 0)).toBe('Os 20 que ouviram continuaram comprando.')
    expect(deu(3, 2, 0)).toBe('Até agora, os três que já podiam voltar continuaram comprando. De dois ainda é cedo para dizer.')
    expect(t(resumoDaConversa({ ...c, aberta: false, criada_em: '2026-10-10T13:00:00Z', depois: { comprou: 20, cedo: 0, parou: 0, a_mais: 6356 } }, HOJE))).toBe('10 de outubro, todos continuaram comprando, R$ 6.356 a mais por mês')
    expect(resumoDaConversa(c, HOJE)).toBe('hoje, falta um')
  })
  it('a linha de Hoje', () => {
    expect(faltaContar({ tipo: 'preco', faltam: 4, nome: null })).toBe('Faltam quatro clientes saberem do novo preço.')
    expect(faltaContar({ tipo: 'vendedor', faltam: 1, nome: 'Padaria Sol' })).toBe('Falta Padaria Sol saber quem cuida dele agora.')
  })
})

describe('contar uma notícia', () => {
  const api = (e: Partial<Ensaio> = {}, extra: Record<string, (c: Chamada) => unknown> = {}) =>
    apiFalsa({
      'GET /conversas': () => ({ hoje: HOJE, conversas: [aberta([naConversa({ situacao: 'contado' })], { aberta: false, frase: 'O preço subiu 4%.', depois: { comprou: 1, cedo: 0, parou: 0, a_mais: 800 } })] }),
      'POST /conversas/ensaio': () => ensaio(e), 'POST /conversas': () => aberta([naConversa()]), ...extra,
    })
  it('primeiro, o que é; as de antes ficam embaixo, com no que deram', async () => {
    api()
    entrar()
    const w = await montar(ContarView)
    expect(w.get('[data-titulo]').text()).toBe('O que você precisa contar?')
    expect(w.findAll('[data-noticia]').map((b) => b.text())).toEqual(['O preço vai subir', 'A entrega vai atrasar', 'Mudou quem atende', 'Outra coisa'])
    expect(t(w.get('[data-conversas]').text())).toContain('O preço subiu 4%.')
    await w.get('[data-noticia=preco]').trigger('click')
    await flushPromises()
    expect(router.currentRoute.value.query.tipo).toBe('preco')
    w.unmount()
  })
  it('a frase, os três grupos e a mensagem de cada um; quem não pode ouvir diz por quê', async () => {
    const falsa = api()
    entrar()
    const w = await montar(ContarView, {}, '/contar?tipo=preco')
    expect(t(w.get('[data-titulo]').text())).toMatch(/^O preço sobe % a partir de 1º de /)
    expect((w.get('[data-titulo] input').element as HTMLInputElement).value).toBe('6')
    expect(pedidos(falsa, 'POST', '/conversas/ensaio')[0]!.corpo).toMatchObject({ tipo: 'preco', percentual: 6, motivo: 'fornecedor', para: 'todos', por_onde: 'email' })
    expect(w.findAll('[data-grupo]').map((g) => g.get('h2').text())).toEqual(['Pode avisar', 'Ligue você', 'Ainda não'])
    const avisar = w.get('[data-grupo=avisar]')
    expect(t(avisar.text())).toContain('Olá, Lia! Aqui é Marcelo, da Aurora.') // sem vendedor, assina quem conta
    await avisar.get('[data-rosto="Mercado Bom Preço"]').trigger('click')
    expect(t(avisar.text())).toContain('Olá, Túlio! Aqui é Felipe, da Aurora.')
    expect(avisar.get('[data-rosto="Mercado Bom Preço"]').attributes('aria-pressed')).toBe('true')
    expect(t(w.get('[data-grupo=ligar]').text())).toContain('1 cliente, o que mais compra')
    expect(t(w.get('[data-porque-esperar]').text())).toContain('Marcos reclamou ontem.')
    expect(w.findAll('[data-grupo=esperar] .laranja')).toHaveLength(1)
    expect(w.findAll('[data-grupo=avisar] .laranja, [data-grupo=ligar] .laranja')).toHaveLength(0)
    expect(w.findAll('[data-a-mais] p').map((p) => t(p.text()))).toEqual(['R$ 1.500 a mais por mês', 'se ninguém sair, e mais R$ 1.800 quando o outro puder ouvir.'])
    w.unmount()
  })
  it('mudar a frase lê de novo; passar alguém de grupo e mudar o texto vão junto ao começar', async () => {
    const falsa = api()
    entrar()
    const w = await montar(ContarView, {}, '/contar?tipo=preco')
    await w.get('[data-titulo] input').setValue('7,5')
    await new Promise((r) => setTimeout(r, 300))
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/conversas/ensaio').at(-1)!.corpo).toMatchObject({ percentual: 7.5 })
    await trocar(w, 'O que fazer com este cliente', 'avisar por e-mail', 2) // Embalagens, que devia esperar
    expect(w.find('[data-grupo=esperar]').exists()).toBe(false)
    expect(w.get('[data-comecar]').text()).toBe('Avisar 3 clientes')
    await w.get('[data-grupo=avisar] [data-balao]').setValue('Os preços sobem 7,5% em fevereiro.')
    await w.get('[data-comecar]').trigger('click')
    expect(pedidos(falsa, 'POST', '/conversas')).toHaveLength(0) // ainda não: pede a confirmação
    expect(w.get('[data-confirma]').text()).toBe('Três e-mails saem agora, em nome de quem cuida de cada cliente. Com os outros, vamos um por um.')
    await w.get('[data-confirmar]').trigger('click')
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/conversas')[0]!.corpo).toMatchObject({ percentual: 7.5, texto: 'Os preços sobem 7,5% em fevereiro.', grupos: { 4: 'avisar' } })
    expect(router.currentRoute.value.path).toBe('/contar/9')
    w.unmount()
  })
  it('quem mudou de grupo numa notícia não muda na outra', async () => {
    const falsa = api()
    entrar()
    const w = await montar(ContarView, {}, '/contar?tipo=preco')
    await trocar(w, 'O que fazer com este cliente', 'esperar') // Padaria Sol
    expect(w.get('[data-grupo=esperar]').text()).toContain('2 clientes')
    await router.push('/contar?tipo=outra')
    await w.get('[data-balao]').setValue('De 24 a 2, não vamos entregar.')
    await new Promise((r) => setTimeout(r, 300))
    await flushPromises()
    expect(w.get('[data-grupo=esperar]').text()).toContain('1 cliente')
    await w.get('[data-comecar]').trigger('click')
    await w.get('[data-confirmar]').trigger('click')
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/conversas')[0]!.corpo).toMatchObject({ tipo: 'outra', grupos: {} })
    w.unmount()
  })
  it('o vendedor mudou: quem sai e quem entra; com uma pessoa só na equipe, falta alguém', async () => {
    const pontes = (n: number): Pontes => ({ hoje: HOJE, conta: 'Aurora', equipe: [{ id: 5, nome: 'Felipe Reis', tem_email: true }, { id: 6, nome: 'Ana Rocha', tem_email: true }].slice(0, n), pessoas: [], sem_ninguem: { clientes: 0, por_mes: 0 }, tem_compras: true })
    const falsa = api({}, { 'GET /ritmo/pontes': () => pontes(2) })
    entrar()
    let w = await montar(ContarView, {}, '/contar?tipo=vendedor&sai=5')
    expect(t(w.get('[data-titulo]').text())).toBe('Ana cuida dos clientes de Felipe')
    expect(pedidos(falsa, 'POST', '/conversas/ensaio')[0]!.corpo).toMatchObject({ tipo: 'vendedor', sai_id: 5, entra_id: 6 })
    expect(t(w.get('[data-grupo=avisar]').text())).toContain('Aqui é Ana, da Aurora.')
    w.unmount()
    api({}, { 'GET /ritmo/pontes': () => pontes(1) })
    w = await montar(ContarView, {}, '/contar?tipo=vendedor')
    expect(w.get('[data-titulo]').text()).toBe('Quem vai cuidar desses clientes?')
    w.unmount()
  })
  it('outra coisa: só lê depois de escrita', async () => {
    const falsa = api()
    entrar()
    const w = await montar(ContarView, {}, '/contar?tipo=outra')
    expect(pedidos(falsa, 'POST', '/conversas/ensaio')).toHaveLength(0)
    await w.get('[data-balao]').setValue('De 24 a 2, não vamos entregar.')
    await new Promise((r) => setTimeout(r, 300))
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/conversas/ensaio')[0]!.corpo).toMatchObject({ tipo: 'outra', escrito: 'De 24 a 2, não vamos entregar.' })
    w.unmount()
  })
})

describe('a conversa em andamento', () => {
  /** Uma API que anda: contar, deixar de fora e voltar atrás mudam a situação. */
  function api(clientes: ClienteNaConversa[]) {
    let l = clientes
    return apiFalsa({
      'GET /conversas/:id': () => aberta(l),
      'POST /conversas/:id/clientes/:empresa': (c) => {
        const { acao, canal } = c.corpo as { acao: string; canal?: string }
        const id = Number(c.caminho.split('/')[4])
        l = l.map((x) => (x.id !== id ? x : { ...x, situacao: acao === 'contei' ? (canal === 'email' ? 'enviando' : 'contado') : acao === 'fora' ? 'fora' : 'vez' }))
        return aberta(l)
      },
      'POST /conversas/:id/encerrar': () => aberta(l, { aberta: false }),
    })
  }
  const DOIS = [naConversa(), naConversa({ id: 2, nome: 'Rede Compre Bem', contato: { id: 12, nome: 'Sílvia Moura', telefone: '5562977776666', celular: '5562977776666' } }), naConversa({ id: 4, nome: 'Pequi Marista', situacao: 'espera', grupo: 'esperar', motivo: 'parou', dias: 32, contato: { id: 14, nome: 'Lúcia Prado', telefone: null, celular: null } })]
  it('um por vez: o telefone, o que dizer, e "Já falei" passa ao próximo, com desfazer', async () => {
    const falsa = api(DOIS)
    entrar()
    const w = await montar(ContandoView, { conversaId: 9 })
    expect(w.get('[data-titulo]').text()).toBe('Atacado Norte')
    expect(w.get('[data-ligar]').attributes('href')).toBe('tel:+5562988887777')
    expect((w.get('[data-balao]').element as HTMLTextAreaElement).value).toBe('Paula, tudo bem? Aqui é Felipe, da Aurora. Quis falar com você antes.')
    await w.get('[data-contei]').trigger('click')
    await new Promise((r) => setTimeout(r, 1250))
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/conversas/9/clientes/1')[0]!.corpo).toMatchObject({ acao: 'contei', canal: 'ligacao' })
    expect(w.get('[data-titulo]').text()).toBe('Rede Compre Bem')
    expect(t(w.get('[data-voz]').text())).toBe('Paula já sabe. Desfazer')
    await w.get('[data-desfazer]').trigger('click')
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/conversas/9/clientes/1').at(-1)!.corpo).toEqual({ acao: 'voltar' })
    expect(w.get('[data-titulo]').text()).toBe('Atacado Norte')
    w.unmount()
  })
  it('pelo WhatsApp, a conversa abre com a mensagem de quem está em cena', async () => {
    const abrir = vi.fn()
    vi.stubGlobal('open', abrir)
    api([naConversa({ canal: 'whatsapp', canais: ['whatsapp', 'ligacao'] })])
    entrar()
    const w = await montar(ContandoView, { conversaId: 9 })
    expect(w.get('[data-contei]').text()).toBe('Abrir a conversa')
    await w.get('[data-balao]').setValue('Oi, Paula! O preço sobe 6%.')
    await w.get('[data-contei]').trigger('click')
    expect(abrir).toHaveBeenCalledWith('https://wa.me/5562988887777?text=Oi%2C%20Paula!%20O%20pre%C3%A7o%20sobe%206%25.', '_blank', 'noopener')
    w.unmount()
  })
  it('agora não e não contar; no fim, sobra quem ainda não pode ouvir', async () => {
    const falsa = api(DOIS)
    entrar()
    const w = await montar(ContandoView, { conversaId: 9 })
    await w.get('[data-pular]').trigger('click')
    expect(w.get('[data-titulo]').text()).toBe('Rede Compre Bem')
    await w.get('[data-fora]').trigger('click')
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/conversas/9/clientes/2')[0]!.corpo).toEqual({ acao: 'fora' })
    expect(w.get('[data-titulo]').text()).toBe('Falta um, quando você quiser.')
    await w.get('[data-continuar]').trigger('click')
    expect(w.get('[data-titulo]').text()).toBe('Atacado Norte')
    expect(t(w.get('[data-esperam]').text())).toContain('Lúcia está há 32 dias sem comprar.')
    await w.get('[data-contar-assim]').trigger('click')
    expect(w.get('[data-titulo]').text()).toBe('Pequi Marista')
    w.unmount()
  })
  it('terminar pede um segundo clique e fecha a fila', async () => {
    const falsa = api([naConversa({ situacao: 'enviando', sai_em: '2026-12-26T11:00:00Z' })])
    entrar()
    const w = await montar(ContandoView, { conversaId: 9 })
    expect(w.get('[data-titulo]').text()).toBe('Está a caminho de todos.')
    expect(w.get('[data-vao-saber] h2').text()).toBe('No sábado, às 8h')
    await w.get('[data-encerrar]').trigger('click')
    expect(pedidos(falsa, 'POST', '/conversas/9/encerrar')).toHaveLength(0)
    expect(w.get('[data-encerrar-sim]').text()).toBe('Terminar e não mandar o que falta')
    await w.get('[data-encerrar-sim]').trigger('click')
    await flushPromises()
    expect(w.find('[data-encerrar]').exists()).toBe(false)
    w.unmount()
  })
  it('depois, quem continuou e quem parou, que leva ao cliente', async () => {
    apiFalsa({ 'GET /conversas/:id': () => aberta([naConversa({ situacao: 'contado', depois: 'comprou' }), naConversa({ id: 2, nome: 'Bar do Porto', situacao: 'contado', depois: 'parou' })], { depois: { comprou: 1, cedo: 0, parou: 1, a_mais: 1200 } }) })
    entrar()
    const w = await montar(ContandoView, { conversaId: 9 })
    expect(t(w.get('[data-ganho]').text())).toBe('R$ 1.200 a mais por mês')
    expect(t(w.get('[data-depois]').text())).toContain('Um de dois continuou comprando.')
    expect(w.get('[data-depois] [data-rosto="Bar do Porto"]').attributes('href')).toBe('/contatos/empresas/2')
    w.unmount()
  })
})

describe('o ímã de cada cliente', () => {
  const lista = (codigos: (string | null)[]) => ({ conta: 'Aurora', logo_url: null, sem_contato: 2, clientes: codigos.map((codigo, i) => ({ id: i + 1, nome: ['Atacado Norte', 'Padaria Sol'][i]!, codigo, quem: 'Felipe', toques: i, ultimo: i ? '2026-12-23T15:00:00Z' : null })) })
  it('na primeira visita cada cliente ganha o código; a folha sai com o de cada um', async () => {
    const imprimir = vi.fn()
    vi.stubGlobal('print', imprimir)
    const falsa = apiFalsa({ 'GET /imas': () => lista([null, 'bbbbbbbbbbb2']), 'POST /imas': () => lista(['aaaaaaaaaaa2', 'bbbbbbbbbbb2']) })
    entrar()
    const w = await montar(ImasView, {}, '/imas')
    expect(pedidos(falsa, 'POST', '/imas')).toHaveLength(1)
    await vi.waitFor(() => expect(w.find('[data-ima] .qr path').exists()).toBe(true), { timeout: 5000 })
    expect(w.get('[data-experimentar]').attributes('href')).toBe(`${location.origin}/t/aaaaaaaaaaa2`)
    expect(w.findAll('[data-lista] li').map((l) => t(l.text()))[1]).toContain('ainda não tocou')
    expect(t(w.text())).toContain('2 clientes ficaram de fora: falta um contato deles.')
    await w.get('[data-imprimir]').trigger('click')
    await vi.waitFor(() => expect(imprimir).toHaveBeenCalledOnce())
    expect(document.querySelectorAll('.folha-de-imas .ima')).toHaveLength(2)
    window.dispatchEvent(new Event('afterprint'))
    await flushPromises()
    expect(document.querySelectorAll('.folha-de-imas .ima')).toHaveLength(0)
    w.unmount()
  })
  it('o ímã sumiu: o código novo entra no lugar', async () => {
    apiFalsa({ 'GET /imas': () => lista(['aaaaaaaaaaa2']), 'POST /imas/:id/trocar': () => ({ codigo: 'ccccccccccc3' }) })
    entrar()
    const w = await montar(ImasView, {}, '/imas')
    await w.get('[data-trocar]').trigger('click')
    await w.get('[data-trocar-sim]').trigger('click')
    await flushPromises()
    expect(w.get('[data-experimentar]').attributes('href')).toContain('/t/ccccccccccc3')
    w.unmount()
  })
})

describe('a página do ímã, sem login', () => {
  const pagina = (extra = {}) => ({ conta: 'Distribuidora Aurora', logo_url: null, cliente: 'Atacado Norte', quem: 'Felipe', recebido_em: null, mencao_toqqi: null, ...extra })
  const abrir = async (rotas: Record<string, (c: Chamada) => unknown>) => {
    const falsa = apiFalsa(rotas)
    window.history.replaceState(null, '', '/t/aaaaaaaaaaa2')
    const w = mount(PaginaToque, { attachTo: document.body })
    await flushPromises()
    return { w, falsa }
  }
  afterEach(() => window.history.replaceState(null, '', '/'))
  it('uma carinha, umas palavras, e quem cuida já sabe', async () => {
    const { w, falsa } = await abrir({ 'GET /publico/toque/:c': () => pagina({ recebido_em: '2026-12-24T18:40:00Z' }), 'POST /publico/toque/:c': () => ({ quem: 'Felipe', junto: true }) })
    expect(t(w.text())).toContain('O seu recado das 15h40 já chegou. Felipe vai falar com você.')
    await w.get('[data-cara=triste]').trigger('click')
    await flushPromises()
    expect(w.get('h1').text()).toBe('O que aconteceu?')
    await w.get('[data-texto]').setValue('  Faltou uma caixa. ')
    await w.get('form').trigger('submit')
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/publico/toque/aaaaaaaaaaa2')[0]!.corpo).toEqual({ cara: 'triste', texto: 'Faltou uma caixa.' })
    expect(w.get('h1').text()).toBe('Pronto. Felipe já sabe.')
    w.unmount()
  })
  it('código que não vale mais', async () => {
    const { w } = await abrir({})
    expect(w.get('h1').text()).toBe('Este ímã não vale mais.')
    w.unmount()
  })
})

describe('quem chamou pelo ímã, nas telas', () => {
  const doIma = (extra: Partial<Decisao> = {}) => decisao({ dados: { ima: true, nota: 1, tipo_nota: 'csat', comentario: 'Faltou uma caixa.', quem: 'João', data_resposta: '2026-12-24T18:40:00Z' }, ...extra })
  it('a cena diz que ele chamou, quando e quem foi', () => {
    expect(cenaDoToque(doIma(), 6000, HOJE)).toMatchObject({ fala: '“Faltou uma caixa.”', leg: 'João, pelo ímã, hoje às 15h40' })
    const calado = doIma({ dados: { ima: true, nota: 3, tipo_nota: 'csat', data_resposta: '2026-12-24T18:00:00Z' } })
    expect(cenaDoToque(calado, null, HOJE)).toMatchObject({ fala: 'Encostou no ímã e escolheu a carinha de mais ou menos.', leg: 'Pelo ímã, hoje às 15h' })
    expect(humorDaDecisao(calado)).toBe(0)
  })
  it('na conversa com o cliente, o ímã e a notícia aparecem com as palavras deles', () => {
    const f = historiaEmFalas({ hoje: HOJE, historia: [
      { tipo: 'resposta', id: 1, dia: 0, quem: null, nota: 1, tipo_nota: 'csat', grupo: 'insatisfeito', canal: 'ima', texto: null },
      { tipo: 'noticia', id: 2, dia: 1, quem: 'Felipe Reis', com: 'Paula', canal: 'ligacao', texto: 'x', frase: 'O preço sobe 6%.', conversa: 9 },
    ] } as never)
    expect(f.map((x) => [x.texto, x.leg])).toEqual([['Encostou no ímã e só escolheu a carinha.', 'Pelo ímã, hoje'], ['O preço sobe 6%.', 'Felipe contou ontem, por telefone.']])
  })
  it('com Hoje aberta, quem acabou de chamar aparece sem recarregar', async () => {
    const fila = [decisao()]
    apiFalsa({
      'GET /ritmo': () => ({ hoje: HOJE, dias: 120, motivo: null, notas_ate: HOJE, total: 2, situacoes: { no_ritmo: 2 }, tristes: { total: 0, nome: null }, clientes: [cliente(), cliente({ id: 2, nome: 'Mercado Central' })], pesquisa: null, conversa: { id: 9, tipo: 'preco', faltam: 2, nome: null } }),
      'GET /decisoes/resumo': () => ({ pendentes: fila.length, valor_em_jogo: 0, pausado: false, pode_configurar: true, proximas: fila, responsaveis: [] }),
      'GET /decisoes': () => ({ itens: [], total: 0, pagina: 1, por_pagina: 30, resumo: {} }),
    })
    entrar()
    const w = await montar(HojeTela, {}, '/inicio')
    expect(t(w.get('[data-nota-do-dia]').text())).toBe('Faltam dois clientes saberem do novo preço. Continuar')
    fila.push(doIma({ id: 77, empresa: { id: 2, nome: 'Mercado Central' } }))
    document.dispatchEvent(new Event('visibilitychange'))
    await vi.waitFor(() => expect(t(w.get('[data-voz]').text())).toBe('Mercado Central acabou de chamar. Ver agora'))
    expect(w.get('[data-titulo]').text()).toBe('Atacado Norte') // quem está em cena continua
    await w.get('[data-ver-quem-chamou]').trigger('click')
    expect(w.get('[data-titulo]').text()).toBe('Mercado Central')
    w.unmount()
  })
})

describe('se alguém sair', () => {
  const daPonte = (id: number, nome: string, por_mes: number, extra = {}) => ({ id, nome, por_mes, situacao: 'no_ritmo' as const, nota: null, ponte: null, contato: { id: id + 10, nome: 'Paula Lima', telefone: '5562988887777' }, canais: ['email' as const, 'ligacao' as const], espera: false, ...extra })
  const pontes = (): Pontes => ({
    hoje: HOJE, conta: 'Aurora', equipe: [{ id: 5, nome: 'Carla Mendonça', tem_email: true }, { id: 6, nome: 'Ana Rocha', tem_email: true }], sem_ninguem: { clientes: 0, por_mes: 0 }, tem_compras: true,
    pessoas: [{ id: 5, nome: 'Carla Mendonça', total: { clientes: 3, por_mes: 62000 }, so: { clientes: 3, por_mes: 62000 }, com_ponte: [], clientes: [daPonte(1, 'Embalagens', 31200, { espera: true }), daPonte(2, 'Vale Verde', 16000), daPonte(3, 'Padaria Sol', 14800)] }],
  })
  it('em palavras, sem comparar pessoas', () => {
    expect(t(soConhecem({ so: { clientes: 6, por_mes: 61800 } }, 'Carla'))).toBe('R$ 62 mil por mês só conhecem Carla')
    expect(soConhecem({ so: { clientes: 1, por_mes: 0 } }, 'Ana')).toBe('Um cliente só conhece Ana')
    expect(dosClientes({ so: { clientes: 6, por_mes: 0 }, total: { clientes: 7, por_mes: 0 } })).toBe('Seis dos sete clientes que atende.')
    expect(apresentacao('whatsapp', { cliente: 'Bruno Dias', quem: 'Ana Rocha', conta: 'Aurora', com: 'Carla Mendonça' })).toBe('Olá, Bruno! Aqui é Ana, da Aurora. Trabalho com Carla e também vou cuidar de vocês. Quando precisar de alguma coisa, pode falar comigo por aqui.')
    expect([...nomesCurtos([{ id: 1, nome: 'Carla Reis' }, { id: 2, nome: 'Carla Souza' }, { id: 3, nome: 'Ana Rocha' }]).values()]).toEqual(['Carla Reis', 'Carla Souza', 'Ana'])
  })
  it('apresentar outra pessoa começa por quem mais compra e não espera toque, e a conta diminui', async () => {
    const falsa = apiFalsa({ 'GET /ritmo/pontes': pontes, 'POST /ritmo/clientes/:id/toque': () => decisao({ id: 70, tipo: 'toque', canal: 'email', situacao: 'aceita' }) })
    entrar()
    const w = await montar(PontesView, {}, '/se-alguem-sair')
    expect(t(w.get('[data-pessoa] h2').text())).toBe('R$ 62 mil por mês só conhecem Carla')
    expect(w.get('[data-ja-saiu]').attributes('href')).toBe('/contar?tipo=vendedor&sai=5')
    await w.get('[data-abrir-apresentar]').trigger('click')
    expect(t(w.get('[data-apresentar-area]').text())).toContain('Vale Verde')
    expect(t(w.get('[data-frase]').text())).toBe('Ana se apresenta a Paula, por e-mail.')
    await w.get('[data-apresentar]').trigger('click')
    await flushPromises()
    expect(pedidos(falsa, 'POST', '/ritmo/clientes/2/toque')[0]!.corpo).toMatchObject({ contato_id: 12, canal: 'email', responsavel_id: 6, assunto: 'Muito prazer', folga: 20 })
    expect(t(w.get('[data-voz]').text())).toBe('O e-mail de Ana para Paula já vai sair. Desfazer')
    expect(t(w.get('[data-pessoa] h2').text())).toBe('R$ 46 mil por mês só conhecem Carla')
    expect(t(w.get('[data-apresentar-area]').text())).toContain('Padaria Sol')
    expect(w.get('[data-com-ponte]').text()).toBe('Vale Verde já conhece Ana.')
    w.unmount()
  })
})

describe('onde fica', () => {
  it('os atalhos de Clientes, só para quem pode, e o menu continua em Clientes', () => {
    expect(atalhosDe('clientes', () => true).map((a) => a.rotulo)).toEqual(['Contar uma notícia', 'Fazer os ímãs', 'Se alguém sair'])
    expect(atalhosDe('clientes', (p) => p === 'contatos.ver')).toEqual([])
    for (const c of ['/contar', '/contar/9', '/imas', '/se-alguem-sair']) expect(lugarDe(c)?.id).toBe('clientes')
  })
})
