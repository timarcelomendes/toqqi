<script setup lang="ts">
// O que falta para as pesquisas por e-mail saírem (GET /envios/pre-condicoes), com o atalho para resolver.
// Etapa 5a: com a conta pausada pela assinatura, o WhatsApp também não sai (não o oferecemos), e o atalho para a
// Assinatura só aparece para quem pode gerenciá-la; os outros leem que precisam do administrador.
// Plano Grátis (docs/api-plano-gratis.md): entram os itens `revisao` (nota de risco: nem e-mail nem WhatsApp saem até a
// equipe conferir), `contatos_do_plano` e `envios_do_mes`.
import { computed } from 'vue'
import { CheckCircle2, ChevronRight, CircleAlert } from 'lucide-vue-next'
import type { PreCondicoes } from '@/api'
import { FALE_COM_ADMIN } from '@/modulos/assinatura/logica'
import { useSessaoStore } from '@/stores/sessao'

const props = defineProps<{ dados: PreCondicoes }>()

const sessao = useSessaoStore()
/** A assinatura permite enviar (sem a informação, como antes: permite). */
const liberada = computed(() => sessao.conta?.cobranca?.liberada !== false)
/** Plano Grátis: a nota de risco pausou os envios até a equipe conferir (o link do WhatsApp também para). */
const emRevisao = computed(() => props.dados.itens.some((i) => i.chave === 'revisao' && !i.ok))

const interna = (rota: string) => rota.startsWith('/')
/** O atalho da Assinatura exige `assinatura.gerenciar`; sem ela, a rota devolve para o início. */
const atalhoPermitido = (rota: string) => !rota.startsWith('/assinatura') || sessao.pode('assinatura.gerenciar')

/** Texto para os itens já resolvidos (a API só manda mensagem do que falta). */
const RESOLVIDOS: Record<string, string> = {
  assinatura: 'Assinatura em dia',
  // Os três do plano Grátis (docs/api-plano-gratis.md).
  revisao: 'Sem revisão pendente da equipe Toqqi',
  provedor: 'Envio de e-mails configurado',
  formulario: 'Formulário da pesquisa escolhido',
  contatos_do_plano: 'Contatos ativos dentro do limite do Grátis',
  envios_do_mes: 'Envios do plano Grátis disponíveis',
  envios_ativos: 'Envios ligados',
}
/**
 * 20/12/2026: a lista mostra só o que falta. Os itens já resolvidos viram uma linha ("2 itens já estão certos"): listados
 * com o check, pareciam coisas que a pessoa tinha feito.
 */
const pendentes = computed(() => props.dados.itens.filter((i) => !i.ok))
const resolvidos = computed(() => props.dados.itens.filter((i) => i.ok))

const minusculaInicial = (t: string) => t.charAt(0).toLowerCase() + t.slice(1)
const texto = (i: PreCondicoes['itens'][number]) => i.mensagem || (i.ok ? (RESOLVIDOS[i.chave] ?? 'Pronto') : 'Falta resolver este item.')
</script>

<template>
  <section
    v-if="!dados.pronto"
    class="rounded-2xl border border-atencao/30 bg-atencao-suave p-4 sm:p-5"
    role="status"
    aria-labelledby="titulo-pre-condicoes"
  >
    <h2 id="titulo-pre-condicoes" class="flex items-center gap-2 font-bold text-texto">
      <CircleAlert class="size-5 shrink-0 text-atencao" aria-hidden="true" />
      {{ liberada && !emRevisao ? 'Falta pouco para as pesquisas por e-mail começarem a sair' : 'Os envios estão pausados' }}
    </h2>
    <p class="mt-1 text-sm text-texto-suave">
      <template v-if="!liberada">Nem e-mail nem WhatsApp saem até resolver a assinatura. Os itens abaixo dizem o que falta:</template>
      <template v-else-if="emRevisao">Nem e-mail nem WhatsApp saem enquanto a equipe Toqqi confere a conta. Os itens abaixo dizem o que falta:</template>
      <template v-else>Enquanto isso, dá para mandar o link da pesquisa pelo seu WhatsApp, contato por contato. Para o e-mail sair, falta:</template>
    </p>
    <ul class="mt-3 flex flex-col gap-2">
      <li v-for="item in pendentes" :key="item.chave" class="flex flex-col gap-2 rounded-xl bg-superficie/70 px-3 py-2.5 text-sm sm:flex-row sm:items-center">
        <span class="flex flex-1 items-start gap-2">
          <CheckCircle2 v-if="item.ok" class="mt-0.5 size-4 shrink-0 text-sucesso" aria-hidden="true" />
          <CircleAlert v-else class="mt-0.5 size-4 shrink-0 text-atencao" aria-hidden="true" />
          <span :class="item.ok ? 'text-texto-fraco' : 'font-medium text-texto'">
            <span class="sr-only">{{ item.ok ? 'Resolvido: ' : 'Falta: ' }}</span>{{ texto(item) }}
          </span>
        </span>
        <template v-if="!item.ok && item.acao">
          <span v-if="!atalhoPermitido(item.acao.rota)" class="self-start text-texto-suave sm:self-auto" data-fale-com-admin>
            {{ FALE_COM_ADMIN }}
          </span>
          <RouterLink
            v-else-if="interna(item.acao.rota)"
            :to="item.acao.rota"
            class="inline-flex items-center gap-1 self-start rounded-lg px-2 py-1 font-semibold text-marca-texto hover:bg-marca-suave sm:self-auto"
          >
            {{ item.acao.rotulo }} <ChevronRight class="size-4" aria-hidden="true" />
          </RouterLink>
        </template>
      </li>
    </ul>
    <p v-if="resolvidos.length" class="mt-2 flex items-center gap-1.5 text-xs text-texto-fraco" data-resolvidos>
      <CheckCircle2 class="size-3.5 shrink-0 text-sucesso" aria-hidden="true" />
      Já certo: {{ resolvidos.map((i) => minusculaInicial(texto(i))).join(', ') }}.
    </p>
  </section>
</template>
