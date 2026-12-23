<script setup lang="ts">
// 0039: abre a conta de demonstração nesta aba. A primeira entrada do dia refaz os dados e leva alguns segundos.
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { mensagemDoErro, plataformaApi } from '@/api'
import { useSessaoStore } from '@/stores/sessao'
import Alerta from '@/components/ui/Alerta.vue'
import Botao from '@/components/ui/Botao.vue'

const sessao = useSessaoStore()
const router = useRouter()
const erro = ref<string | null>(null)

async function abrir() {
  erro.value = null
  try {
    sessao.definirSessao(await plataformaApi.entrarNaDemonstracao(), false)
    await router.replace('/inicio')
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}

onMounted(abrir)
</script>

<template>
  <main class="flex min-h-dvh flex-col items-center justify-center gap-4 px-6 text-center">
    <template v-if="erro">
      <Alerta tom="erro">{{ erro }}</Alerta>
      <Botao @click="abrir">Tentar de novo</Botao>
    </template>
    <p v-else class="text-texto-suave" role="status">Preparando a demonstração…</p>
  </main>
</template>
