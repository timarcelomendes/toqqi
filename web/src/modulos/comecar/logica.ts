// 0038: "Começar" (/comecar), sem componente: de onde vêm os clientes, a frase do que já foi lido e a volta de quem saiu
// para autorizar o Bling (ou para importar a planilha) no meio do caminho.
import type { AchadosToqqi, conectoresApi } from '@/api'
import { formatarNumero, plural } from '@/utils/formatos'

export type Conectores = Awaited<ReturnType<typeof conectoresApi.ver>>
export type Fonte = 'bling' | 'omie' | 'rdstation' | 'pipedrive' | 'hubspot'
export const NOMES: Record<Fonte, string> = { bling: 'Bling', omie: 'Omie', rdstation: 'RD Station', pipedrive: 'Pipedrive', hubspot: 'HubSpot' }

/** O sistema já conectado (o ERP na frente: é dele que vêm as notas). */
export function fonteConectada(c: Conectores | null): Fonte | null {
  if (!c) return null
  if (c.bling.conectado) return 'bling'
  if (c.omie.conectado) return 'omie'
  if (c.rdstation_crm.conectado) return 'rdstation'
  if (c.pipedrive?.conectado) return 'pipedrive'
  if (c.hubspot?.conectado) return 'hubspot'
  return null
}
export const ehErp = (f: Fonte | null) => f === 'bling' || f === 'omie'

/** "248 clientes e 1.180 notas fiscais". */
export function oQueLi(a: AchadosToqqi | null): string {
  if (!a?.empresas) return ''
  const clientes = plural(a.empresas, 'cliente', 'clientes').replace(/^\d+/, formatarNumero(a.empresas))
  if (!a.notas) return clientes
  return `${clientes} e ${formatarNumero(a.notas)} ${a.notas === 1 ? 'nota fiscal' : 'notas fiscais'}`
}

/** Por que ainda não há dinheiro em jogo para mostrar. */
export function semAchados(a: AchadosToqqi | null, lendo: boolean): string {
  if (lendo) return 'Ainda estou lendo as notas dos últimos 12 meses. Quando terminar, aviso por e-mail se alguém precisar de um toque.'
  if (!a?.notas) return 'Sem notas fiscais, eu começo pelas respostas dos seus clientes: cada nota baixa vira um toque pronto.'
  if (a.motivo === 'notas_paradas') return 'A última nota que li tem mais de 7 dias, então não dá para dizer quem parou de comprar. Confira a conexão do seu sistema.'
  if (a.motivo === 'queda_geral') return 'Quase todos os clientes aparecem comprando menos ao mesmo tempo. Isso costuma ser época do ano ou notas faltando, então não acuso ninguém.'
  if (!a.comparaveis) return 'Ainda há pouco histórico de compras para comparar. Preciso de uns 4 meses de notas por cliente.'
  return `Comparei ${plural(a.comparaveis, 'cliente', 'clientes')} com o normal de cada um, e ninguém está comprando bem menos. Boa notícia.`
}

const CHAVE = 'toqqi:comecar'
/** Guarda que a pessoa saiu do "Começar" para outro site ou tela (nesta aba). */
export function marcarSaida() {
  try {
    sessionStorage.setItem(CHAVE, '1')
  } catch {
    /* sem armazenamento: a pessoa volta por Hoje */
  }
}
export function veioDoComecar(): boolean {
  try {
    const v = sessionStorage.getItem(CHAVE) === '1'
    sessionStorage.removeItem(CHAVE)
    return v
  } catch {
    return false
  }
}
