import type { RegrasSenha } from '@/api/tipos'

export const REGRAS_PADRAO: RegrasSenha = { minimo: 8, maximo: 70, exige: ['incomum'] }

/**
 * 20/12/2026: a mesma lista da API (api/toqqi/core/security.py, SENHAS_COMUNS). No lugar de maiúscula, número e símbolo,
 * a senha só não pode ser uma das muito usadas, um caractere repetido ou uma sequência simples.
 */
const SENHAS_COMUNS = new Set([
  '12345678', '123456789', '1234567890', '87654321', '11111111', '00000000', '12341234', '11223344',
  'password', 'password1', 'password123', 'passw0rd', 'qwerty123', 'qwertyui', 'qwerty12', 'asdfghjk', 'zxcvbnm1',
  'iloveyou', 'abc12345', 'abcd1234', '1q2w3e4r', '1q2w3e4r5t', 'q1w2e3r4', 'aa123456', 'a1b2c3d4', 'admin123',
  'administrador', 'senha123', 'senha1234', 'senha12345', 'minhasenha', 'mudar123', 'trocar123', 'teste123',
  'toqqi123', 'brasil123', 'flamengo', 'corinthians', 'palmeiras', '123mudar', 'senhasenha', 'welcome1',
])
const SEQUENCIAS = ['0123456789', 'abcdefghijklmnopqrstuvwxyz', 'qwertyuiop', 'asdfghjkl']

export function senhaComum(senha: string): boolean {
  const s = senha.trim().toLowerCase()
  if (!s) return false
  if (SENHAS_COMUNS.has(s) || new Set(s).size <= 2) return true
  return SEQUENCIAS.some((q) => q.includes(s) || [...q].reverse().join('').includes(s))
}

export interface ItemRegra {
  chave: string
  rotulo: string
  ok: boolean
}

const TESTES: Record<string, { rotulo: string; teste: (s: string) => boolean }> = {
  maiuscula: { rotulo: 'Uma letra maiúscula', teste: (s) => /\p{Lu}/u.test(s) },
  minuscula: { rotulo: 'Uma letra minúscula', teste: (s) => /\p{Ll}/u.test(s) },
  numero: { rotulo: 'Um número', teste: (s) => /\p{Nd}/u.test(s) },
  simbolo: { rotulo: 'Um símbolo (ex.: ! @ # $ %)', teste: (s) => /[^\p{L}\p{Nd}\s]/u.test(s) },
  letra: { rotulo: 'Uma letra', teste: (s) => /\p{L}/u.test(s) },
  incomum: { rotulo: 'Não ser uma senha muito usada (ex.: 12345678)', teste: (s) => !!s && !senhaComum(s) },
}

/** Lista cada regra com o estado atual (cumprida ou não). Regras desconhecidas são ignoradas. */
export function verificarSenha(senha: string, regras: RegrasSenha = REGRAS_PADRAO): ItemRegra[] {
  const itens: ItemRegra[] = [
    { chave: 'minimo', rotulo: `Pelo menos ${regras.minimo} caracteres`, ok: senha.length >= regras.minimo },
  ]
  for (const chave of regras.exige) {
    const t = TESTES[chave]
    if (t) itens.push({ chave, rotulo: t.rotulo, ok: t.teste(senha) })
  }
  if (senha.length > regras.maximo) {
    itens.push({ chave: 'maximo', rotulo: `No máximo ${regras.maximo} caracteres`, ok: false })
  }
  return itens
}

export function senhaValida(senha: string, regras: RegrasSenha = REGRAS_PADRAO): boolean {
  return verificarSenha(senha, regras).every((i) => i.ok)
}

function sortear(conjunto: string): string {
  const n = new Uint32Array(1)
  crypto.getRandomValues(n)
  return conjunto[n[0]! % conjunto.length]!
}

/** Gera uma senha forte que cumpre as regras (sem caracteres confusos como O/0, l/1). */
export function gerarSenhaForte(regras: RegrasSenha = REGRAS_PADRAO, tamanho = 14): string {
  const mai = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
  const min = 'abcdefghijkmnpqrstuvwxyz'
  const num = '23456789'
  const sim = '!@#$%&*?-_+='
  const todos = mai + min + num + sim
  const alvo = Math.min(Math.max(tamanho, regras.minimo), regras.maximo)
  const chars = [sortear(mai), sortear(min), sortear(num), sortear(sim)]
  while (chars.length < alvo) chars.push(sortear(todos))
  // Embaralha (Fisher–Yates)
  for (let i = chars.length - 1; i > 0; i--) {
    const n = new Uint32Array(1)
    crypto.getRandomValues(n)
    const j = n[0]! % (i + 1)
    ;[chars[i], chars[j]] = [chars[j]!, chars[i]!]
  }
  return chars.join('')
}
