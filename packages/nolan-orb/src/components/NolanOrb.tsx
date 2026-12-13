"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import * as THREE from "three";
import { Canvas, useFrame, type RootState } from "@react-three/fiber";
import { EffectComposer, Bloom, ChromaticAberration } from "@react-three/postprocessing";
import { BlendFunction } from "postprocessing";
import { PLASMA_CORE_FRAGMENT, PLASMA_CORE_VERTEX } from "../shaders/plasmaCore.glsl";
import { ORBITAL_RING_FRAGMENT, ORBITAL_RING_VERTEX } from "../shaders/orbitalRings.glsl";
import { PARTICLE_FIELD_FRAGMENT, PARTICLE_FIELD_VERTEX } from "../shaders/particleField.glsl";
import { AudioBands, createEmptyAudioBands, HydrogenProfile, NolanVisualState, OrbitingWorkerNode } from "../types";
import type { NolanAudioEngine } from "../audio/pcmWorklet";

export interface NolanOrbProps {
  state: NolanVisualState;
  workers?: OrbitingWorkerNode[];
  audioEngine?: NolanAudioEngine | null;
  audioBandsRef?: React.MutableRefObject<AudioBands>;
  particleCount?: number;
  toolPulseTimestamp?: number;
  className?: string;
}

const PROFILE_COLORS: Record<HydrogenProfile, string> = {
  "hydrogen-browser": "#38BDF8",
  "hydrogen-dev": "#FFF2CC",
  "hydrogen-intel": "#FFAE00",
  "hydrogen-ops": "#FF7A1A",
};

/** Deterministic mulberry32 PRNG for reproducible particle cloud geometry */
function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a |= 0;
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

interface SceneProps {
  state: NolanVisualState;
  workers: OrbitingWorkerNode[];
  audioEngine?: NolanAudioEngine | null;
  audioBandsRef: React.MutableRefObject<AudioBands>;
  particleCount: number;
  reducedMotion: boolean;
  toolPulseTimestamp: number;
}

function NeuralSphereScene({
  state,
  workers,
  audioEngine,
  audioBandsRef,
  particleCount,
  reducedMotion,
  toolPulseTimestamp,
}: SceneProps) {
  const coreMatRef = useRef<THREE.ShaderMaterial | null>(null);
  const particleMatRef = useRef<THREE.ShaderMaterial | null>(null);
  const ringMatsRef = useRef<(THREE.ShaderMaterial | null)[]>([null, null, null, null]);
  const ringGroupRefs = useRef<(THREE.Mesh | null)[]>([null, null, null, null]);
  const workerInstancedRef = useRef<THREE.InstancedMesh | null>(null);
  const bloomRef = useRef<{ intensity: number } | null>(null);
  const dummyObj = useMemo(() => new THREE.Object3D(), []);
  const tmpColor = useMemo(() => new THREE.Color(), []);
  const chromaticOffset = useMemo(() => new THREE.Vector2(0.0008, 0.0008), []);

  // Smoothed state transition scalars (mutated in useFrame, zero React re-renders)
  const animStateRef = useRef({
    energy: 0.15,
    inspectMix: 0.0,
    alertMix: 0.0,
    listenShimmer: 0.0,
    contract: 0.0,
    rotSpeed: 0.2,
    toolSpike: 0.0,
    lastToolTs: 0,
  });

  // Geometries + deterministic seeded particle buffer (disposed on unmount)
  const coreGeometry = useMemo(() => new THREE.IcosahedronGeometry(1.0, 4), []);
  const ringGeometries = useMemo(
    () => [
      new THREE.RingGeometry(1.22, 1.31, 96),
      new THREE.RingGeometry(1.42, 1.50, 96),
      new THREE.RingGeometry(1.64, 1.72, 128),
      new THREE.RingGeometry(1.88, 1.97, 128),
    ],
    []
  );
  const workerGeometry = useMemo(() => new THREE.OctahedronGeometry(0.085, 2), []);
  const workerMaterial = useMemo(
    () =>
      new THREE.MeshBasicMaterial({
        color: "#ffffff",
        transparent: true,
        opacity: 0.95,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      }),
    []
  );

  const particleGeometry = useMemo(() => {
    const count = reducedMotion ? Math.min(particleCount, 1500) : particleCount;
    const rng = mulberry32(20261122);
    const positions = new Float32Array(count * 3);
    const seeds = new Float32Array(count);
    const layers = new Float32Array(count);
    const phases = new Float32Array(count);

    for (let i = 0; i < count; i++) {
      // Fibonacci sphere + filament shells between radius 1.15 and 2.55
      const u = rng() * 2 - 1;
      const theta = rng() * Math.PI * 2;
      const sqrtOneMinusU2 = Math.sqrt(Math.max(0, 1 - u * u));
      const layer = Math.pow(rng(), 0.7);
      const r = 1.12 + layer * 1.48;

      positions[i * 3] = r * sqrtOneMinusU2 * Math.cos(theta);
      positions[i * 3 + 1] = r * u;
      positions[i * 3 + 2] = r * sqrtOneMinusU2 * Math.sin(theta);

      seeds[i] = rng();
      layers[i] = layer;
      phases[i] = rng() * Math.PI * 2;
    }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geo.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));
    geo.setAttribute("aLayer", new THREE.BufferAttribute(layers, 1));
    geo.setAttribute("aPhase", new THREE.BufferAttribute(phases, 1));
    return geo;
  }, [particleCount, reducedMotion]);

  const coreUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uBass: { value: 0 },
      uMid: { value: 0 },
      uStateEnergy: { value: 0.15 },
      uSeed: { value: 1.618 },
      uInspectMix: { value: 0 },
      uAlertMix: { value: 0 },
      uListenShimmer: { value: 0 },
    }),
    []
  );

  const particleUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uBass: { value: 0 },
      uMid: { value: 0 },
      uTreble: { value: 0 },
      uStateSpeed: { value: 0.2 },
      uContract: { value: 0 },
      uPixelRatio: { value: typeof window !== "undefined" ? Math.min(window.devicePixelRatio, 2) : 1 },
      uInspectMix: { value: 0 },
      uAlertMix: { value: 0 },
      uListenShimmer: { value: 0 },
    }),
    []
  );

  const ringConfigs = useMemo(
    () => [
      { dashCount: 6, speed: 0.18, opacity: 0.72, phaseOffset: 0.0, tilt: [0.55, 0.2, 0] as [number, number, number], dir: 1 },
      { dashCount: 10, speed: 0.26, opacity: 0.62, phaseOffset: 0.35, tilt: [-0.7, 0.45, 0.3] as [number, number, number], dir: -1 },
      { dashCount: 16, speed: 0.14, opacity: 0.54, phaseOffset: 0.7, tilt: [0.35, -0.8, 0.6] as [number, number, number], dir: 1 },
      { dashCount: 24, speed: 0.22, opacity: 0.46, phaseOffset: 0.15, tilt: [-0.25, 0.9, -0.5] as [number, number, number], dir: -1 },
    ],
    []
  );

  const ringUniformsList = useMemo(
    () =>
      ringConfigs.map((cfg) => ({
        uTime: { value: 0 },
        uDashCount: { value: cfg.dashCount },
        uSpeed: { value: cfg.speed },
        uEnergy: { value: 0.2 },
        uInspectMix: { value: 0 },
        uAlertMix: { value: 0 },
        uOpacity: { value: cfg.opacity },
        uPhaseOffset: { value: cfg.phaseOffset },
      })),
    [ringConfigs]
  );

  // Explicit GPU resource disposal split by lifetime so particle rebuilds never dispose core/rings
  useEffect(() => {
    return () => {
      coreGeometry.dispose();
      ringGeometries.forEach((g) => g.dispose());
      workerGeometry.dispose();
      workerMaterial.dispose();
      coreMatRef.current?.dispose();
      particleMatRef.current?.dispose();
      ringMatsRef.current.forEach((m) => m?.dispose());
    };
  }, [coreGeometry, ringGeometries, workerGeometry, workerMaterial]);

  useEffect(() => {
    return () => {
      particleGeometry.dispose();
    };
  }, [particleGeometry]);

  // Max 16 concurrent orbiting Hydrogen worker nodes via single InstancedMesh draw call
  const MAX_WORKERS = 16;
  // Memoized outside useFrame to keep zero allocations on the 60-120 FPS hot path
  const activeWorkers = useMemo(
    () => workers.filter((w) => w.status !== "COMPLETED" && w.status !== "FAILED").slice(0, MAX_WORKERS),
    [workers]
  );

  useFrame((rootState, delta) => {
    const dt = Math.min(delta, 0.05);
    const t = reducedMotion ? rootState.clock.elapsedTime * 0.15 : rootState.clock.elapsedTime;
    const anim = animStateRef.current;

    // 1. Sample live Web Audio FFT bands directly into mutable ref (zero React re-renders!)
    const bands = audioBandsRef.current;
    if (audioEngine) {
      audioEngine.sampleBands(bands, state === "LISTENING" ? "mic" : "playback");
    } else if (state === "SPEAKING") {
      // Gentle synthetic formant modulation when previewing SPEAKING state without live mic
      bands.bass = 0.35 + Math.sin(t * 7.2) * 0.22 + Math.sin(t * 3.1) * 0.12;
      bands.mid = 0.42 + Math.sin(t * 11.4) * 0.24;
      bands.treble = 0.30 + Math.cos(t * 15.8) * 0.20;
      bands.rms = (bands.bass + bands.mid + bands.treble) / 3;
      bands.transientPeak = Math.max(bands.transientPeak * 0.92, bands.treble);
    } else if (state === "LISTENING") {
      bands.bass = 0.14 + Math.sin(t * 3.0) * 0.06;
      bands.mid = 0.12;
      bands.treble = 0.10;
      bands.rms = 0.14;
      bands.transientPeak *= 0.92;
    } else {
      bands.bass *= 0.92;
      bands.mid *= 0.92;
      bands.treble *= 0.92;
      bands.rms *= 0.92;
      bands.transientPeak *= 0.92;
    }

    // 2. Smoothly lerp visual state machine parameters
    const energyMap: Record<NolanVisualState, number> = {
      SPEAKING: 1.0,
      THINKING: 0.85,
      DISPATCHED_LOCAL: 0.72,
      INSPECTING_PAGE: 0.78,
      APPROVAL_REQUIRED: 0.92,
      LISTENING: 0.45,
      IDLE: 0.15,
    };
    const speedMap: Record<NolanVisualState, number> = {
      THINKING: 1.55,
      DISPATCHED_LOCAL: 1.25,
      SPEAKING: 0.85,
      INSPECTING_PAGE: 0.65,
      APPROVAL_REQUIRED: 1.15,
      LISTENING: 0.2,
      IDLE: 0.2,
    };
    const targetEnergy = energyMap[state] ?? 0.15;
    const targetInspect = state === "INSPECTING_PAGE" ? 1.0 : 0.0;
    const targetAlert = state === "APPROVAL_REQUIRED" ? 1.0 : 0.0;
    const targetListen = state === "LISTENING" ? 1.0 : 0.0;
    const targetSpeed = speedMap[state] ?? 0.2;

    const k = Math.min(1, dt * 5.0);
    anim.energy += (targetEnergy - anim.energy) * k;
    anim.inspectMix += (targetInspect - anim.inspectMix) * k;
    anim.alertMix += (targetAlert - anim.alertMix) * k;
    anim.listenShimmer += (targetListen - anim.listenShimmer) * k;
    anim.contract += ((state === "LISTENING" ? 1.0 : 0.0) - anim.contract) * k;
    anim.rotSpeed += (targetSpeed - anim.rotSpeed) * k;

    if (toolPulseTimestamp > anim.lastToolTs) {
      anim.lastToolTs = toolPulseTimestamp;
      anim.toolSpike = 1.0;
    }
    anim.toolSpike *= Math.pow(0.18, dt);

    // 3. Push uniforms directly to Pass 1 (Plasma Core)
    if (coreMatRef.current) {
      const u = coreMatRef.current.uniforms;
      u.uTime.value = t;
      u.uBass.value = bands.bass;
      u.uMid.value = bands.mid;
      u.uStateEnergy.value = anim.energy;
      u.uInspectMix.value = anim.inspectMix;
      u.uAlertMix.value = anim.alertMix;
      u.uListenShimmer.value = anim.listenShimmer;
    }

    // 4. Push uniforms & counter-rotation to Pass 2 (4 Orbital Circuit Shells)
    ringConfigs.forEach((cfg, i) => {
      const mesh = ringGroupRefs.current[i];
      const mat = ringMatsRef.current[i];
      if (mesh) {
        // During INSPECTING_PAGE, smoothly lock/align concentric shells into a flat scan plane
        const targetRx = cfg.tilt[0] * (1 - anim.inspectMix * 0.85);
        const targetRy = cfg.tilt[1] * (1 - anim.inspectMix * 0.85);
        mesh.rotation.x += (targetRx - mesh.rotation.x) * k;
        mesh.rotation.y += (targetRy - mesh.rotation.y) * k;
        mesh.rotation.z += cfg.dir * dt * anim.rotSpeed * (0.65 + i * 0.22) * (reducedMotion ? 0.1 : 1.0);

        const ringScale = 1.0 - anim.contract * (0.09 - i * 0.015) + bands.bass * 0.08;
        mesh.scale.setScalar(ringScale);
      }
      if (mat) {
        mat.uniforms.uTime.value = t;
        mat.uniforms.uEnergy.value = anim.energy + bands.rms * 0.5 + anim.toolSpike * 0.5;
        mat.uniforms.uInspectMix.value = anim.inspectMix;
        mat.uniforms.uAlertMix.value = anim.alertMix;
      }
    });

    // 5. Push uniforms to Pass 3 (Filament Particle Cloud)
    if (particleMatRef.current) {
      const u = particleMatRef.current.uniforms;
      u.uTime.value = t;
      u.uBass.value = bands.bass;
      u.uMid.value = bands.mid;
      u.uTreble.value = bands.treble;
      u.uStateSpeed.value = anim.rotSpeed;
      u.uContract.value = anim.contract;
      u.uInspectMix.value = anim.inspectMix;
      u.uAlertMix.value = anim.alertMix;
      u.uListenShimmer.value = anim.listenShimmer;
    }

    // 6. Phase 4 Multi-Agent Visual Choreography: Orbiting Hydrogen Worker Nodes (zero-alloc hot path)
    const inst = workerInstancedRef.current;
    if (inst) {
      inst.count = activeWorkers.length;
      for (let i = 0; i < activeWorkers.length; i++) {
        const w = activeWorkers[i];
        const angle = t * (0.9 + (i % 3) * 0.35) + (i * Math.PI * 2) / Math.max(1, activeWorkers.length);
        const orbitR = 2.05 + (i % 2) * 0.34;
        const elev = Math.sin(angle * 1.5 + i) * 0.55;
        dummyObj.position.set(Math.cos(angle) * orbitR, elev, Math.sin(angle) * orbitR);
        const pulse = w.status === "TOOL_CALLED" ? 1.45 + Math.sin(t * 14) * 0.25 : w.status === "WAITING_APPROVAL" ? 1.6 : 1.0;
        dummyObj.scale.setScalar(pulse);
        dummyObj.rotation.set(t * 1.4, t * 1.1, 0);
        dummyObj.updateMatrix();
        inst.setMatrixAt(i, dummyObj.matrix);

        const hex = w.status === "WAITING_APPROVAL" ? "#FF3B1F" : PROFILE_COLORS[w.profile] || "#FFAE00";
        tmpColor.set(hex);
        inst.setColorAt(i, tmpColor);
      }
      inst.instanceMatrix.needsUpdate = true;
      if (inst.instanceColor) inst.instanceColor.needsUpdate = true;
    }

    // 7. Pass 4 Dynamic Bloom transient peak
    if (bloomRef.current) {
      bloomRef.current.intensity = 1.15 + bands.transientPeak * 0.95 + anim.toolSpike * 0.75 + anim.alertMix * 0.45;
    }
  });

  return (
    <>
      {/* Layer 1: Incandescent Plasma Core */}
      <mesh geometry={coreGeometry}>
        <shaderMaterial
          ref={coreMatRef}
          vertexShader={PLASMA_CORE_VERTEX}
          fragmentShader={PLASMA_CORE_FRAGMENT}
          uniforms={coreUniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </mesh>

      {/* Layer 2: 4 Counter-Rotating Orbital Circuit Shells */}
      {ringGeometries.map((geo, idx) => (
        <mesh
          key={idx}
          ref={(el) => {
            ringGroupRefs.current[idx] = el;
          }}
          geometry={geo}
        >
          <shaderMaterial
            ref={(el) => {
              ringMatsRef.current[idx] = el;
            }}
            vertexShader={ORBITAL_RING_VERTEX}
            fragmentShader={ORBITAL_RING_FRAGMENT}
            uniforms={ringUniformsList[idx]}
            transparent
            depthWrite={false}
            side={THREE.DoubleSide}
            blending={THREE.AdditiveBlending}
          />
        </mesh>
      ))}

      {/* Layer 2b: Dynamic Orbiting Hydrogen Worker Nodes (InstancedMesh) */}
      <instancedMesh ref={workerInstancedRef} args={[workerGeometry, workerMaterial, MAX_WORKERS]} count={0} />

      {/* Layer 3: Volumetric Amber Filament Particle Cloud */}
      <points geometry={particleGeometry}>
        <shaderMaterial
          ref={particleMatRef}
          vertexShader={PARTICLE_FIELD_VERTEX}
          fragmentShader={PARTICLE_FIELD_FRAGMENT}
          uniforms={particleUniforms}
          transparent
          depthWrite={false}
          blending={THREE.AdditiveBlending}
        />
      </points>

      {/* Layer 4: Holographic Bloom + Subtle Chromatic Aberration */}
      <EffectComposer multisampling={0}>
        <Bloom
          ref={bloomRef as never}
          mipmapBlur
          luminanceThreshold={0.2}
          intensity={1.25}
          radius={0.72}
        />
        <ChromaticAberration
          blendFunction={BlendFunction.NORMAL}
          offset={chromaticOffset}
          radialModulation={false}
          modulationOffset={0.15}
        />
      </EffectComposer>
    </>
  );
}

export function NolanOrb({
  state,
  workers = [],
  audioEngine = null,
  audioBandsRef,
  particleCount = 28000,
  toolPulseTimestamp = 0,
  className = "",
}: NolanOrbProps) {
  const internalBandsRef = useRef<AudioBands>(createEmptyAudioBands());
  const bandsRef = audioBandsRef || internalBandsRef;
  const [contextLost, setContextLost] = useState(false);
  const [reducedMotion, setReducedMotion] = useState(false);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setReducedMotion(mq.matches);
    const handler = (ev: MediaQueryListEvent) => setReducedMotion(ev.matches);
    mq.addEventListener("change", handler);
    return () => mq.removeEventListener("change", handler);
  }, []);

  return (
    <div className={`relative w-full h-full ${className}`} aria-label={`Nolan holographic neural sphere, state ${state}`}>
      {/* Keep Canvas mounted during context loss so webglcontextrestored can fire and recover */}
      <Canvas
        dpr={[1, 2]}
        camera={{ position: [0, 0, 5.4], fov: 42 }}
        gl={{ alpha: true, antialias: true, powerPreference: "high-performance" }}
        onCreated={({ gl }: RootState) => {
          const canvas = gl.domElement;
          canvas.addEventListener("webglcontextlost", (e: Event) => {
            e.preventDefault();
            setContextLost(true);
          });
          canvas.addEventListener("webglcontextrestored", () => setContextLost(false));
        }}
      >
        <NeuralSphereScene
          state={state}
          workers={workers}
          audioEngine={audioEngine}
          audioBandsRef={bandsRef}
          particleCount={particleCount}
          reducedMotion={reducedMotion}
          toolPulseTimestamp={toolPulseTimestamp}
        />
      </Canvas>
      {contextLost && (
        <div className="absolute inset-0 flex items-center justify-center rounded-2xl bg-black/80 border border-amber-500/30 p-6">
          <div className="text-center space-y-2">
            <div className="w-16 h-16 mx-auto rounded-full bg-amber-500/20 border border-amber-400/60 shadow-[0_0_32px_rgba(255,149,0,0.45)]" />
            <p className="text-xs font-mono text-amber-300">WebGL context paused · Waiting for GPU restore</p>
          </div>
        </div>
      )}
    </div>
  );
}
