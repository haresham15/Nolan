/**
 * Layer 1: Plasma Core GLSL Shaders
 * Deterministic seeded 3D Simplex/Curl noise displacement + incandescent amber/gold nucleus
 * (#FFF2CC -> #FFAE00 -> #FF9500) with Fresnel rim glow, cyan inspection tint, and
 * reddish-orange (#FF3B1F) HITL approval alert pulse.
 */
export const PLASMA_CORE_VERTEX = /* glsl */ `
  uniform float uTime;
  uniform float uBass;
  uniform float uMid;
  uniform float uStateEnergy;
  uniform float uSeed;

  varying vec3 vNormal;
  varying vec3 vViewPos;
  varying float vNoise;

  // Deterministic 3D hash-based value noise (seeded)
  vec3 hash33(vec3 p) {
    p = fract(p * vec3(443.8975, 397.2973, 491.1871) + uSeed);
    p += dot(p.zxy, p.yxz + 19.19);
    return fract(vec3(p.x * p.y, p.y * p.z, p.z * p.x)) * 2.0 - 1.0;
  }

  float simplex3d(vec3 p) {
    vec3 i = floor(p);
    vec3 f = fract(p);
    vec3 u = f * f * (3.0 - 2.0 * f);

    float n000 = dot(hash33(i + vec3(0.0, 0.0, 0.0)), f - vec3(0.0, 0.0, 0.0));
    float n100 = dot(hash33(i + vec3(1.0, 0.0, 0.0)), f - vec3(1.0, 0.0, 0.0));
    float n010 = dot(hash33(i + vec3(0.0, 1.0, 0.0)), f - vec3(0.0, 1.0, 0.0));
    float n110 = dot(hash33(i + vec3(1.0, 1.0, 0.0)), f - vec3(1.0, 1.0, 0.0));
    float n001 = dot(hash33(i + vec3(0.0, 0.0, 1.0)), f - vec3(0.0, 0.0, 1.0));
    float n101 = dot(hash33(i + vec3(1.0, 0.0, 1.0)), f - vec3(1.0, 0.0, 1.0));
    float n011 = dot(hash33(i + vec3(0.0, 1.0, 1.0)), f - vec3(0.0, 1.0, 1.0));
    float n111 = dot(hash33(i + vec3(1.0, 1.0, 1.0)), f - vec3(1.0, 1.0, 1.0));

    float nx00 = mix(n000, n100, u.x);
    float nx10 = mix(n010, n110, u.x);
    float nx01 = mix(n001, n101, u.x);
    float nx11 = mix(n011, n111, u.x);
    float nxy0 = mix(nx00, nx10, u.y);
    float nxy1 = mix(nx01, nx11, u.y);
    return mix(nxy0, nxy1, u.z);
  }

  float fbm(vec3 p) {
    float val = 0.0;
    float amp = 0.52;
    for (int i = 0; i < 4; i++) {
      val += amp * simplex3d(p);
      p = p * 2.03 + vec3(0.17, -0.23, 0.13);
      amp *= 0.5;
    }
    return val;
  }

  void main() {
    vec3 dir = normalize(position);
    float t = uTime * (0.45 + uStateEnergy * 0.8);
    float n1 = fbm(dir * 2.4 + vec3(t * 0.4, -t * 0.3, t * 0.25));
    float n2 = fbm(dir * 4.5 - vec3(t * 0.6, t * 0.35, -t * 0.5));
    float combined = n1 * 0.7 + n2 * 0.3;

    // Bass fundamentals (80-250 Hz) expand and pulse the incandescent nucleus
    float breath = sin(uTime * 1.4) * 0.025;
    float bassScale = 1.0 + breath + uBass * 0.28 + uMid * 0.08;
    float disp = combined * (0.09 + uBass * 0.18 + uStateEnergy * 0.05);

    vec3 displaced = position * bassScale + normal * disp;
    vNoise = clamp(combined * 0.5 + 0.5, 0.0, 1.0);
    vNormal = normalize(normalMatrix * normal);

    vec4 mvPos = modelViewMatrix * vec4(displaced, 1.0);
    vViewPos = -mvPos.xyz;
    gl_Position = projectionMatrix * mvPos;
  }
`;

export const PLASMA_CORE_FRAGMENT = /* glsl */ `
  uniform float uTime;
  uniform float uBass;
  uniform float uInspectMix;
  uniform float uAlertMix;
  uniform float uListenShimmer;

  varying vec3 vNormal;
  varying vec3 vViewPos;
  varying float vNoise;

  void main() {
    vec3 N = normalize(vNormal);
    vec3 V = normalize(vViewPos);
    float ndotv = clamp(dot(N, V), 0.0, 1.0);
    float fresnel = pow(1.0 - ndotv, 2.6);

    // Core palette: incandescent #FFF2CC -> solar amber #FFAE00 -> deep amber #FF6A00
    vec3 coreWhite = vec3(1.0, 0.949, 0.80);
    vec3 solarAmber = vec3(1.0, 0.682, 0.0);
    vec3 deepAmber = vec3(1.0, 0.415, 0.0);
    vec3 inspectCyan = vec3(0.22, 0.74, 0.97);
    vec3 alertRedOrange = vec3(1.0, 0.23, 0.12);

    float coreMask = smoothstep(0.15, 0.88, vNoise + ndotv * 0.35);
    vec3 col = mix(deepAmber, solarAmber, smoothstep(0.1, 0.65, coreMask));
    col = mix(col, coreWhite, smoothstep(0.58, 0.95, coreMask + uBass * 0.25 + uListenShimmer * 0.2));

    // Fresnel holographic rim glow
    vec3 rimCol = mix(solarAmber, coreWhite, 0.45);
    rimCol = mix(rimCol, inspectCyan, uInspectMix);
    rimCol = mix(rimCol, alertRedOrange, uAlertMix);

    float alertPulse = 1.0 + uAlertMix * (0.35 * sin(uTime * 11.0) + 0.35);
    col = mix(col, alertRedOrange, uAlertMix * 0.62);
    col += rimCol * fresnel * (0.9 + uBass * 0.6) * alertPulse;

    float alpha = clamp(0.68 + fresnel * 0.32, 0.0, 1.0);
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), alpha);
  }
`;
