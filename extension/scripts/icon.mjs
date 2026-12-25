import { deflateSync } from "node:zlib";

// The icon: the site's mark (web/components/Icon.tsx), four white bars of sound on cobalt in a rounded square. pad = clear
// space around it (the Chrome Web Store wants 16 px around a 96 px picture in its 128 px icon). Drawn 4x4 per pixel so
// the edges are smooth.
const TILE = 34, CORNER = 10, INSET = 7; // px on the site: the tile, its corner, and the 20 px drawing inside it
const BARS = [[3, 8, 12], [7.7, 4, 16], [12.4, 7, 13], [17, 5.5, 14.5]]; // x, top, bottom in the 20 px drawing
const HALF = 1.3; // half a bar's width; the ends are round
export function png(size, pad = 0) {
  const px = Buffer.alloc(size * (size * 4 + 1));
  const art = size - 2 * pad;
  const shape = (u, v) => { // u, v in 0..1 inside the art square → [r, g, b, a]
    const r = CORNER / TILE, cx = Math.min(Math.max(u, r), 1 - r), cy = Math.min(Math.max(v, r), 1 - r);
    if (u < 0 || v < 0 || u > 1 || v > 1 || Math.hypot(u - cx, v - cy) > r) return [0, 0, 0, 0];
    const x = u * TILE - INSET, y = v * TILE - INSET;
    const bar = BARS.some(([bx, top, bottom]) => Math.hypot(x - bx, y - Math.min(Math.max(y, top), bottom)) <= HALF);
    return bar ? [255, 255, 255, 255] : [0x27, 0x43, 0xf0, 255];
  };
  const N = 4;
  for (let y = 0; y < size; y++) {
    px[y * (size * 4 + 1)] = 0;
    for (let x = 0; x < size; x++) {
      let r = 0, g = 0, b = 0, a = 0;
      for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) {
        const [cr, cg, cb, ca] = shape((x - pad + (i + 0.5) / N) / art, (y - pad + (j + 0.5) / N) / art);
        r += cr * ca; g += cg * ca; b += cb * ca; a += ca;
      }
      const o = y * (size * 4 + 1) + 1 + x * 4;
      if (a) { px[o] = Math.round(r / a); px[o + 1] = Math.round(g / a); px[o + 2] = Math.round(b / a); }
      px[o + 3] = Math.round(a / (N * N));
    }
  }
  const crcTable = Array.from({ length: 256 }, (_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c >>> 0; });
  const crc = (buf) => { let c = 0xffffffff; for (const b of buf) c = crcTable[(c ^ b) & 255] ^ (c >>> 8); return (c ^ 0xffffffff) >>> 0; };
  const chunk = (type, data) => { const len = Buffer.alloc(4); len.writeUInt32BE(data.length); const td = Buffer.concat([Buffer.from(type), data]); const c = Buffer.alloc(4); c.writeUInt32BE(crc(td)); return Buffer.concat([len, td, c]); };
  const ihdr = Buffer.alloc(13); ihdr.writeUInt32BE(size, 0); ihdr.writeUInt32BE(size, 4); ihdr[8] = 8; ihdr[9] = 6;
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ihdr), chunk("IDAT", deflateSync(px)), chunk("IEND", Buffer.alloc(0))]);
}
