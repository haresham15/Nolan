/**
 * Layer 2: Orbital Circuit Shells GLSL Shaders
 * Renders concentric segmented arcs, dashed radial UV patterns, circuit-like spokes,
 * and an outward amber-cyan scan sweep during INSPECTING_PAGE.
 */
export const ORBITAL_RING_VERTEX = /* glsl */ `
  varying vec2 vUv;
  varying vec3 vPos;

  void main() {
    vUv = uv;
    vPos = position;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

export const ORBITAL_RING_FRAGMENT = /* glsl */ `
  uniform float uTime;
  uniform float uDashCount;
  uniform float uSpeed;
  uniform float uEnergy;
  uniform float uInspectMix;
  uniform float uAlertMix;
  uniform float uOpacity;
  uniform float uPhaseOffset;

  varying vec2 vUv;
  varying vec3 vPos;

  void main() {
    float angle = atan(vPos.y, vPos.x);
    float normAngle = (angle + 3.14159265) / 6.2831853;
    float radial = length(vPos.xy);

    // Primary circuit dash pattern + fine micro-ticks (smoothstep, zero hard branches)
    float seg = fract(normAngle * uDashCount + uTime * uSpeed + uPhaseOffset);
    float dash = smoothstep(0.08, 0.16, seg) * (1.0 - smoothstep(0.62, 0.72, seg));

    float microTick = smoothstep(0.45, 0.5, fract(normAngle * (uDashCount * 4.0) - uTime * uSpeed * 0.5));
    float radialBand = smoothstep(0.0, 0.18, vUv.y) * (1.0 - smoothstep(0.82, 1.0, vUv.y));

    float circuitMask = clamp(dash * 0.85 + microTick * 0.28, 0.0, 1.0) * radialBand;

    // Inspection outward scan-ring wave
    float scanWave = smoothstep(0.75, 1.0, sin(radial * 8.0 - uTime * 6.0) * 0.5 + 0.5) * uInspectMix;

    vec3 warmAmber = vec3(1.0, 0.62, 0.08);
    vec3 goldHighlight = vec3(1.0, 0.94, 0.78);
    vec3 inspectCyan = vec3(0.22, 0.78, 0.98);
    vec3 alertRed = vec3(1.0, 0.24, 0.12);

    vec3 col = mix(warmAmber, goldHighlight, clamp(uEnergy * 0.65 + microTick * 0.2, 0.0, 1.0));
    col = mix(col, inspectCyan, clamp(uInspectMix * 0.7 + scanWave * 0.5, 0.0, 1.0));
    col = mix(col, alertRed, uAlertMix * 0.85);

    float alpha = clamp((circuitMask + scanWave * 0.45) * uOpacity * (0.75 + uEnergy * 0.35), 0.0, 1.0);
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), alpha);
  }
`;
