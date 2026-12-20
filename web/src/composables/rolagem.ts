// Trava a rolagem da página enquanto houver janela aberta (modal, painel lateral, ToqqiAI em tela cheia).
// Conta quantas estão abertas: fechar uma confirmação por cima de um painel não destrava a página.
// 20/12/2026: no iPhone, `overflow: hidden` no <body> não segura o dedo: a página de trás rolava junto com a conversa do
// ToqqiAI. Agora o <body> fica preso (position: fixed) na altura em que estava e volta para ela ao destravar.
let travas = 0
let alturaGuardada = 0

export function travarRolagem(): void {
  travas++
  if (travas > 1) return
  const b = document.body.style
  alturaGuardada = window.scrollY || 0
  b.overflow = 'hidden'
  b.position = 'fixed'
  b.top = `-${alturaGuardada}px`
  b.left = '0'
  b.right = '0'
  b.width = '100%'
}

export function liberarRolagem(): void {
  if (!travas) return
  travas--
  if (travas) return
  const b = document.body.style
  b.overflow = ''
  b.position = ''
  b.top = ''
  b.left = ''
  b.right = ''
  b.width = ''
  if (alturaGuardada) window.scrollTo(0, alturaGuardada)
}
