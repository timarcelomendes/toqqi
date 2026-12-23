// O visual "cara a cara", sem componente: o humor de cada carinha, a foto da turma e as frases.
import { describe, expect, it } from 'vitest'
import type { CarteiraRitmo, ClienteNaLista, ClienteRitmo, HistoriaCliente } from '@/api'
import {
  cenaDoCliente, cenaDoToque, comoEsta, cortar, costume, daquiA, diasAtras, dosOutros, noDia, paraAbrir, porExtenso, recado, saudacao, seisMeses,
} from '@/modulos/cara/frases'
import { conversa } from '@/modulos/cara/historia'
import { boca, daNota, humorDaDecisao, humorDoCliente } from '@/modulos/cara/humor'
import { lugarDe, lugaresDe, paginasDe, LUGARES } from '@/modulos/cara/lugares'
import { avisos, oQueFalta } from '@/modulos/cara/oQueFalta'
import { fotoDaTurma, raioDe } from '@/modulos/cara/turma'
import { cliente, decisao } from './caraDados'

const t = (s: string) => s.replace(/\u00a0/g, ' ')
const HOJE = '2026-12-22' // uma terça

describe('as carinhas', () => {
  it('a nota faz a boca: triste em baixo, reta no sete, feliz no dez', () => {
    expect([0, 6, 7, 8, 10].map((n) => Math.sign(daNota(n, 'nps')))).toEqual([-1, -1, 0, 1, 1])
    expect([1, 2, 3, 4, 5].map((n) => Math.sign(daNota(n, 'csat')))).toEqual([-1, -1, 0, 1, 1])
    // a curva: o meio da boca fica acima (triste) ou abaixo (feliz) das pontas, na tela
    const curva = (m: number) => {
      const [, y, meio] = /^M[\d.]+ ([\d.]+)Q50 ([\d.]+)/.exec(boca(m))!.map(Number)
      return meio! - y!
    }
    expect(curva(1)).toBeGreaterThan(5)
    expect(curva(0)).toBe(0)
    expect(curva(-1)).toBeLessThan(-5)
  })
  it('quem parou dorme; quem falou há pouco mostra a nota; os outros, o que as compras dizem', () => {
    expect(humorDoCliente('parou', [3, 10, 'nps'])).toBe('dormindo')
    expect(humorDoCliente('no_ritmo', [10, 3, 'nps'])).toBe(daNota(3, 'nps'))
    // a nota de muito tempo atrás já não diz como ele está
    expect(humorDoCliente('no_ritmo', [90, 3, 'nps'])).toBe(0.5)
    expect(humorDoCliente('no_ritmo', [90, 9, 'nps'])).toBe(1)
    expect(humorDoCliente('caiu', null)).toBe(0)
    expect(humorDaDecisao(decisao())).toBeLessThan(-0.6)
    expect(humorDaDecisao(decisao({ tipo: 'queda_compras', dados: { sinal: 'parou' } }))).toBe('dormindo')
  })
  it('a foto da turma: ninguém encosta em ninguém e o maior fica no meio', () => {
    const foto = fotoDaTurma(Array.from({ length: 24 }, (_, i) => ({ raio: 20 + ((i * 7) % 30), i })))
    const c = foto.caras.map((p) => ({ x: p.x + p.raio, y: p.y + p.raio, r: p.raio }))
    for (const [i, a] of c.entries()) for (const b of c.slice(i + 1)) expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThanOrEqual(a.r + b.r + 6.9)
    const maior = c.reduce((m, x) => (x.r > m.r ? x : m))
    expect(Math.abs(maior.x - foto.largura / 2)).toBeLessThan(foto.largura / 4)
    expect(foto.largura).toBeGreaterThan(foto.altura)
    expect(Math.min(...foto.caras.map((p) => p.x), ...foto.caras.map((p) => p.y))).toBeGreaterThanOrEqual(-0.01)
    expect(fotoDaTurma([])).toEqual({ largura: 0, altura: 0, caras: [] })
  })
  it('quem compra mais aparece maior; sem valores, todos iguais', () => {
    const raio = raioDe([1000, 4000, 9000])
    expect([raio(1000), raio(9000)]).toEqual([23, 56])
    expect(raio(4000)).toBeGreaterThan(raio(1000))
    const igual = raioDe([null, null])
    expect(igual(null)).toBe(igual(500))
  })
})

describe('as frases', () => {
  it('datas de quem fala, não de sistema', () => {
    expect([0, 1, -1, 4, 21, -10].map((d) => noDia(HOJE, d))).toEqual(['hoje', 'ontem', 'amanhã', 'na sexta', 'em 1º de dezembro', 'em 1º de janeiro'])
    expect([0, 1, 2, 5, 9].map((d) => daquiA(HOJE, d))).toEqual(['hoje', 'amanhã', 'na quinta', 'no domingo', 'em 9 dias'])
    // 23h de 20/12 em Brasília já é 21/12 em UTC: vale o dia de Brasília
    expect(diasAtras(HOJE, '2026-12-21T02:00:00Z')).toBe(2)
    expect(diasAtras(HOJE, '2026-12-30')).toBe(-8)
    expect([1, 7, 10, 15, 30, null].map(costume)).toEqual(['todo dia', 'toda semana', 'a cada 10 dias', 'a cada duas semanas', 'todo mês', ''])
  })
  it('o cumprimento é o da hora de Brasília', () => {
    expect(['2026-12-22T11:00:00Z', '2026-12-22T17:00:00Z', '2026-12-22T23:00:00Z', '2026-12-22T04:00:00Z'].map((m) => saudacao('Marcelo Mendes', new Date(m)))).toEqual([
      'Bom dia, Marcelo.', 'Boa tarde, Marcelo.', 'Boa noite, Marcelo.', 'Boa noite, Marcelo.',
    ])
    expect([1, 2, 10, 23].map((n) => porExtenso(n))).toEqual(['um', 'dois', 'dez', '23'])
    expect(porExtenso(2, true)).toBe('duas')
  })
  it('por que ele pede um toque', () => {
    const cena = (extra: Parameters<typeof decisao>[0], porMes: number | null = 3000) => {
      const c = cenaDoToque(decisao(extra), porMes, HOJE)
      return [t(c.sub), t(c.fala), c.leg]
    }
    expect(cena({})).toEqual(['compra R$ 3.000 por mês', '“A entrega atrasou.”', 'Paula, ontem'])
    expect(cena({ dados: { nota: 4, compras: { atual: 400, anterior: 1000 } } })).toEqual(['compra R$ 3.000 por mês', 'Deu nota 4 e não escreveu nada.', 'Paula. E está pedindo menos.'])
    expect(cena({ tipo: 'retorno_concluido' })[2]).toBe('Paula, ontem. Já resolvemos, falta contar.')
    expect(cena({ tipo: 'queda_compras', dados: { sinal: 'parou', dias: 32, intervalo: 10 } })).toEqual(['comprava R$ 3.000 por mês', 'Está há 32 dias sem comprar. Antes, comprava a cada 10.', ''])
    expect(cena({ tipo: 'queda_compras', dados: { sinal: 'caiu', normal: 6000, atual: 2400 } }, null)).toEqual(['comprava R$ 6.000 por mês', 'Nos últimos 30 dias, comprou R$ 2.400. Menos da metade.', ''])
    expect(cena({ tipo: 'queda_compras', dados: { sinal: 'caiu', normal: 6000, atual: 3600 } })[1]).toBe('Nos últimos 30 dias, comprou R$ 3.600. 40% a menos.')
    expect(cena({ tipo: 'queda_compras', dados: { sinal: 'caiu', normal: 6000, atual: 0 } })[1]).toBe('Nos últimos 30 dias, não comprou nada.')
  })
  it('fala comprida é cortada na palavra', () => {
    expect(cortar('“Curta.”')).toBeNull()
    const longa = cortar(`“${'palavra '.repeat(80)}”`)!
    expect(longa.length).toBeLessThan(330)
    expect(longa.endsWith('palavra…”')).toBe(true)
  })
  it('um cliente que não pede toque: o que se sabe dele', () => {
    const h = (c: Partial<ClienteRitmo>, extra: Partial<HistoriaCliente> = {}): HistoriaCliente => ({
      hoje: HOJE, dias: 180, cliente: cliente(c), empresa: { id: 1, ativa: true, perdida_em: null, cliente_desde: '2024-03-01', motivo_perda: null }, historia: [], decisao: null, marcado: null, prontos: [], pesquisa_em: null, contatos: [], equipe: [], ...extra,
    })
    const fala = (x: HistoriaCliente) => cenaDoCliente(x).fala
    expect(fala(h({ proxima: 2 }))).toBe('Deve comprar de novo na quinta.')
    expect(fala(h({ respostas: [[3, 4, 'nps']] }))).toBe('Ainda está triste, mas deve comprar de novo no sábado.')
    expect(fala(h({ situacao: 'parou', proxima: null, compras: [[40, 900]] }))).toBe('Está há 40 dias sem comprar. Antes, comprava a cada 10.')
    expect(fala(h({ toques: [0] }))).toBe('O toque de hoje já foi dado.')
    expect(fala(h({ marcado: 0 }, { marcado: decisao({ situacao: 'aceita', executar_em: '2026-12-22T12:00:00Z' }) }))).toBe('O toque está dado. Agora é com Paula.')
    expect(fala(h({ marcado: 1 }, { marcado: decisao({ situacao: 'aceita', executar_em: '2026-12-23T12:00:00Z' }) }))).toBe('O toque está marcado para amanhã.')
    expect(fala(h({ compras: [], passo: null, proxima: null, situacao: 'sem_compras', respostas: [[3, 9, 'nps']] }))).toBe('Falou com a gente no sábado.')
    const perdido = cenaDoCliente(h({}, { empresa: { id: 1, ativa: false, perdida_em: '2026-11-01', cliente_desde: null, motivo_perda: 'Preço' } }))
    expect([perdido.fala, perdido.leg]).toEqual(['Não é mais cliente.', 'Desde 1º de novembro. Motivo: preço.'])
  })
  it('os seis meses em barras: as fracas, as que faltaram e a próxima', () => {
    const linha = (dias: number[], valor = 1000) => dias.map((d) => [d, valor] as [number, number])
    const firme = seisMeses(cliente({ compras: linha([4, 14, 24, 34, 44, 54, 64]), proxima: 6 }), HOJE)!
    expect([firme.resumo, firme.de, firme.ate]).toEqual(['Compra a cada 10 dias, sem falhar.', 'outubro', 'próxima na segunda'])
    expect(firme.barras.map((b) => b.tipo).join()).toBe('compra,compra,compra,compra,compra,compra,compra,vem')
    const caiu = seisMeses(cliente({ situacao: 'caiu', por_mes: 3000, proxima: null, compras: [...linha([4, 14, 24], 400), ...linha([34, 44, 54, 64, 74])] }), HOJE)!
    expect(caiu.barras.filter((b) => b.tipo === 'fraca')).toHaveLength(3)
    expect(caiu.resumo).toBe('Compra a cada 10 dias. Nos últimos 30 dias, pediu metade.')
    const parou = seisMeses(cliente({ situacao: 'parou', proxima: null, compras: linha([32, 42, 52]) }), HOJE)!
    expect([parou.resumo, parou.ate, parou.barras.filter((b) => b.tipo === 'vem').length]).toEqual(['Comprava a cada 10 dias. Já faltaram três compras.', 'nenhuma desde novembro', 3])
    // quem compra todo dia: uma barra por semana
    const diario = seisMeses(cliente({ passo: 1, proxima: 1, compras: linha(Array.from({ length: 170 }, (_, i) => i)) }), HOJE)!
    expect(diario.barras.length).toBeLessThan(28)
    expect(seisMeses(cliente({ compras: [] }), HOJE)).toBeNull()
  })
  it('embaixo de cada carinha, como ele está', () => {
    const c = (extra: Partial<ClienteNaLista>): ClienteNaLista => ({ id: 1, nome: 'X', situacao: 'no_ritmo', passo: 10, proxima: 1, por_mes: 100, marcado: null, nota: null, atual: true, contato: null, pede: null, ...extra })
    const diz = (extra: Partial<ClienteNaLista>) => comoEsta(c(extra), HOJE)
    expect(diz({})).toBe('volta amanhã')
    expect(diz({ proxima: 3 })).toBe('volta sexta')
    expect(diz({ nota: [1, 4, 'nps'], pede: { tipo: 'retorno_detrator', sinal: null, dias: null } })).toBe('reclamou ontem')
    expect(diz({ pede: { tipo: 'retorno_concluido', sinal: null, dias: null } })).toBe('resolvemos, falta contar')
    expect(diz({ pede: { tipo: 'queda_compras', sinal: 'parou', dias: 32 } })).toBe('parou há 32 dias')
    expect(diz({ pede: { tipo: 'queda_compras', sinal: 'caiu', dias: 3 } })).toBe('está pedindo menos')
    expect(diz({ nota: [10, 3, 'nps'] })).toBe('ainda triste')
    expect(diz({ marcado: 0 })).toBe('toque dado hoje')
    expect(diz({ atual: false })).toBe('não é mais cliente')
  })
  it('como estão os que não pedem um toque', () => {
    const carteira = (extra: Partial<CarteiraRitmo>) => ({ total: 20, situacoes: { no_ritmo: 20 }, tristes: { total: 0, nome: null }, clientes: [], ...extra }) as unknown as CarteiraRitmo
    const fila = new Set([1, 2, 3, 4])
    expect(dosOutros(carteira({}), fila)).toBe('Os outros 16 estão bem.')
    expect(dosOutros(carteira({ tristes: { total: 1, nome: 'Padaria Sol' } }), fila)).toBe('Dos outros 16, só Padaria Sol ainda está triste.')
    // quem está na fila não conta de novo
    expect(dosOutros(carteira({ situacoes: { parou: 3 }, clientes: [cliente({ id: 1, situacao: 'parou' })], tristes: { total: 2, nome: 'X' } }), fila)).toBe('Dos outros 16, dois estão comprando menos e dois ainda estão tristes.')
    expect(dosOutros(carteira({ total: 5 }), fila)).toBe('O outro está bem.')
    expect(dosOutros(carteira({ total: 4 }), fila)).toBe('')
    // sem saber das compras, ninguém é dado como bem
    expect(dosOutros(carteira({ motivo: 'sem_notas' }), fila)).toBe('E mais 16 clientes.')
    expect(dosOutros(carteira({ motivo: 'sem_notas', total: 5 }), fila)).toBe('E mais um cliente.')
    expect(dosOutros(carteira({ motivo: 'sem_notas', tristes: { total: 1, nome: 'Padaria Sol' } }), fila)).toBe('Dos outros 16, só Padaria Sol ainda está triste.')
    // sem ninguém na fila, a conta é de todos
    expect(dosOutros(carteira({}), new Set(), true)).toBe('Os 20 clientes estão bem.')
    expect(dosOutros(carteira({ situacoes: { caiu: 2 } }), new Set(), true)).toBe('Dos 20 clientes, dois estão comprando menos.')
  })
  it('o que aconteceu depois do toque', () => {
    const rita = { nome: 'Rita', eu: false }
    const eu = { nome: '', eu: true }
    expect(recado(decisao({ situacao: 'aceita', executar_em: '2026-12-22T13:00:20Z' }), rita, HOJE)).toBe('Rita já vai falar com Paula.')
    expect(recado(decisao({ situacao: 'aceita', executar_em: '2026-12-28T12:00:00Z' }), rita, HOJE)).toBe('Marcado: Rita fala com Paula na segunda.')
    expect(recado(decisao({ situacao: 'aceita', canal: 'email', executar_em: '2026-12-23T12:00:00Z' }), rita, HOJE)).toBe('Marcado: o e-mail para Paula sai amanhã.')
    expect(recado(decisao({ situacao: 'executada', canal: 'email' }), rita, HOJE)).toBe('O e-mail para Paula já vai sair.')
    expect(recado(decisao({ situacao: 'falhou', erro: 'O contato saiu da lista.' }), rita, HOJE)).toBe('Não saiu. O contato saiu da lista.')
    expect(recado(decisao({ situacao: 'recusada' }), rita, HOJE)).toBe('Certo, Atacado Norte não precisa.')
    expect(paraAbrir(decisao({ situacao: 'aceita', canal: 'ligacao', executar_em: '2026-12-22T13:00:20Z' }), eu, HOJE)).toEqual({ para: 'tel:+5511988887777', rotulo: '(11) 98888-7777' })
    expect(paraAbrir(decisao({ situacao: 'aceita', executar_em: '2026-12-22T13:00:20Z' }), rita, HOJE)).toBeNull()
  })
})

describe('o que falta para o Toqqi trabalhar', () => {
  const quem = (admin: boolean, ...pode: string[]) => ({ admin, pode: (p: string) => pode.includes(p) })
  const c = (pesquisa: Partial<NonNullable<CarteiraRitmo['pesquisa']>> | null, extra: Partial<CarteiraRitmo> = {}) =>
    ({ hoje: HOJE, total: 14, motivo: 'sem_notas', notas_ate: null, pesquisa: pesquisa && { estado: 'desligado', mandada: false, respondida: false, ...pesquisa }, ...extra }) as unknown as CarteiraRitmo
  const oque = (x: CarteiraRitmo | null, q = quem(true), pausado = false) => {
    const f = oQueFalta(x, pausado, q)
    return f && [f.titulo, f.passo?.para]
  }
  it('sem clientes, sem perguntar, à espera da primeira resposta e em pausa', () => {
    expect(oque(c({}, { total: 0 }))).toEqual(['Ainda não conheço os seus clientes.', '/comecar'])
    expect(oque(c({}, { total: 0 }), quem(false))).toEqual(['Ainda não conheço os seus clientes.', undefined])
    expect(oque(c({}))).toEqual(['Falta perguntar aos seus clientes.', '/comecar?passo=2'])
    expect(oque(c({}), quem(false))).toEqual(['Falta perguntar aos seus clientes.', undefined])
    expect(oque(c({ estado: 'manual' }), quem(false, 'envios.disparar'))).toEqual(['Falta perguntar aos seus clientes.', '/envios'])
    expect(oque(c({ estado: 'parado' }))).toEqual(['Falta perguntar aos seus clientes.', '/pesquisa'])
    expect(oque(c({ estado: 'ligado' }))).toEqual(['A pesquisa está no ar.', undefined])
    expect(oque(c({ estado: 'desligado', mandada: true }))).toEqual(['Já perguntei. Agora é com eles.', undefined])
    expect(oque(c({ estado: 'ligado' }), quem(false, 'decisoes.aceitar'), true)).toEqual(['Os toques estão em pausa.', '/configuracoes/decisoes'])
  })
  it('com respostas ou com as compras, não falta nada', () => {
    expect(oque(c({ respondida: true }))).toBeNull()
    expect(oque(c({}, { motivo: null }))).toBeNull()
    expect(oque(c(null))).toBeNull()
    expect(oque(null)).toBeNull()
  })
  it('o que não está andando é dito embaixo da turma', () => {
    const diz = (x: CarteiraRitmo, admin = true) => avisos(x, quem(admin)).map((a) => [a.texto, a.passo?.para])
    expect(diz(c({ estado: 'ligado', respondida: true }))).toEqual([])
    expect(diz(c({ respondida: true }, { motivo: 'notas_paradas', notas_ate: '2026-12-10' }))).toEqual([['A última nota fiscal que li é de 10 de dezembro.', '/integracoes'], ['A pesquisa está desligada.', '/comecar?passo=2']])
    expect(diz(c({ respondida: true }), false)).toEqual([['A pesquisa está desligada.', undefined]])
    expect(diz(c({ estado: 'parado' }))).toEqual([['As pesquisas estão paradas.', '/pesquisa']])
    expect(diz(c({ estado: 'ligado' }, { motivo: 'queda_geral' }))[0]![0]).toContain('não aponto ninguém')
  })
})

describe('a conversa com o cliente', () => {
  const h = {
    hoje: HOJE, historia: [
      { tipo: 'resposta', id: 9, dia: 1, quem: 'Marcos Teles', nota: 4, tipo_nota: 'nps', grupo: 'detrator', texto: 'Atrasou.' },
      { tipo: 'toque', id: 8, dia: 30, quem: 'Carla Mendonça', com: 'Marcos Teles', canal: 'whatsapp', texto: 'Oi', resolucao: null, voltou: true, voltou_em: 1 },
      { tipo: 'toque', id: 7, dia: 73, quem: 'Carla Mendonça', com: 'Marcos Teles', canal: 'whatsapp', texto: 'Oi', resolucao: 'Entrega fixa às terças.', voltou: null, voltou_em: null },
      { tipo: 'resolvido', id: 6, dia: 90, quem: 'Ana', texto: 'Trocamos as caixas' },
      { tipo: 'resposta', id: 5, dia: 100, quem: null, nota: 10, tipo_nota: 'nps', grupo: 'promotor', texto: null },
      { tipo: 'perdida', id: 4, dia: 160, texto: 'Preço' },
    ],
  } as unknown as HistoriaCliente
  it('o que ele disse de um lado, o que fizemos do outro', () => {
    expect(conversa(h).map((f) => [f.lado, f.texto, f.leg])).toEqual([
      ['dele', 'Atrasou.', 'Marcos, ontem'],
      ['nosso', 'Carla falou com Marcos, pelo WhatsApp.', 'Em 22 de novembro. Voltou a comprar 1 dia depois.'],
      ['nosso', 'Entrega fixa às terças.', 'Carla, em 10 de outubro.'],
      ['nosso', 'Trocamos as caixas.', 'Ana resolveu em 23 de setembro'],
      ['dele', 'Deu nota 10 e não escreveu nada.', 'Sem nome, em 13 de setembro'],
      ['meio', 'Deixou de ser cliente em 15 de julho.', 'Preço.'],
    ])
  })
  it('a resposta que já aparece em cima, como motivo do toque, não se repete', () => {
    expect(conversa(h, 9).map((f) => f.chave)).not.toContain('resposta9')
  })
})

describe('os lugares do menu', () => {
  const pode = (...lista: string[]) => (p: string) => lista.includes(p)
  it('cada um vê os seus; sem a tela simples, o lugar abre na primeira página que pode', () => {
    expect(lugaresDe(() => true).map((l) => l.nome)).toEqual(['Hoje', 'Clientes', 'Respostas', 'Pesquisas', 'Resultado'])
    expect(lugaresDe(pode('painel.ver')).map((l) => [l.nome, l.para])).toEqual([['Hoje', '/inicio'], ['Respostas', '/painel']])
    expect(paginasDe(LUGARES[2]!, pode('relatorios.ver')).map((p) => p.rotulo)).toEqual(['Relatórios'])
  })
  it('as páginas de sempre ficam dentro de um deles; as configurações, em nenhum', () => {
    const onde = (c: string) => lugarDe(c)?.id ?? null
    expect(['/inicio', '/decisoes', '/contatos/12', '/crescimento/indicacoes', '/relatorios/temas', '/formularios/3', '/voltaram', '/resultado', '/configuracoes/empresa'].map(onde)).toEqual([
      'hoje', 'hoje', 'clientes', 'clientes', 'respostas', 'pesquisas', 'resultado', 'resultado', null,
    ])
  })
})
