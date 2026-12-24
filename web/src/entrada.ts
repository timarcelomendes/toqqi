/**
 * Entrada de index.html. A raiz ("/") é a página do site, que já está pronta no HTML e só precisa de site.ts; qualquer
 * outro endereço é o app (o servidor manda index.html para todas as rotas). Assim o site abre leve, sem carregar o
 * app, e nada muda no servidor (README: "Duas entradas").
 */
import { ehSite } from './site/rota'

if (ehSite(window.location.pathname)) {
  void import('./site/site')
} else if (window.location.pathname.startsWith('/t/')) {
  // a página do ímã tem o HTML dela (toque.html); se o servidor ainda não sabe disso, ela abre daqui mesmo
  document.getElementById('site')?.remove()
  void import('./publico/toque')
} else {
  document.getElementById('site')?.remove()
  void import('./main')
}
