import type { InjectionKey, Ref } from 'vue'

/** O lugar embaixo da carinha, no AcessoLayout, onde cada tela de acesso põe o título. */
export const RECEPCAO: InjectionKey<Ref<HTMLElement | null>> = Symbol('recepcao')
