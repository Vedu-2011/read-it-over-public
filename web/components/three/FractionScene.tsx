"use client";
import { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { SVGLoader } from "three/examples/jsm/loaders/SVGLoader.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import glyphs from "./glyphs.json";
import { CAMERA_FOV, CAMERA_Z, PART_HOME, PART_SPLIT, fracState, type PartId } from "@/lib/motion/fracState";

const UNITS_PER_EM = glyphs.unitsPerEm;
const loader = new SVGLoader();

/** An extruded, softly bevelled glyph from Lexend SemiBold (the headline face), centered on its own middle. */
function glyphGeometry(ch: "4" | "?") {
  const g = glyphs.glyphs[ch];
  const data = loader.parse(`<svg xmlns="http://www.w3.org/2000/svg"><path d="${g.d}"/></svg>`);
  const shapes = data.paths.flatMap((p) => SVGLoader.createShapes(p));
  const geo = new THREE.ExtrudeGeometry(shapes, {
    depth: 150,
    bevelEnabled: true,
    bevelThickness: 46,
    bevelSize: 30,
    bevelSegments: 10,
    curveSegments: 18,
  });
  geo.scale(1 / UNITS_PER_EM, 1 / UNITS_PER_EM, 1 / UNITS_PER_EM);
  geo.computeBoundingBox();
  const c = new THREE.Vector3();
  geo.boundingBox!.getCenter(c);
  geo.translate(-c.x, -c.y, -c.z);
  geo.computeVertexNormals();
  return geo;
}

/** Fine grain so the clay is not a perfect plastic. */
function grainTexture() {
  const size = 128;
  const data = new Uint8Array(size * size * 4);
  for (let i = 0; i < size * size; i++) {
    const v = 150 + Math.floor(Math.random() * 70);
    data.set([v, v, v, 255], i * 4);
  }
  const t = new THREE.DataTexture(data, size, size);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.repeat.set(3, 3);
  t.needsUpdate = true;
  return t;
}

/** Lights the clay from a small studio room. Attached to the scene as an object, so React owns it, not an effect. */
function Environment() {
  const gl = useThree((s) => s.gl);
  const env = useMemo(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const target = pmrem.fromScene(new RoomEnvironment(), 0.04);
    pmrem.dispose();
    return target;
  }, [gl]);
  useEffect(() => () => env.dispose(), [env]);
  return <primitive object={env.texture} attach="environment" />;
}

const ease = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2);

function Fraction({ only, still }: { only?: PartId[]; still?: boolean }) {
  const group = useRef<THREE.Group>(null);
  const parts = useRef<Record<PartId, THREE.Mesh | null>>({ top: null, bar: null, bot: null, q: null });
  const four = useMemo(() => glyphGeometry("4"), []);
  const question = useMemo(() => glyphGeometry("?"), []);
  const bar = useMemo(() => {
    const g = new THREE.CapsuleGeometry(0.052, 0.62, 10, 24);
    g.rotateZ(Math.PI / 2);
    return g;
  }, []);
  const grain = useMemo(() => grainTexture(), []);
  const clay = useMemo(
    () => new THREE.MeshPhysicalMaterial({
      color: "#1b33d1", roughness: 0.36, roughnessMap: grain, bumpMap: grain, bumpScale: 0.6,
      clearcoat: 1, clearcoatRoughness: 0.22, sheen: 0.55, sheenColor: new THREE.Color("#ff9a66"), sheenRoughness: 0.45,
    }),
    [grain],
  );
  const hot = useMemo(
    () => new THREE.MeshPhysicalMaterial({
      color: "#ff5b2e", roughness: 0.4, roughnessMap: grain, bumpMap: grain, bumpScale: 0.6,
      clearcoat: 1, clearcoatRoughness: 0.2, sheen: 1, sheenColor: new THREE.Color("#ffd2b8"), sheenRoughness: 0.4,
    }),
    [grain],
  );
  const lean = useRef({ x: 0, y: 0 });

  useFrame((state, dt) => {
    const t = state.clock.elapsedTime;
    const s = ease(Math.min(1, Math.max(0, fracState.split)));
    const wob = Math.sin(s * Math.PI);
    (Object.keys(PART_HOME) as PartId[]).forEach((id, k) => {
      const m = parts.current[id];
      if (!m) return;
      const a = PART_HOME[id], b = PART_SPLIT[id];
      m.position.x = a.x + (b.x - a.x) * s;
      // while the file's order is showing, each part keeps drifting on its own so the moment never freezes
      const drift = still ? 0 : s;
      const ph = t * (1.1 + k * 0.23) + k * 1.7;
      m.position.y = a.y + (b.y - a.y) * s + wob * 0.18 * (k % 2 ? 1 : -1) + Math.sin(ph) * 0.07 * drift;
      m.position.x += Math.cos(ph * 0.7) * 0.035 * drift;
      m.rotation.z = wob * (k % 2 ? 0.35 : -0.28) + Math.sin(ph * 0.8) * 0.16 * drift;
      m.rotation.x = wob * 0.4;
      m.rotation.y = Math.sin(ph * 0.6) * 0.5 * drift;
      const visible = id === "q" ? s : id === "bar" ? 1 - s : 1;
      m.scale.setScalar(Math.max(0.0001, visible));
      if (still && id === "q") { m.position.set(0, 0, 0); m.rotation.set(0, 0, 0); m.scale.setScalar(1); }
    });
    const g = group.current;
    if (!g) return;
    if (still) { g.rotation.set(0.08, -0.22, 0); g.position.y = 0; return; }
    // lean toward the pointer, then a slow drift
    const k = 1 - Math.pow(0.002, dt);
    lean.current.x += (fracState.leanX - lean.current.x) * k;
    lean.current.y += (fracState.leanY - lean.current.y) * k;
    g.rotation.y = lean.current.x * 0.45 + Math.sin(t * 0.55) * 0.12;
    g.rotation.x = -lean.current.y * 0.3 + Math.sin(t * 0.4 + 1) * 0.06;
    g.rotation.z = Math.sin(t * 0.33) * 0.04;
    g.position.y = Math.sin(t * 0.8) * 0.035;
    g.scale.setScalar(1 - fracState.press * 0.06);
  });

  const show = (id: PartId) => !only || only.includes(id);
  return (
    <group ref={group}>
      <mesh ref={(m) => { parts.current.top = m; }} geometry={four} material={clay} visible={show("top")} />
      <mesh ref={(m) => { parts.current.bar = m; }} geometry={bar} material={clay} visible={show("bar")} />
      <mesh ref={(m) => { parts.current.bot = m; }} geometry={four} material={clay} visible={show("bot")} />
      <mesh ref={(m) => { parts.current.q = m; }} geometry={question} material={hot} visible={show("q")} />
    </group>
  );
}

/** Tells the stage the first frame is drawn, so it can swap the still image out without a flash. */
function FirstFrame({ onReady }: { onReady?: () => void }) {
  const done = useRef(false);
  useFrame(() => {
    if (done.current) return;
    done.current = true;
    requestAnimationFrame(() => onReady?.());
  });
  return null;
}

export default function FractionScene({ onReady, only, shot, moving = true }: { onReady?: () => void; only?: PartId[]; shot?: boolean; moving?: boolean }) {
  return (
    <Canvas
      frameloop={moving ? "always" : "never"}
      dpr={[1, 2]}
      scene={{ environmentIntensity: 0.32 }}
      camera={{ position: [0, 0, CAMERA_Z], fov: CAMERA_FOV }}
      gl={{ antialias: true, alpha: true, preserveDrawingBuffer: !!shot, powerPreference: "high-performance" }}
      style={{ width: "100%", height: "100%" }}
      aria-hidden="true"
    >
      <Environment />
      <ambientLight intensity={0.12} color="#fff1e6" />
      <directionalLight position={[-2.5, 3, 4]} intensity={2.1} color="#fff4ea" />
      <directionalLight position={[3, 1.5, -3]} intensity={5.5} color="#ffab7a" />
      <directionalLight position={[-3, -2, -2.5]} intensity={2.4} color="#ffc9a8" />
      <pointLight position={[0, -2, 2]} intensity={2} color="#ffd8bf" />
      <Fraction only={only} still={shot} />
      <FirstFrame onReady={onReady} />
    </Canvas>
  );
}
