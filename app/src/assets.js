import * as THREE from 'three'; import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
// embedded at build time: window.__A = {name: base64}
const raw = {}, urls = {};
export function bytes(n) { if (!raw[n]) { const s = atob(window.__A[n]), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); raw[n] = u; } return raw[n]; }
export function url(n) { return urls[n] ||= URL.createObjectURL(new Blob([bytes(n)], { type: n.endsWith('webp') ? 'image/webp' : 'application/octet-stream' })); }
const TX = {}; export let aniso = 8; export const setAniso = v => { aniso = v; };
export function tex(n, srgb = false, wrap = true) { if (TX[n]) return TX[n]; const t = new THREE.Texture(); t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; if (wrap) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = aniso; t.name = n; const im = new Image(); t.ready = new Promise((r, j) => { im.onload = () => { t.image = im; t.needsUpdate = true; r(t); }; im.onerror = j; }); im.src = url(n); return TX[n] = t; }
export const allReady = () => Promise.all(Object.values(TX).map(t => t.ready));
export function hdr(n) { const d = new HDRLoader().parse(bytes(n).buffer), t = new THREE.DataTexture(d.data, d.width, d.height, THREE.RGBAFormat, d.type); t.mapping = THREE.EquirectangularReflectionMapping; t.minFilter = t.magFilter = THREE.LinearFilter; t.flipY = true; t.colorSpace = THREE.LinearSRGBColorSpace; t.needsUpdate = true; return t; }
let M; export function models() {
  if (M) return M; const meta = JSON.parse(new TextDecoder().decode(bytes('models.json'))), b = bytes('models.bin').buffer; M = {};
  const dec = d => { const P = new Uint16Array(b, d.p[0], d.p[1]), N = new Int8Array(b, d.nr[0], d.nr[1]), U = new Uint16Array(b, d.u[0], d.u[1]), C = new Uint8Array(b, d.c[0], d.c[1]), I = d.i32 ? new Uint32Array(b, d.i[0], d.i[1]) : new Uint16Array(b, d.i[0], d.i[1]); const p = new Float32Array(d.n * 3), n = new Float32Array(d.n * 3), u = new Float32Array(d.n * 2), c = new Float32Array(d.n * 3); for (let i = 0; i < d.n; i++) { for (let k = 0; k < 3; k++) { p[i * 3 + k] = P[i * 3 + k] / 65535 * d.sc + d.lo[k]; n[i * 3 + k] = N[i * 3 + k] / 127; c[i * 3 + k] = C[i * 3 + k] / 255; } u[i * 2] = U[i * 2] / 65535 * d.us + d.ul[0]; u[i * 2 + 1] = U[i * 2 + 1] / 65535 * d.us + d.ul[1]; } return { p, n, u, c, i: new Uint32Array(I) }; };
  for (const [k, L] of Object.entries(meta)) { M[k] = { lods: Object.keys(L).sort().map(l => { const o = L[l]; return o.mesh ? { parts: [{ mat: k.startsWith('fern') ? 'fern' : k.startsWith('rock') ? 'prock' : k.startsWith('log') ? 'log' : 'stump', ...dec(o.mesh) }], h: o.h } : { parts: [{ mat: 'bark', ...dec(o.bark) }, { mat: 'leaf', ...dec(o.leaf) }], h: o.h }; }) }; }
  return M;
}
