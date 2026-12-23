// O visual novo, sem componente: onde cada bolinha fica, o que faltou, a boca de cada nota e as frases.
import { describe, expect, it } from 'vitest'
import type { ClienteRitmo, HistoriaCliente } from '@/api'
import { eventos } from '@/modulos/ritmo/historia'
import { boca, css, faltas, marcas, notaDeZeroADez, proximas, tamanho, tempo } from '@/modulos/ritmo/tempo'
import {
  comoFicou, costume, daquiA, descreverLinha, diaPorExtenso, diasAtras, letraDoTitulo, mesesNaLinha, oQueAcontece, porque, proposta, quemE, recado, sinal, tituloDeHoje, tituloDoCliente,
} from '@/modulos/ritmo/frases'
import { cliente, decisao } from './ritmoDados'

const t = (s: string) => s.replace(/\u00a0/g, ' ')
const HOJE = '2026-12-22' // uma terça

describe('o tempo na tela', () => {
  it('o passado chega à costura e o futuro sai dela, na mesma escala', () => {
    const x = tempo(60, 120, 284, 76)
    expect(x(120)).toEqual([0, 284])
    expect(x(0)).toEqual([60, -76])
    expect(x(-0.0001)[1]).toBeCloseTo(76, 1)
    const larga = ([a, b]: [number, number]) => a * 14.4 + b
    // um dia vale o mesmo dos dois lados
    expect(larga(x(-20)) - larga(x(-10))).toBeCloseTo(larga(x(10)) - larga(x(20)), 5)
    expect(css([60, -76], 30)).toBe('calc(60.000cqw + -91.0px)')
  })
  it('quem parou tem um anel em cada dia em que costumava comprar', () => {
    expect(faltas(cliente({ situacao: 'parou', compras: [[32, 1000], [42, 1000]] })).map((f) => f.dia)).toEqual([22, 12, 2])
    // de quem compra todo dia, só os que cabem
    expect(faltas(cliente({ situacao: 'parou', passo: 1, compras: [[10, 1000], [11, 1000]] }), 4).map((f) => f.dia)).toEqual([6, 2])
  })
  it('um silêncio no meio da linha deixa dois avisos, e quem está no ritmo não tem nenhum', () => {
    expect(faltas(cliente({ compras: [[5, 1], [60, 1], [70, 1]] }))).toEqual([{ dia: 50, agora: false }, { dia: 40, agora: false }])
    expect(faltas(cliente())).toEqual([])
  })
  it('as próximas compras seguem o costume; sem previsão, nenhuma', () => {
    expect(proximas(cliente())).toEqual([-4, -14, -24, -34])
    expect(proximas(cliente({ proxima: null }))).toEqual([])
  })
  it('a área da bolinha é o valor', () => {
    expect(tamanho(400, 400, 20)).toBe(20)
    expect(tamanho(100, 400, 20)).toBe(10)
    expect(tamanho(1, 400, 20)).toBe(4)
  })
  it('junta compras, o que veio menor, toques, respostas e o que vem', () => {
    const c = cliente({ situacao: 'caiu', compras: [[3, 400], [13, 1000], [130, 900]], toques: [40], respostas: [[3, 4, 'nps']], marcado: 0 })
    const o = { alcance: 120, maior: 1000, cheia: 25, pxPorDia: 4.2, detalhes: true, futuro: true, bocas: 24 }
    const m = marcas(c, o)
    expect(m.map((x) => x.tipo)).toEqual(expect.arrayContaining(['menor', 'compra', 'proxima', 'toque', 'resposta']))
    expect(m.filter((x) => x.tipo === 'menor').map((x) => x.dia)).toEqual([3])
    expect(m.find((x) => x.chave === 'c130')!.op).toBe(0) // existe, apagada, para aparecer ao abrir o cliente
    expect(m.find((x) => x.chave === 'marcado')!.dia).toBe(-0)
    // na lista comprida, só as compras e os toques
    expect(new Set(marcas(c, { ...o, detalhes: false, futuro: false, bocas: undefined }).map((x) => x.tipo))).toEqual(new Set(['compra', 'toque']))
    // sem notas fiscais, a linha é o que ele disse
    expect(marcas(cliente({ compras: [], proxima: null, respostas: [[9, 2, 'nps']] }), { ...o, detalhes: false, bocas: undefined }).map((x) => x.tipo)).toEqual(['resposta'])
  })
  it('a boca sorri com nota boa e entorta com nota ruim', () => {
    const meio = (d: string) => Number(/Q0 (-?[\d.]+)/.exec(d)![1])
    expect(meio(boca(10, 40))).toBeGreaterThan(5)
    expect(meio(boca(2, 40))).toBeLessThan(-5)
    expect(notaDeZeroADez(1, 'csat')).toBe(0)
    expect(notaDeZeroADez(5, 'csat')).toBe(10)
    expect(notaDeZeroADez(7, 'nps')).toBe(7)
  })
})

describe('as frases', () => {
  it('datas de quem fala, não de sistema', () => {
    expect([0, 1, -1, 4, 21, -10].map((d) => diaPorExtenso(HOJE, d))).toEqual(['hoje', 'ontem', 'amanhã', '18 de dezembro', '1º de dezembro', '1º de janeiro'])
    expect([1, 2, 5, 9].map((d) => daquiA(HOJE, d))).toEqual(['amanhã', 'na quinta', 'no domingo', 'em 9 dias'])
    // 23h de 20/12 em Brasília já é 21/12 em UTC: vale o dia de Brasília
    expect(diasAtras(HOJE, '2026-12-21T02:00:00Z')).toBe(2)
    expect(diasAtras(HOJE, '2026-12-30')).toBe(-8)
  })
  it('o costume de cada um', () => {
    expect([1, 7, 10, 15, 30, null].map(costume)).toEqual(['todo dia', 'toda semana', 'a cada 10 dias', 'a cada duas semanas', 'todo mês', ''])
    expect(quemE(cliente()).map(t)).toEqual(['R$ 3.000 por mês', 'compra a cada 10 dias'])
    expect(quemE(cliente({ passo: null, por_mes: null }))).toEqual(['Mercados'])
  })
  it('os meses não encostam na costura', () => {
    expect(mesesNaLinha(HOJE, 120, 45).map((m) => m.nome)).toEqual(['setembro', 'outubro', 'novembro', 'dezembro', 'janeiro', 'fevereiro'])
    expect(mesesNaLinha('2026-12-05', 120, 45).map((m) => m.nome)).not.toContain('dezembro')
  })
  it('o sinal que ele deu e o que o Toqqi propõe', () => {
    const parou = decisao({ tipo: 'queda_compras', dados: { sinal: 'parou', dias: 32, intervalo: 10, ultima_em: '2026-11-20', normal: 6400, atual: 0 } })
    const caiu = decisao({ tipo: 'queda_compras', dados: { sinal: 'caiu', dias: 3, intervalo: 7, ultima_em: '2026-12-19', normal: 6000, atual: 2400 } })
    const feito = decisao({ tipo: 'retorno_concluido' })
    expect([decisao(), parou, caiu, feito].map(sinal)).toEqual(['deu nota 4', 'parou há 32 dias', 'compra 60% menos', 'reclamou, já resolvemos'])
    expect([decisao(), parou, caiu, feito, decisao({ responsavel: null })].map(proposta)).toEqual([
      'Rita fala com Paula', 'Rita procura Paula', 'Rita pergunta a Paula o que mudou', 'Contar a Paula que está resolvido', 'Falar com Paula',
    ])
    expect(sinal(decisao({ dados: { nota: 4, compras: { atual: 400, anterior: 1000 } } }))).toBe('deu nota 4 e compra 60% menos')
    expect({ ...porque(decisao(), HOJE), quem: t(porque(decisao(), HOJE).quem) }).toEqual({ texto: '“A entrega atrasou.”', quem: 'Paula Lima, ontem, nota 4', nota: 4 })
    expect(porque(parou, HOJE)).toEqual({ texto: 'Comprava a cada 10 dias. Está há 32 dias sem comprar.', quem: 'Última compra em 20 de novembro', nota: null })
    expect(t(porque(caiu, HOJE).texto)).toBe('Nos últimos 30 dias comprou R$ 2.400. O normal é R$ 6.000.')
    expect(porque(decisao({ dados: { nota: 1, tipo_nota: 'csat', data_resposta: '2026-12-22T12:00:00Z' } }), HOJE).nota).toBe(0)
  })
  it('o título de hoje, do primeiro sinal ao fim do dia', () => {
    const v = { fila: 0, valor: 0, dados: 0, adiados: 0, calmos: 16, semNada: false }
    const partes = (x: ReturnType<typeof tituloDeHoje>) => [x.antes, x.depois, t(x.fato)]
    expect(partes(tituloDeHoje({ ...v, fila: 4, valor: 48_400 }))).toEqual(['Quatro clientes deram sinal', 'e pedem um toque.', 'Juntos, compram R$ 48 mil por mês.'])
    expect(partes(tituloDeHoje({ ...v, fila: 1, valor: 4800 }))).toEqual(['Um cliente deu sinal', 'e pede um toque.', 'Compra R$ 4.800 por mês.'])
    expect(partes(tituloDeHoje({ ...v, dados: 2, adiados: 1 }))).toEqual(['Dois toques dados.', 'Por hoje é isso.', 'Um ficou para amanhã.'])
    expect(partes(tituloDeHoje(v))).toEqual(['Tudo em dia.', 'Ninguém pede um toque.', '16 clientes no ritmo.'])
    expect(tituloDeHoje({ ...v, semNada: true }).antes).toBe('Ainda não conheço')
    expect(tituloDeHoje({ ...v, fila: 14 }).antes).toBe('14 clientes deram sinal')
  })
  it('o título do cliente diz o que vem', () => {
    const h = (c: Partial<ClienteRitmo>, extra: Partial<HistoriaCliente> = {}): HistoriaCliente => ({
      hoje: HOJE, dias: 180, cliente: cliente(c), empresa: { id: 1, ativa: true, perdida_em: null, cliente_desde: '2024-03-01', motivo_perda: null }, historia: [], decisao: null, marcado: null, prontos: [], pesquisa_em: null, contatos: [], equipe: [], ...extra,
    })
    const depois = (x: HistoriaCliente) => tituloDoCliente(x).depois
    expect(depois(h({}, { decisao: decisao() }))).toBe('espera um toque.')
    expect(depois(h({ proxima: 2 }))).toBe('volta na quinta.')
    expect(depois(h({ situacao: 'parou', proxima: null }))).toBe('parou de comprar.')
    expect(depois(h({ toques: [0] }))).toBe('já teve seu toque.')
    expect(depois(h({ marcado: 1 }, { marcado: decisao({ situacao: 'aceita', executar_em: '2026-12-23T12:00:00Z' }) }))).toBe('tem toque amanhã.')
    expect(depois(h({ compras: [], passo: null, proxima: null, situacao: 'sem_compras', respostas: [[3, 9, 'nps']] }))).toBe('falou há 3 dias.')
    expect(depois(h({}, { empresa: { id: 1, ativa: false, perdida_em: '2026-11-01', cliente_desde: null, motivo_perda: 'Preço' } }))).toBe('não é mais cliente.')
    expect(t(tituloDoCliente(h({})).fato)).toBe('Compra a cada 10 dias, R$ 3.000 por mês.')
    expect(tituloDoCliente(h({ passo: null, por_mes: null })).fato).toBe('Cliente desde 2024.')
  })
  it('o que acontece antes de dar e o que aconteceu depois', () => {
    const rita = { nome: 'Rita', eu: false }
    const eu = { nome: '', eu: true }
    expect(oQueAcontece(decisao(), 'whatsapp', rita)).toBe('Rita recebe a mensagem pronta e manda do próprio WhatsApp.')
    expect(oQueAcontece(decisao(), 'whatsapp', eu)).toBe('A conversa abre no seu WhatsApp, com a mensagem pronta.')
    expect(recado(decisao({ situacao: 'aceita', executar_em: '2026-12-22T13:00:20Z' }), rita, HOJE)).toBe('Rita já vai falar com Paula.')
    expect(recado(decisao({ situacao: 'aceita', executar_em: '2026-12-28T12:00:00Z' }), rita, HOJE)).toBe('Marcado: Rita fala com Paula na segunda.')
    expect(recado(decisao({ situacao: 'executada', canal: 'email' }), rita, HOJE)).toBe('O e-mail para Paula já vai sair.')
    expect(recado(decisao({ situacao: 'falhou', erro: 'O contato saiu da lista.' }), rita, HOJE)).toBe('Não saiu: O contato saiu da lista.')
    expect(comoFicou(decisao({ situacao: 'aceita', executar_em: '2026-12-23T12:00:00Z' }), HOJE, false)).toBe('Rita, amanhã, por WhatsApp')
    expect(comoFicou(decisao({ situacao: 'recusada', motivo_recusa: 'eu_mesmo' }), HOJE, false)).toBe('Não precisa: eu mesmo cuido')
  })
  it('o título comprido encolhe para caber no seu lado', () => {
    const n = (s: string) => Number(/\/ ([\d.]+)\)/.exec(s)![1])
    expect(n(letraDoTitulo('Distribuidora de Alimentos Santa Terezinha', 'volta amanhã.', 60))).toBeGreaterThan(n(letraDoTitulo('Padaria Sol', 'volta amanhã.', 60)))
  })
  it('a linha também se lê em voz alta', () => {
    expect(descreverLinha(cliente(), HOJE)).toBe('Compra a cada 10 dias, última compra em 16 de dezembro, deve comprar no sábado.')
  })
})

describe('a história do cliente', () => {
  it('conta o que ele disse, o toque e se voltou', () => {
    const h = {
      hoje: HOJE, historia: [
        { tipo: 'resposta', id: 9, dia: 1, quem: 'Marcos Teles', nota: 4, tipo_nota: 'nps', grupo: 'detrator', texto: 'Atrasou.' },
        { tipo: 'toque', id: 8, dia: 30, quem: 'Carla Mendonça', com: 'Marcos Teles', canal: 'whatsapp', texto: 'Oi', resolucao: null, voltou: true, voltou_em: 1 },
        { tipo: 'toque', id: 7, dia: 73, quem: 'Carla Mendonça', com: 'Marcos Teles', canal: 'whatsapp', texto: 'Oi', resolucao: 'Entrega fixa às terças.', voltou: null, voltou_em: null },
        { tipo: 'resolvido', id: 6, dia: 90, quem: 'Ana', texto: 'Trocamos as caixas.' },
        { tipo: 'resposta', id: 5, dia: 100, quem: null, nota: 10, tipo_nota: 'nps', grupo: 'promotor', texto: null },
        { tipo: 'perdida', id: 4, dia: 200, texto: 'Preço' },
      ],
    } as unknown as HistoriaCliente
    expect(eventos(h).map((e) => [t(e.texto), t(e.quem), e.toque])).toEqual([
      ['“Atrasou.”', 'Marcos Teles, ontem, nota 4', false],
      ['Carla deu um toque em Marcos, por WhatsApp. Voltou a comprar em 1 dia.', 'Toque de 22 de novembro', true],
      ['Entrega fixa às terças.', 'Toque de 10 de outubro', true],
      ['Trocamos as caixas.', 'Resolvido em 23 de setembro', true],
      ['Deu nota 10 e não escreveu nada.', 'Sem nome, 13 de setembro, nota 10', false],
      ['Deixou de ser cliente: preço.', '5 de junho', false],
    ])
  })
})
