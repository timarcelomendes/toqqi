<script setup lang="ts">
// A foto da turma: todos os outros clientes juntos, quem compra mais aparece maior. Passar o mouse diz quem é.
import { computed, ref } from 'vue'
import type { ClienteRitmo } from '@/api'
import Cara from './Cara.vue'
import { humorDoCliente } from './humor'
import { fotoDaTurma, raioDe } from './turma'
import { usarCelular } from './usarCelular'

const props = defineProps<{ clientes: ClienteRitmo[]; tocado: (c: ClienteRitmo) => boolean }>()
const celular = usarCelular()
const CABEM = computed(() => (celular.value ? 24 : 40))
const foto = computed(() => {
  // os maiores primeiro, mas ninguém que mudou (parou, caiu, está triste) fica de fora
  const deLado = (c: ClienteRitmo) => (c.situacao === 'parou' || c.situacao === 'caiu' ? 0 : 1)
  const quem = [...props.clientes].sort((a, b) => deLado(a) - deLado(b) || (b.por_mes ?? 0) - (a.por_mes ?? 0)).slice(0, CABEM.value)
  const raio = raioDe(quem.map((c) => c.por_mes))
  return fotoDaTurma(quem.map((c) => ({ cliente: c, raio: raio(c.por_mes) })), celular.value ? 0.95 : 0.6)
})
const sobre = ref<number | null>(null)
</script>

<template>
  <div v-if="foto.caras.length" class="moldura" :style="{ '--larg': foto.largura, '--alt': foto.altura }" data-turma>
    <RouterLink
      v-for="f in foto.caras"
      :key="f.cliente.id"
      :to="`/contatos/empresas/${f.cliente.id}`"
      class="um"
      :class="{ tocado: tocado(f.cliente) }"
      :aria-label="f.cliente.nome"
      :style="{ left: `${(f.x / foto.largura) * 100}%`, top: `${(f.y / foto.altura) * 100}%`, width: `${((f.raio * 2) / foto.largura) * 100}%` }"
      @mouseenter="sobre = f.cliente.id"
      @mouseleave="sobre = null"
      @focus="sobre = f.cliente.id"
      @blur="sobre = null"
    >
      <Cara class="!h-auto !w-full" :humor="humorDoCliente(f.cliente.situacao, f.cliente.respostas[0])" :semente="f.cliente.id" />
      <i v-if="tocado(f.cliente)" class="c-ponto pequeno" />
      <span v-if="sobre === f.cliente.id" class="nome" aria-hidden="true">{{ f.cliente.nome }}</span>
    </RouterLink>
  </div>
</template>

<style scoped>
.moldura { position: relative; width: min(100%, calc(var(--larg) * 1px)); aspect-ratio: var(--larg) / var(--alt); margin: 0 auto; }
.um { position: absolute; border-radius: 50%; transition: transform 0.25s var(--anda), left 0.65s var(--anda), top 0.65s var(--anda), width 0.65s var(--anda); }
.um:hover { transform: scale(1.07); z-index: 2; }
.tocado { z-index: 1; }
/* na beirada do círculo, a 45 graus, seja qual for o tamanho */
.pequeno { right: 14.6%; top: 14.6%; width: 14px; height: 14px; transform: translate(50%, -50%); box-shadow: 0 0 0 3px var(--fundo); }
.nome { position: absolute; left: 50%; bottom: calc(100% + 8px); z-index: 3; transform: translateX(-50%); padding: 6px 14px; border-radius: 999px; background: var(--tinta); color: var(--fundo); font-size: 14px; line-height: 20px; font-weight: 600; white-space: nowrap; pointer-events: none; }
@media (hover: none) { .nome { display: none; } }
</style>
