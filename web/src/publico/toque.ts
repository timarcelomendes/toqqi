// A página do ímã (/t/:codigo, docs/api-imas.md), servida por toque.html: leve, sem login, Pinia nem router. No visual do
// app (cara.css), claro ou escuro como o aparelho.
import { createApp } from 'vue'
import { instalarAvisoDeErros } from '@/utils/erros'
import '@fontsource/plus-jakarta-sans/latin-500.css'
import '@fontsource/plus-jakarta-sans/latin-600.css'
import '@fontsource/plus-jakarta-sans/latin-700.css'
import '../modulos/cara/cara.css'
import './toque.css'
import PaginaToque from './PaginaToque.vue'

document.documentElement.classList.add('cara')
const escuro = window.matchMedia?.('(prefers-color-scheme: dark)')
const pintar = () => document.documentElement.classList.toggle('dark', !!escuro?.matches)
pintar()
escuro?.addEventListener?.('change', pintar)

const aviso = instalarAvisoDeErros()
const app = createApp(PaginaToque)
aviso.ligarApp(app)
app.mount('#app')
