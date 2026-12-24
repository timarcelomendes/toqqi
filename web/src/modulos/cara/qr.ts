// O desenho de um QR Code num caminho só de SVG: nítido em qualquer tamanho, na tela e no papel. A biblioteca só é
// carregada quando alguém abre os ímãs.
export interface Qr {
  /** Quantos quadradinhos de lado. */
  lado: number
  d: string
}
export async function desenharQr(texto: string): Promise<Qr> {
  const QRCode = (await import('qrcode')).default
  const { modules } = QRCode.create(texto, { errorCorrectionLevel: 'M' })
  const { size, data } = modules
  let d = ''
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      if (!data[y * size + x]) continue
      let largura = 1
      while (x + largura < size && data[y * size + x + largura]) largura++
      d += `M${x} ${y}h${largura}v1h-${largura}z`
      x += largura
    }
  }
  return { lado: size, d }
}
