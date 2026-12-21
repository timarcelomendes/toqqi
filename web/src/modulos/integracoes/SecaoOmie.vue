<script setup lang="ts">
// Etapa 5j: conector do Omie (ERP). O administrador cola o App Key e o App Secret de um aplicativo do Omie; o Toqqi
// traz os clientes ("Sincronizar agora") e, com o endereço cadastrado nos webhooks do aplicativo no Omie, manda a
// pesquisa NPS quando um pedido é faturado ou uma nota é autorizada.
import { onMounted, ref } from 'vue'
import { conectoresApi, mensagemDoErro, type ConectorOmie } from '@/api'
import { avisar } from '@/composables/avisos'
import { confirmar } from '@/composables/confirmacao'
import { formatarData, formatarDataHora } from '@/utils/datas'
import { formatarNumero } from '@/utils/formatos'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'
import BotaoCopiar from '@/components/ui/BotaoCopiar.vue'
import Campo from '@/components/ui/Campo.vue'
import Interruptor from '@/components/ui/Interruptor.vue'
import QuandoPesquisar from './QuandoPesquisar.vue'
import LogoParceiro from './LogoParceiro.vue'

/** Dentro do painel lateral do catálogo: sem a moldura do cartão e sem o cabeçalho (o painel já tem). */
const props = defineProps<{ embutido?: boolean }>()
const emit = defineEmits<{ mudou: [] }>()

const estado = ref<ConectorOmie | null>(null)
const erroCarga = ref<string | null>(null)
const appKey = ref('')
const appSecret = ref('')
const pesquisar = ref(true)
const dias = ref(0)
const ocupado = ref<string | null>(null)
const erroChaves = ref<string | null>(null)

async function carregar() {
  erroCarga.value = null
  try {
    estado.value = (await conectoresApi.ver()).omie
    pesquisar.value = estado.value.pesquisar_ao_faturar ?? true
    dias.value = estado.value.dias_apos_nota ?? 0
  } catch (e) {
    erroCarga.value = mensagemDoErro(e)
  }
}

async function conectar() {
  erroChaves.value = appKey.value.trim().length < 5 || appSecret.value.trim().length < 10 ? 'Cole o App Key e o App Secret do aplicativo do Omie.' : null
  if (erroChaves.value) return
  ocupado.value = 'conectar'
  try {
    estado.value = await conectoresApi.conectarOmie(appKey.value.trim(), appSecret.value.trim(), pesquisar.value)
    appKey.value = ''
    emit('mudou')
    appSecret.value = ''
    avisar.sucesso('Omie conectado. Traga os clientes com “Sincronizar agora”.')
  } catch (e) {
    erroChaves.value = mensagemDoErro(e)
  } finally {
    ocupado.value = null
  }
}

async function sincronizar() {
  ocupado.value = 'sincronizar'
  try {
    const r = await conectoresApi.sincronizarOmie()
    avisar.sucesso(`Sincronizado: ${formatarNumero(r.empresas_novas)} empresas e ${formatarNumero(r.contatos_novos)} contatos novos.`)
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  } finally {
    ocupado.value = null
    await carregar()
    emit('mudou')
  }
}

async function alterar(v: boolean) {
  try {
    estado.value = await conectoresApi.alterarOmie({ pesquisar_ao_faturar: v })
  } catch (e) {
    pesquisar.value = !v
    avisar.erro(mensagemDoErro(e))
  }
}

async function alterarDias(n: number) {
  const antes = estado.value?.dias_apos_nota ?? 0
  try {
    estado.value = await conectoresApi.alterarOmie({ dias_apos_nota: n })
    avisar.sucesso(n ? `A pesquisa vai sair ${n === 1 ? '1 dia' : `${n} dias`} depois do faturamento.` : 'A pesquisa vai sair na hora do faturamento.')
  } catch (e) {
    dias.value = antes
    avisar.erro(mensagemDoErro(e))
  }
}

async function desconectar() {
  const ok = await confirmar({
    titulo: 'Desconectar o Omie?',
    mensagem: 'O Toqqi apaga as chaves e deixa de receber os pedidos faturados. Remova também o webhook no Omie. Empresas e contatos já trazidos continuam aqui.',
    confirmar: 'Desconectar',
    perigo: true,
  })
  if (!ok) return
  ocupado.value = 'desconectar'
  try {
    await conectoresApi.desconectarOmie()
    estado.value = { conectado: false }
    emit('mudou')
    avisar.sucesso('Omie desconectado.')
  } catch (e) {
    avisar.erro(mensagemDoErro(e))
  } finally {
    ocupado.value = null
  }
}

onMounted(carregar)
</script>

<template>
  <section class="flex flex-col gap-4" :class="props.embutido ? '' : 'cartao p-5 sm:p-6'" aria-labelledby="t-omie" data-secao-omie>
    <header v-if="!props.embutido" class="flex items-start gap-3">
      <LogoParceiro chave="omie" nome="Omie" iniciais="OM" />
      <div class="min-w-0">
        <h2 id="t-omie" class="text-base font-bold text-texto">Omie (ERP)</h2>
        <p class="text-sm text-texto-suave">Traga os clientes do Omie e pesquise quem recebeu um pedido faturado.</p>
      </div>
    </header>
    <details class="rounded-xl border border-borda p-3 text-sm" :open="estado ? !estado.conectado : true" data-o-que-faz>
      <summary class="cursor-pointer font-semibold text-texto">O que a integração faz</summary>
      <dl class="mt-3 flex flex-col gap-2.5">
        <div><dt class="font-semibold text-texto">Clientes</dt><dd class="text-texto-suave">“Sincronizar agora” traz os clientes ativos do Omie: cada um vira uma empresa (nome fantasia, CNPJ ou CPF) com um contato (e-mail e telefone do cadastro). Nunca apaga nem muda o que já existe aqui, e respeita o limite de contatos do plano.</dd></div>
        <div><dt class="font-semibold text-texto">Pesquisa no pedido faturado</dt><dd class="text-texto-suave">Com o endereço do Toqqi cadastrado nos webhooks do aplicativo no Omie, o cliente de cada pedido faturado (ou nota autorizada) recebe a pesquisa NPS, uma vez por pedido: na hora ou alguns dias depois, como você escolher.</dd></div>
        <div><dt class="font-semibold text-texto">Segurança</dt><dd class="text-texto-suave">O App Key e o App Secret ficam cifrados. O endereço do aviso tem um segredo da sua conta; avisos de outro aplicativo são ignorados.</dd></div>
        <div><dt class="font-semibold text-texto">Notas e valor mensal</dt><dd class="text-texto-suave">A cada sincronização (e sozinho, uma vez por dia) o Toqqi lê as NF-e de venda emitidas no Omie: na primeira vez, as dos últimos 12 meses. Com elas, cada empresa ganha o valor mensal pelo faturamento, a base da receita em risco. A nota cancelada sai da conta. As notas de serviço (NFS-e) ainda não entram.</dd></div>
      </dl>
    </details>
    <Alerta v-if="erroCarga" tom="erro">{{ erroCarga }} <button type="button" class="link" @click="carregar">Tentar de novo</button></Alerta>

    <form v-else-if="estado && !estado.conectado" class="flex flex-col gap-4" novalidate @submit.prevent="conectar">
      <!-- Caminho conferido na Central de Ajuda do Omie em 13/10/2026 ("Obtendo a chave de acesso para integrações de
           API"): só administrador vê as chaves; no Omie, cada empresa já é um aplicativo (não precisa criar outro). -->
      <ol class="flex list-decimal flex-col gap-1.5 pl-5 text-sm text-texto-suave" data-passos-omie>
        <li>
          No Omie, entre com um usuário administrador e abra a <strong>Área do Desenvolvedor</strong>: o botão “Developer”, ou
          <a href="https://developer.omie.com.br" target="_blank" rel="noopener noreferrer" class="link">developer.omie.com.br</a>
          com o mesmo e-mail e senha.
        </li>
        <li>
          Clique em <strong>Aplicativos</strong> e no aplicativo da sua empresa (no Omie, cada empresa já é um aplicativo:
          não precisa criar outro). Copie o <strong>App Key</strong> e o <strong>App Secret</strong>. Não use “Gerar nova
          chave de acesso”: as integrações que já usam a chave de agora param.
        </li>
        <li>Cole aqui e conecte. As chaves ficam guardadas cifradas.</li>
      </ol>
      <div class="grid gap-4 sm:grid-cols-2">
        <Campo v-model="appKey" rotulo="App Key" autocomplete="off" spellcheck="false" data-app-key />
        <Campo v-model="appSecret" rotulo="App Secret" tipo="password" autocomplete="off" spellcheck="false" data-app-secret />
      </div>
      <p v-if="erroChaves" class="text-sm font-medium text-erro" role="alert">{{ erroChaves }}</p>
      <div class="rounded-xl border border-borda p-4">
        <Interruptor v-model="pesquisar" rotulo="Pesquisar quando um pedido for faturado" descricao="O cliente recebe a pesquisa NPS pelas regras de envio da conta (descadastro, descanso e canal)." />
      </div>
      <Botao tipo="submit" class="self-start" :carregando="ocupado === 'conectar'">Conectar</Botao>
    </form>

    <template v-else-if="estado">
      <p class="text-sm text-texto">
        <strong class="text-sucesso">Conectado</strong>
        <template v-if="estado.sincronizado_em"> · última sincronização em {{ formatarDataHora(estado.sincronizado_em) }}</template>
        <template v-else> · ainda não sincronizado</template>
      </p>
      <Alerta v-if="estado.erro" tom="atencao">{{ estado.erro }}</Alerta>
      <p v-if="estado.resumo" class="text-sm text-texto-suave">
        Na última vez: {{ formatarNumero(estado.resumo.empresas_novas) }} empresas e {{ formatarNumero(estado.resumo.contatos_novos) }} contatos novos;
        {{ formatarNumero(estado.resumo.contatos_existentes) }} já estavam no Toqqi<template v-if="estado.resumo.inativos">; {{ estado.resumo.inativos }} clientes inativos ignorados</template><template v-if="estado.resumo.sem_email_ou_telefone">; {{ estado.resumo.sem_email_ou_telefone }} sem e-mail nem telefone</template>.
        <template v-if="estado.resumo.limite_do_plano"> Parou no limite de contatos do seu plano.</template>
      </p>
      <p class="text-sm text-texto-suave" data-notas-omie>
        <template v-if="estado.notas_lendo">Trazendo as notas dos últimos 12 meses: continua sozinho nas próximas horas.</template>
        <template v-else-if="estado.notas_ate">Notas fiscais lidas até {{ formatarData(estado.notas_ate) }}.</template>
        <template v-else>As notas fiscais entram na primeira sincronização.</template>
        <template v-if="estado.resumo?.notas_novas"> Na última vez, {{ formatarNumero(estado.resumo.notas_novas) }} notas novas.</template>
      </p>
      <div class="rounded-xl border border-borda p-4">
        <Interruptor v-model="pesquisar" rotulo="Pesquisar quando um pedido for faturado" descricao="O cliente recebe a pesquisa NPS pelas regras de envio da conta (descadastro, descanso e canal)." @update:model-value="alterar" />
        <QuandoPesquisar v-if="pesquisar" v-model="dias" class="mt-4" evento="nota do pedido" @escolher="alterarDias" />
      </div>
      <div v-if="pesquisar && estado.url_aviso" class="flex flex-col gap-2 rounded-xl bg-superficie-2 p-4 text-sm" data-url-aviso-omie>
        <p class="font-semibold text-texto">Para a pesquisa sair no faturamento, cadastre este endereço no Omie</p>
        <div class="flex items-center gap-2">
          <code class="min-w-0 flex-1 truncate rounded-lg border border-borda bg-superficie px-3 py-2 text-xs">{{ estado.url_aviso }}</code>
          <BotaoCopiar :texto="estado.url_aviso" rotulo="Copiar endereço" />
        </div>
        <!-- Caminho conferido na Central de Ajuda do Omie em 21/12/2026 ("Utilizando os Webhooks no Omie"): só o perfil
             administrador vê os webhooks, e eles valem para as sessões novas do Omie. -->
        <ol class="flex list-decimal flex-col gap-1.5 pl-5 text-texto-suave" data-passos-webhook-omie>
          <li>Copie o endereço acima.</li>
          <li>
            Entre no Omie com um usuário administrador e, em outra aba, abra a Área do Desenvolvedor:
            <a href="https://developer.omie.com.br" target="_blank" rel="noopener noreferrer" class="link">developer.omie.com.br</a>.
          </li>
          <li>Clique em <strong>Aplicativos</strong> e no nome do aplicativo da sua empresa: abrem as credenciais e os webhooks dele.</li>
          <li>Clique em <strong>Adicionar novo webhook</strong> e cole o endereço.</li>
          <li>Ligue os eventos {{ (estado.eventos ?? []).join(', ') }}.</li>
          <li>Desça até o fim da página e clique em <strong>Salvar</strong>. O Omie manda um aviso de teste, e o Toqqi responde que recebeu.</li>
          <li>Recarregue a página do Omie: o webhook só vale para as sessões abertas depois de salvar.</li>
        </ol>
        <p class="text-xs text-texto-fraco">
          O endereço tem um segredo da sua conta: não compartilhe. O webhook serve só para a pesquisa; as notas e o valor
          mensal vêm sem ele.
        </p>
      </div>
      <div class="flex flex-wrap gap-2">
        <Botao :carregando="ocupado === 'sincronizar'" :desabilitado="ocupado !== null && ocupado !== 'sincronizar'" @click="sincronizar">Sincronizar agora</Botao>
        <Botao variante="perigo-suave" :carregando="ocupado === 'desconectar'" :desabilitado="ocupado !== null && ocupado !== 'desconectar'" @click="desconectar">Desconectar</Botao>
      </div>
      <p class="text-xs text-texto-fraco">Cada cliente ativo vira uma empresa com um contato (e-mail ou telefone do cadastro). Nunca apaga nem muda o que já está no Toqqi.</p>
    </template>
  </section>
</template>
