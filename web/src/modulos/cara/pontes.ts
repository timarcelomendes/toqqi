// Se alguém sair (docs/api-ritmo.md §8): o que a tela diz de cada pessoa e a mensagem com que outra se apresenta. É sobre o
// que fica descoberto, nunca sobre o trabalho de quem cuida.
import type { CanalDecisao, PessoaDaPonte } from '@/api'
import { primeiroNome } from '@/modulos/decisoes/logica'
import { maiuscula, mil, porExtenso } from './frases'

/** "R$ 65 mil por mês só conhecem Carla." Sem compras lidas, em clientes. */
export function soConhecem(p: Pick<PessoaDaPonte, 'so'>, quem: string): string {
  if (p.so.por_mes > 0) return `${mil(p.so.por_mes)} por mês só conhecem ${quem}`
  return `${p.so.clientes === 1 ? 'Um cliente só conhece' : `${maiuscula(porExtenso(p.so.clientes))} clientes só conhecem`} ${quem}`
}
export function dosClientes(p: Pick<PessoaDaPonte, 'so' | 'total'>): string {
  const { clientes } = p.so
  const n = porExtenso(clientes)
  if (clientes === p.total.clientes) return clientes === 1 ? 'O único cliente que atende.' : `Todos os ${n} clientes que atende.`
  return `${maiuscula(n)} dos ${porExtenso(p.total.clientes)} clientes que atende.`
}

/** A apresentação, no nome de quem se apresenta. */
export function apresentacao(canal: CanalDecisao, o: { cliente: string; quem: string; conta: string; com: string }): string {
  const cliente = primeiroNome(o.cliente)
  const quem = primeiroNome(o.quem)
  const com = primeiroNome(o.com)
  if (canal === 'ligacao') {
    return `${cliente}, tudo bem? Aqui é ${quem}, da ${o.conta}. Trabalho com ${com} e também vou cuidar de vocês. Liguei para me apresentar e deixar o meu contato. Precisa de alguma coisa hoje?`
  }
  const texto = `Trabalho com ${com} e também vou cuidar de vocês. Quando precisar de alguma coisa, pode falar comigo por aqui.`
  return canal === 'email' ? `Olá, ${cliente}!\n\nAqui é ${quem}, da ${o.conta}. ${texto}\n\n${quem}, ${o.conta}` : `Olá, ${cliente}! Aqui é ${quem}, da ${o.conta}. ${texto}`
}
export const ASSUNTO_APRESENTACAO = 'Muito prazer'
