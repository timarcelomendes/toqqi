<script setup lang="ts">
// 0039: abre a conta de demonstração nesta aba. A primeira entrada do dia refaz os dados e leva alguns segundos;
// `?recomecar=1` refaz na hora.
import { onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { mensagemDoErro } from '@/api'
import Cara from '@/modulos/cara/Cara.vue'
import { usarCara } from '@/modulos/cara/usarCara'
import { useSessaoStore } from '@/stores/sessao'

const sessao = useSessaoStore()
const rota = useRoute()
const router = useRouter()
const erro = ref<string | null>(null)
usarCara()

async function abrir() {
  erro.value = null
  try {
    await sessao.entrarNaDemonstracao(rota.query.recomecar === '1')
    await router.replace('/inicio')
  } catch (e) {
    erro.value = mensagemDoErro(e)
  }
}

onMounted(abrir)
</script>

<template>
  <main class="c flex min-h-dvh flex-col items-center justify-center bg-[var(--fundo)] px-6 pb-16 text-center">
    <Cara laranja :humor="erro ? 0 : 1" />
    <template v-if="erro">
      <p role="alert" class="c-fala">{{ erro }}</p>
      <p class="mt-7 flex flex-wrap items-center justify-center gap-x-7 gap-y-3">
        <button type="button" class="c-botao c-leve" @click="abrir">Tentar de novo</button>
        <RouterLink to="/inicio" class="c-liga">Voltar</RouterLink>
      </p>
    </template>
    <p v-else class="c-fala" role="status">Preparando a demonstração…</p>
  </main>
</template>
