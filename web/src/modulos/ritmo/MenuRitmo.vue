<script setup lang="ts">
// O menu do computador: existe nas duas cores, a da noite em cima, cortada na costura. Só a cópia que se vê entra no teclado e
// no leitor de tela. "Hoje" fica no meio; antes dele, o passado; depois, o que vem.
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useSessaoStore } from '@/stores/sessao'
import { LUGARES, lugarDe, visiveis, type IdLugar } from './lugares'
import LogoRitmo from './LogoRitmo.vue'
import MenuConta from './MenuConta.vue'

const props = defineProps<{ costura: number; escala: number }>()
const sessao = useSessaoStore()
const rota = useRoute()

const PROCURAR = 12
const atual = computed(() => lugarDe(rota.path)?.id ?? null)
const itens = computed(() => LUGARES.map((l) => ({ ...l, para: visiveis(l.paginas, sessao.pode)[0]?.para })).filter((l) => l.para))
const grupo = (ids: IdLugar[]) => itens.value.filter((l) => ids.includes(l.id))
const antes = computed(() => grupo(['dizem', 'voltou']))
const meio = computed(() => grupo(['hoje']))
const depois = computed(() => grupo(['vem', 'pesquisa', 'combinado']))

/** O que se vê deste lado: a outra cópia fica fora do teclado e do leitor de tela. */
const some = (noite: boolean, onde: number) => (noite === onde <= props.costura ? {} : { tabindex: -1, 'aria-hidden': 'true' as const })
const classeItem = (id: IdLugar) => [
  'flex min-h-11 items-center rounded-full px-[clamp(8px,1.1vw,20px)] transition-colors',
  id === atual.value ? 'bg-[var(--coral)] text-[var(--tinta)]' : 'hover:underline hover:decoration-[3px] hover:underline-offset-[0.4em] hover:decoration-[var(--coral)]',
]
</script>

<template>
  <header class="menu-ritmo sticky top-0 z-30 h-[84px] whitespace-nowrap text-[clamp(14px,1.11vw,18px)] font-semibold leading-6 print:hidden" :style="{ zoom: escala }">
    <nav aria-label="Toqqi">
      <div
        v-for="noite in [true, false]"
        :key="String(noite)"
        class="anda absolute inset-0"
        :class="noite ? 'z-[1] bg-[var(--noite)] text-[var(--lua)]' : 'bg-[var(--dia)] text-[var(--sombra)]'"
        :style="noite ? { clipPath: `inset(0 ${100 - costura}% 0 0)` } : undefined"
        :data-camada="noite ? 'noite' : 'dia'"
      >
        <RouterLink to="/inicio" class="absolute left-12 top-6 rounded" aria-label="Toqqi, hoje" v-bind="some(noite, 5)"><LogoRitmo :noite="noite" /></RouterLink>
        <RouterLink
          v-if="sessao.pode('contatos.ver')"
          to="/procurar"
          class="absolute left-[134px] top-5 flex min-h-11 items-center gap-[9px]"
          :aria-current="rota.name === 'procurar' ? 'page' : undefined"
          v-bind="some(noite, PROCURAR)"
        >
          <svg aria-hidden="true" width="18" height="18" viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="7.6" cy="7.6" r="5.6" /><path d="M12 12l4.4 4.4" /></svg>
          Procurar
        </RouterLink>
        <div class="absolute right-[calc(40%+40px)] top-5 flex gap-[clamp(0px,0.2vw,6px)]">
          <RouterLink v-for="l in antes" :key="l.id" :to="l.para!" :class="classeItem(l.id)" :aria-current="l.id === atual ? 'page' : undefined" :data-lugar="l.id" v-bind="some(noite, l.onde)">{{ l.nome }}</RouterLink>
        </div>
        <RouterLink v-for="l in meio" :key="l.id" :to="l.para!" class="absolute left-[60%] top-5 -translate-x-1/2 !px-5" :class="classeItem(l.id)" :aria-current="l.id === atual ? 'page' : undefined" :data-lugar="l.id" v-bind="some(noite, l.onde)">{{ l.nome }}</RouterLink>
        <div class="absolute left-[calc(60%+40px)] top-5 flex gap-[clamp(0px,0.2vw,6px)]">
          <RouterLink v-for="l in depois" :key="l.id" :to="l.para!" :class="classeItem(l.id)" :aria-current="l.id === atual ? 'page' : undefined" :data-lugar="l.id" v-bind="some(noite, l.onde)">{{ l.nome }}</RouterLink>
        </div>
      </div>
    </nav>
    <div class="absolute right-12 top-5 whitespace-normal"><MenuConta /></div>
  </header>
</template>
