// Um cliente e uma decisão de exemplo para os testes do visual "cara a cara".
import type { ClienteRitmo, Decisao } from '@/api'

export function cliente(extra: Partial<ClienteRitmo> = {}): ClienteRitmo {
  return {
    id: 1, nome: 'Atacado Norte', segmento: 'Mercados', responsavel: { id: 5, nome: 'Rita Gomes' }, situacao: 'no_ritmo', passo: 10, por_compra: 1000, por_mes: 3000,
    proxima: 4, compras: [[6, 1000], [16, 900], [26, 1100], [36, 1000]], respostas: [], toques: [], marcado: null, ...extra,
  }
}
export function decisao(extra: Partial<Decisao> = {}): Decisao {
  return {
    id: 7, camada: 'cliente', camada_rotulo: 'Cliente', tipo: 'retorno_detrator', tipo_rotulo: 'Retorno', titulo: 'Rita fala com Paula', porque: 'Nota 4.',
    dados: { nota: 4, tipo_nota: 'nps', comentario: 'A entrega atrasou.', data_resposta: '2026-12-21T15:00:00+00:00' }, valor_em_jogo: 3000, canal: 'whatsapp', canal_rotulo: 'WhatsApp',
    canais: [{ valor: 'whatsapp', rotulo: 'WhatsApp' }, { valor: 'email', rotulo: 'E-mail' }], celular: '5511988887777',
    mensagens: { whatsapp: { original: 'Olá, Paula! Aqui é Rita, da Alfa. Podemos conversar?', assunto: null }, email: { original: 'Olá, Paula!\n\nQueremos resolver.\n\nRita, Alfa', assunto: 'Sobre a sua avaliação' } },
    texto: 'Olá, Paula! Aqui é Rita, da Alfa. Podemos conversar?', assunto: null, texto_origem: 'modelo', escrevendo: false, alternativa: null, expira_em: '2099-01-02T13:00:00Z', situacao: 'pendente',
    ajustada: false, aceite: null, decidida_por: null, decidida_em: null, motivo_recusa: null, motivo_rotulo: null, motivo_detalhe: null, executar_em: null, executada_em: null, erro: null,
    resultado: null, criada_em: '2026-12-22T11:00:00Z', acao_id: 3, resposta_id: 4, empresa: { id: 1, nome: 'Atacado Norte' }, contato: { id: 2, nome: 'Paula Lima', telefone: '5511988887777' },
    responsavel: { id: 5, nome: 'Rita Gomes', tem_email: true, tem_teams: false }, link_whatsapp: null, pede_caso_a_caso: false, pode_aceitar: true, ...extra,
  }
}
