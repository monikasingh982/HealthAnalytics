
import { useEffect, useMemo, useRef } from 'react'
import { Canvas, useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import './ParticleMorph.css'

gsap.registerPlugin(ScrollTrigger)

const PARTICLE_COUNT = 8000

// Deterministic random values: every particle keeps the same identity.
function random(index, seed = 1) {
  const value = Math.sin(index * 127.1 + seed * 311.7) * 43758.5453
  return value - Math.floor(value)
}

function createShapes() {
  const dna = new Float32Array(PARTICLE_COUNT * 3)
  const cell = new Float32Array(PARTICLE_COUNT * 3)
  const brain = new Float32Array(PARTICLE_COUNT * 3)
  const network = new Float32Array(PARTICLE_COUNT * 3)
  const scatter = new Float32Array(PARTICLE_COUNT * 3)
  const seeds = new Float32Array(PARTICLE_COUNT)

  for (let i = 0; i < PARTICLE_COUNT; i++) {
    const p = i * 3
    const seed = random(i, 20)
    seeds[i] = seed
    // A different starting position for every particle.
    scatter[p] = (random(i, 21) - 0.5) * 9
    scatter[p + 1] = (random(i, 22) - 0.5) * 7
    scatter[p + 2] = (random(i, 23) - 0.5) * 7
    // DNA: two twisting strands with connecting rungs.
    const t = i / PARTICLE_COUNT
    const angle = t * Math.PI * 18
    const strand = i % 2 === 0 ? 0 : Math.PI
    const helixAngle = angle + strand

    const radius = 1.05
    dna[p] = Math.cos(helixAngle) * radius
    dna[p + 1] = (t - 0.5) * 4.1
    dna[p + 2] = Math.sin(helixAngle) * radius

    // Cell: spherical membrane with a denser inner region.
    const theta = random(i, 2) * Math.PI * 2
    const phi = Math.acos(2 * random(i, 3) - 1)
    const cellRadius = random(i, 4) > 0.23
      ? 1.45 * (0.88 + random(i, 5) * 0.12)
      : 0.2 + random(i, 6) * 0.75

    cell[p] = cellRadius * Math.sin(phi) * Math.cos(theta)
    cell[p + 1] = cellRadius * Math.cos(phi)
    cell[p + 2] = cellRadius * Math.sin(phi) * Math.sin(theta)

    // Brain-like silhouette: two connected, rounded lobes.
    const side = random(i, 7) > 0.5 ? 1 : -1
    const brainTheta = random(i, 8) * Math.PI * 2
    const brainPhi = Math.acos(2 * random(i, 9) - 1)
    const brainRadius = Math.cbrt(random(i, 10))

    brain[p] =
      side * 0.49 +
      Math.cos(brainTheta) *
      Math.sin(brainPhi) *
      brainRadius *
      0.83

    brain[p + 1] =
      Math.cos(brainPhi) * brainRadius * 1.05

    brain[p + 2] =
      Math.sin(brainTheta) *
      Math.sin(brainPhi) *
      brainRadius *
      0.9

    // Medical data structure: layered orbital rings and a central axis.
    const ring = Math.floor(random(i, 11) * 6)
    const dataAngle = random(i, 12) * Math.PI * 2
    const dataRadius = 0.48 + ring * 0.19
    const vertical = (random(i, 13) - 0.5) * 2.5

    network[p] = Math.cos(dataAngle) * dataRadius * 1.35
    network[p + 1] = vertical
    network[p + 2] = Math.sin(dataAngle) * dataRadius * 1.35
  }

  return { dna, cell, brain, network, seeds, scatter }
}

const vertexShader = `
  
uniform float uProgress;
uniform float uTime;
uniform float uPixelRatio;

attribute vec3 aDNA;
attribute vec3 aCell;
attribute vec3 aBrain;
attribute vec3 aNetwork;
attribute vec3 aScatter;
attribute float aSeed;

varying float vAlpha;
varying float vSeed;

vec3 smoothMorph(vec3 from, vec3 to, float t) {
  return mix(from, to, smoothstep(0.0, 1.0, t));
}

void main() {
  float progress = clamp(uProgress, 0.0, 1.0);

  // Divide the scroll journey into four scenes.
  float stage = min(progress * 4.0, 3.999);
  float stageIndex = floor(stage);
  float localProgress = fract(stage);

  vec3 from;
  vec3 to;

  if (stageIndex < 0.5) {
    from = aScatter;
    to = aDNA;
  } else if (stageIndex < 1.5) {
    from = aDNA;
    to = aCell;
  } else if (stageIndex < 2.5) {
    from = aCell;
    to = aBrain;
  } else {
    from = aBrain;
    to = aNetwork;
  }

  float delay = aSeed * 0.16;
  float t = clamp((localProgress - delay) / 0.84, 0.0, 1.0);

  vec3 position;

  if (stageIndex < 0.5) {
    // First scene: particles fly in and build DNA.
    position = smoothMorph(aScatter, aDNA, t);
  } else {
    // Later scenes: break apart, then assemble the next structure.
    float dissolve = smoothstep(0.0, 0.48, t);
    float assemble = smoothstep(0.48, 1.0, t);

    vec3 scattered = mix(from, aScatter, dissolve);
    position = mix(scattered, to, assemble);
  }

  // Tiny organic movement.
  position.x += sin(uTime * 0.6 + aSeed * 20.0) * 0.018;
  position.y += cos(uTime * 0.5 + aSeed * 16.0) * 0.018;

  vec4 viewPosition = modelViewMatrix * vec4(position, 1.0);

  gl_Position = projectionMatrix * viewPosition;

  float perspective = 7.0 / max(1.0, -viewPosition.z);

  gl_PointSize = clamp(
    2.4 * perspective * uPixelRatio,
    1.0,
    6.0
  );

  // Particles gradually become visible as the visitor enters.
  float entrance = smoothstep(0.0, 0.08, progress);

  vAlpha = entrance *
    (0.7 + 0.3 * sin(uTime * 1.5 + aSeed * 24.0));

  vSeed = aSeed;
}
`

const fragmentShader = `
  varying float vAlpha;
  varying float vSeed;

  void main() {
    vec2 point = gl_PointCoord - vec2(0.5);
    float distanceFromCenter = length(point);

    if (distanceFromCenter > 0.5) discard;

    float glow = 1.0 - smoothstep(0.05, 0.5, distanceFromCenter);

    vec3 deepRed = vec3(0.55, 0.025, 0.015);
    vec3 hotOrange = vec3(1.0, 0.27, 0.09);
    vec3 paleGlow = vec3(1.0, 0.62, 0.36);

    vec3 color = mix(deepRed, hotOrange, vSeed);
    color = mix(color, paleGlow, glow * 0.35);

    gl_FragColor = vec4(color, glow * vAlpha);
  }
`

function ParticleCloud({ materialRef }) {
  const shapes = useMemo(() => createShapes(), [])

  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry()

    geo.setAttribute(
      'position',
      new THREE.BufferAttribute(
        new Float32Array(PARTICLE_COUNT * 3),
        3,
      ),
    )

      geo.setAttribute('aDNA', new THREE.BufferAttribute(shapes.dna, 3))
      geo.setAttribute('aCell', new THREE.BufferAttribute(shapes.cell, 3))
      geo.setAttribute('aBrain', new THREE.BufferAttribute(shapes.brain, 3))
      geo.setAttribute('aNetwork', new THREE.BufferAttribute(shapes.network, 3))
      geo.setAttribute('aScatter', new THREE.BufferAttribute(shapes.scatter, 3))
      geo.setAttribute('aSeed', new THREE.BufferAttribute(shapes.seeds, 1))
    return geo
  }, [shapes])

  const uniforms = useMemo(() => ({
    uProgress: { value: 0 },
    uTime: { value: 0 },
    uPixelRatio: { value: Math.min(window.devicePixelRatio || 1, 1.5) },
  }), [])

  useFrame((state) => {
    if (materialRef.current) materialRef.current.uniforms.uTime.value = state.clock.elapsedTime
  })

  useEffect(() => {
    return () => geometry.dispose()
  }, [geometry])

  return (
    <points geometry={geometry} frustumCulled={false}>
      <shaderMaterial
        ref={materialRef}
        uniforms={uniforms}
        vertexShader={vertexShader}
        fragmentShader={fragmentShader}
        transparent
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  )
}

function MorphScene({ materialRef }) {
  return (
    <>
      <ambientLight intensity={0.5} />
      <ParticleCloud materialRef={materialRef} />
    </>
  )
}

export default function ParticleMorph() {
  const sectionRef = useRef(null)
  const materialRef = useRef(null)

  useEffect(() => {
    const section = sectionRef.current
    if (!section) return

    const trigger = ScrollTrigger.create({
      trigger: section,
      start: 'top top',
      end: 'bottom bottom',
      scrub: 2,
      onUpdate: (self) => {
        if (materialRef.current) {
          materialRef.current.uniforms.uProgress.value = self.progress
        }
      },
    })

    ScrollTrigger.refresh()

    return () => {
      trigger.kill()
    }
  }, [])

  return (
    <section
      ref={sectionRef}
      className="morph-experience"
      id="morph-story"
    >
      <div className="morph-canvas-wrap">
        <Canvas
          camera={{ position: [0, 0, 7], fov: 48 }}
          dpr={[1, 1.5]}
          gl={{
            alpha: true,
            antialias: false,
            powerPreference: 'high-performance',
          }}
        >
          <MorphScene materialRef={materialRef} />
        </Canvas>
      </div>

      <div className="morph-panels">
        <article className="morph-panel">
          <div className="morph-panel-copy">
            <span className="morph-index">01 / MOLECULAR BIOLOGY</span>
            <h2>Life begins<br />with a sequence.</h2>
            <p>
              The molecular architecture behind every living system.
            </p>
          </div>
          <span className="morph-coordinate">FIG. 001 — DNA</span>
        </article>

        <article className="morph-panel">
          <div className="morph-panel-copy">
            <span className="morph-index">02 / CELLULAR SYSTEMS</span>
            <h2>A universe<br />within a cell.</h2>
            <p>
              Understanding the structures and signals that define cellular life.
            </p>
          </div>
          <span className="morph-coordinate">FIG. 002 — CELL</span>
        </article>

        <article className="morph-panel">
          <div className="morph-panel-copy">
            <span className="morph-index">03 / NEUROSCIENCE</span>
            <h2>Mapping<br />the connections.</h2>
            <p>
              Exploring biological complexity through computational research.
            </p>
          </div>
          <span className="morph-coordinate">FIG. 003 — NEURAL FORM</span>
        </article>

        <article className="morph-panel">
          <div className="morph-panel-copy">
            <span className="morph-index">04 / HEALTH INTELLIGENCE</span>
            <h2>From data<br />to discovery.</h2>
            <p>
              Transforming complex healthcare information into meaningful insight.
            </p>
          </div>
          <span className="morph-coordinate">FIG. 004 — DATA NETWORK</span>
        </article>
      </div>

      <div className="morph-progress-label">
        SCROLL TO TRANSFORM <span>↓</span>
      </div>
    </section>
  )
}
