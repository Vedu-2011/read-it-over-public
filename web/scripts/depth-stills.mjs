// Renders the big clay glyphs of the light scenes: pale ones far behind, blue and orange ones between the real expressions. Their outlines are the real printed marks, traced from the
// released tests (lib/q16-shapes.json, lib/reel-shapes.json), extruded in the same clay as the hero fraction.
// usage: node scripts/depth-stills.mjs   (needs cwebp; writes public/depth/<name>.webp)
import { chromium } from "playwright";
import { launchSilent } from "../tests/silent-browser.mjs";
import { createServer } from "node:http";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { execFileSync } from "node:child_process";
const q16 = JSON.parse(readFileSync("lib/q16-shapes.json", "utf8"));
const reel = JSON.parse(readFileSync("lib/reel-shapes.json", "utf8"));
const mark = (id) => q16.marks.find((m) => m.id === id).d;
// name: [outline, color, rotation x y z]
const GLYPHS = {
  four: [mark("C4"), "blue", [0.16, -0.5, 0.12]],
  two: [mark("A2"), "blue", [-0.12, 0.52, -0.1]],
  ask: [mark("q"), "hot", [0.1, -0.45, 0.16]],
  x: [reel["ma2021g8-p6-e1"].marks[0].d, "blue", [0.18, 0.5, 0.14]],
  five: [reel["ny2023g8-p33-e1"].marks[0].d, "hot", [0.12, 0.45, -0.14]],
};
const PAGE = `<!doctype html><script type="importmap">{"imports":{"three":"/node_modules/three/build/three.module.js"}}</script>
<script type="module">
import * as THREE from "three";
import { SVGLoader } from "/node_modules/three/examples/jsm/loaders/SVGLoader.js";
import { RoomEnvironment } from "/node_modules/three/examples/jsm/environments/RoomEnvironment.js";
const SIZE = 1000;
const r = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
r.toneMapping = THREE.ACESFilmicToneMapping; r.setSize(SIZE, SIZE); r.setPixelRatio(1);
const scene = new THREE.Scene();
scene.environment = new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(), 0.04).texture;
scene.environmentIntensity = 0.45;
scene.add(new THREE.AmbientLight("#fff1e6", 0.5));
const lamps = [];
const L = (p, i, c) => { const l = new THREE.DirectionalLight(c, i); l.position.set(...p); scene.add(l); lamps.push([l, c]); };
L([-2.5, 3, 4], 2.0, "#fff4ea"); L([3, 1.5, -3], 5, "#ffab7a"); L([-3, -2, -2.5], 3, "#ffc9a8");
const cam = new THREE.PerspectiveCamera(28, 1, 0.1, 20); cam.position.z = 3.1;
const MAT = {
  pale: { color: "#ff9a63", roughness: 0.62, clearcoat: 0.35, clearcoatRoughness: 0.5, sheen: 1, sheenColor: new THREE.Color("#ffe9da"), sheenRoughness: 0.5 },
  hot: { color: "#ff6426", roughness: 0.44, clearcoat: 1, clearcoatRoughness: 0.3 },
  blue: { color: "#0b33e6", roughness: 0.4, clearcoat: 1, clearcoatRoughness: 0.28 },
};
window.shot = (d, mat, rot) => {
  // warm lamps turn cobalt purple, so the blue marks get white ones; both strong colours keep their own hue
  lamps.forEach(([l, c]) => l.color.set(mat === "blue" ? "#dfe8ff" : c));
  r.toneMapping = mat === "pale" ? THREE.ACESFilmicToneMapping : THREE.NeutralToneMapping;
  const data = new SVGLoader().parse('<svg xmlns="http://www.w3.org/2000/svg"><path fill-rule="evenodd" d="' + d + '"/></svg>');
  const shapes = data.paths.flatMap((p) => SVGLoader.createShapes(p));
  const flat = new THREE.ShapeGeometry(shapes); flat.computeBoundingBox();
  const s = flat.boundingBox.getSize(new THREE.Vector3()); const k = 1 / Math.max(s.x, s.y);
  const geo = new THREE.ExtrudeGeometry(shapes, { depth: 0.2 / k, bevelEnabled: true, bevelThickness: 0.05 / k, bevelSize: 0.022 / k, bevelSegments: 10, curveSegments: 12 });
  geo.scale(k, -k, k);
  // the page's y runs down, so the outline is mirrored: turn every triangle the right way round again
  const pos = geo.attributes.position; const a = new THREE.Vector3(), b = new THREE.Vector3();
  for (let i = 0; i < pos.count; i += 3) { a.fromBufferAttribute(pos, i + 1); b.fromBufferAttribute(pos, i + 2); pos.setXYZ(i + 1, b.x, b.y, b.z); pos.setXYZ(i + 2, a.x, a.y, a.z); }
  geo.computeVertexNormals(); geo.computeBoundingBox();
  const c = geo.boundingBox.getCenter(new THREE.Vector3()); geo.translate(-c.x, -c.y, -c.z);
  const m = new THREE.Mesh(geo, new THREE.MeshPhysicalMaterial({ ...MAT[mat] })); m.rotation.set(...rot);
  scene.add(m); r.render(scene, cam); scene.remove(m);
  return r.domElement.toDataURL("image/png");
};
window.ready = true;
</script>`;
const server = createServer((req, res) => {
  if (req.url === "/") { res.setHeader("content-type", "text/html"); res.end(PAGE); return; }
  if (!req.url.startsWith("/node_modules/three/") || req.url.includes("..")) { res.statusCode = 404; res.end(); return; }
  res.setHeader("content-type", "text/javascript"); res.end(readFileSync("." + req.url));
}).listen(3127);
mkdirSync("public/depth", { recursive: true });
const browser = await launchSilent(chromium, { args: ["--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist"] });
const page = await browser.newPage();
page.on("pageerror", (e) => console.error(String(e)));
await page.goto("http://localhost:3127/");
await page.waitForFunction("window.ready", null, { timeout: 30000 });
for (const [name, [d, mat, rot]] of Object.entries(GLYPHS)) {
  const png = await page.evaluate(([a, b, c]) => window.shot(a, b, c), [d, mat, rot]);
  const tmp = `/tmp/fh2-050/depth-${name}.png`;
  writeFileSync(tmp, Buffer.from(png.split(",")[1], "base64"));
  execFileSync("cwebp", ["-quiet", "-q", "82", "-alpha_q", "80", tmp, "-o", `public/depth/${name}.webp`]);
}
await browser.close(); server.close();
