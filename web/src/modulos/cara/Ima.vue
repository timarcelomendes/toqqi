<script setup lang="ts">
// O ímã de um cliente, como sai no papel (95 por 67 mm; oito numa folha A4): as três carinhas, o QR Code dele e de quem é.
import Cara from './Cara.vue'
import type { Qr } from './qr'

defineProps<{ conta: string; cliente: string; qr: Qr | null }>()
</script>

<template>
  <div class="ima" data-ima>
    <div class="lado">
      <div class="caras"><Cara :humor="1" :lado="100" laranja /><Cara :humor="0" :lado="100" /><Cara :humor="-1" :lado="100" /></div>
      <p class="titulo">Como foi com a gente?</p>
      <p class="como">Aponte a câmera e escolha uma carinha.</p>
      <p class="conta">{{ conta }}</p>
    </div>
    <div class="qr">
      <svg v-if="qr" :viewBox="`0 0 ${qr.lado} ${qr.lado}`" shape-rendering="crispEdges" role="img" :aria-label="`QR Code do ímã de ${cliente}`"><path :d="qr.d" fill="#1c1719" /></svg>
      <p class="cliente">{{ cliente }}</p>
    </div>
  </div>
</template>

<style scoped>
/* as medidas seguem a largura do ímã: na tela e no papel, o mesmo desenho */
.ima { --u: calc(var(--ima, 95mm) / 95); display: flex; align-items: center; gap: calc(6 * var(--u)); width: calc(95 * var(--u)); height: calc(67 * var(--u)); padding: calc(6 * var(--u)) calc(7 * var(--u)); overflow: hidden; border-radius: calc(5 * var(--u)); background: #fff; color: #1c1719; text-align: left; line-height: 1.2; }
.lado { display: flex; flex: 1; flex-direction: column; min-width: 0; height: 100%; }
.caras { display: flex; gap: calc(1.6 * var(--u)); }
.caras .rosto { width: calc(9.5 * var(--u)); height: calc(9.5 * var(--u)); --pele: #f3f1ef; --traco: #1c1719; }
.caras .rosto.laranja { --pele: #ff5a36; --traco: #fff; }
.titulo { margin-top: calc(5.5 * var(--u)); font-size: calc(6.6 * var(--u)); font-weight: 700; letter-spacing: -0.035em; line-height: 1.08; text-wrap: balance; }
.como { margin-top: calc(2.4 * var(--u)); font-size: calc(3.3 * var(--u)); font-weight: 500; color: #5f5658; line-height: 1.32; }
.conta { margin-top: auto; overflow: hidden; font-size: calc(3.5 * var(--u)); font-weight: 700; text-overflow: ellipsis; white-space: nowrap; }
.qr { flex: none; width: calc(34 * var(--u)); text-align: center; }
.qr svg { display: block; width: 100%; height: auto; }
.cliente { overflow: hidden; margin-top: calc(2.6 * var(--u)); font-size: calc(2.7 * var(--u)); color: #716769; text-overflow: ellipsis; white-space: nowrap; }
</style>
