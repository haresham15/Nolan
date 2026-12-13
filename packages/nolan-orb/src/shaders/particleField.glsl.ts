/**
 * Layer 3: Volumetric Filament Particle Cloud GLSL Shaders (20,000 - 35,000 GPU particles)
 * Vertex displacement driven by mid/high speech formants (300 Hz - 4 kHz) for streaking
 * amber sparks (#FF6A00 -> #FFF2CC) with THREE.AdditiveBlending.
 */
export const PARTICLE_FIELD_VERTEX = /* glsl */ `
  attribute float aSeed;
  attribute float aLayer;
  attribute float aPhase;

  uniform float uTime;
  uniform float uBass;
  uniform float uMid;
  uniform float uTreble;
  uniform float uStateSpeed;
  uniform float uContract;
  uniform float uPixelRatio;

  varying float vIntensity;
  varying float vSeed;

  void main() {
    vec3 basePos = position;
    float radius = length(basePos);
    vec3 dir = normalize(basePos);

    // Tangential orbital swirl + curl-like harmonic filament streaks
    float swirlAngle = uTime * (0.14 + uStateSpeed * 0.45) * (0.6 + aLayer * 0.8) + aPhase;
    float cs = cos(swirlAngle * 0.25);
    float sn = sin(swirlAngle * 0.25);
    vec3 rotated = vec3(
      basePos.x * cs - basePos.z * sn,
      basePos.y,
      basePos.x * sn + basePos.z * cs
    );

    // Mid/High speech formants drive radial filament bursts
    float formantWave = sin(aPhase * 5.0 + uTime * (2.2 + uMid * 4.5));
    float burst = (uMid * 0.42 + uTreble * 0.58) * (0.4 + aLayer * 0.9) * (0.6 + 0.4 * formantWave);
    float contractScale = 1.0 - uContract * 0.16 + uBass * 0.12;

    vec3 finalPos = rotated * contractScale + dir * burst;

    vec4 mvPos = modelViewMatrix * vec4(finalPos, 1.0);
    float distScale = clamp(3.6 / max(0.8, -mvPos.z), 0.5, 2.5);
    gl_PointSize = (1.5 + aSeed * 2.1 + uTreble * 2.4) * distScale * uPixelRatio;

    vIntensity = clamp(0.35 + aLayer * 0.45 + uMid * 0.35 + uTreble * 0.4, 0.0, 1.0);
    vSeed = aSeed;
    gl_Position = projectionMatrix * mvPos;
  }
`;

export const PARTICLE_FIELD_FRAGMENT = /* glsl */ `
  uniform float uInspectMix;
  uniform float uAlertMix;
  uniform float uListenShimmer;

  varying float vIntensity;
  varying float vSeed;

  void main() {
    vec2 uv = gl_PointCoord - vec2(0.5);
    float d = length(uv);
    float softDisc = 1.0 - smoothstep(0.08, 0.5, d);

    vec3 sparkOrange = vec3(1.0, 0.415, 0.0);    // #FF6A00
    vec3 goldAmber = vec3(1.0, 0.72, 0.14);      // #FFB824
    vec3 hotWhite = vec3(1.0, 0.95, 0.82);       // #FFF2CC
    vec3 inspectCyan = vec3(0.22, 0.78, 0.98);
    vec3 alertRed = vec3(1.0, 0.23, 0.12);

    vec3 col = mix(sparkOrange, goldAmber, smoothstep(0.2, 0.8, vSeed));
    col = mix(col, hotWhite, smoothstep(0.65, 1.0, vIntensity + uListenShimmer * 0.3));
    col = mix(col, inspectCyan, uInspectMix * smoothstep(0.4, 0.9, vSeed));
    col = mix(col, alertRed, uAlertMix * 0.8);

    float alpha = clamp(softDisc * vIntensity * 0.68, 0.0, 1.0);
    gl_FragColor = vec4(clamp(col, 0.0, 1.0), alpha);
  }
`;
