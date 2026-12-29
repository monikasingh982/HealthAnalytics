import { useEffect, useMemo, useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Float, Stars } from "@react-three/drei";
import * as THREE from "three";
// PROCEDURAL PARTICLE GEOMETRIES
// --------------------------------------------------

function createParticleGeometry(type, count = 2600) {
  const positions = new Float32Array(count * 3);
  const colors = new Float32Array(count * 3);

  const orange = new THREE.Color("#ff4b24");
  const amber = new THREE.Color("#ff9b38");

  for (let i = 0; i < count; i++) {
    const p = i * 3;
    const seed = i * 12.9898;

    const random = (offset = 0) => {
      const value = Math.sin(seed + offset * 78.233) * 43758.5453;
      return value - Math.floor(value);
    };

    let x = 0;
    let y = 0;
    let z = 0;

    if (type === "dna") {
      const t = random(1) * Math.PI * 4;
      const strand = i % 2 === 0 ? 1 : -1;
      const radius = 2.15;

      x = Math.cos(t) * radius * strand;
      y = (random(1) - 0.5) * 10;
      z = Math.sin(t) * radius * strand;

      if (i % 7 === 0) {
        const rungT = t;
        x = Math.cos(rungT) * radius * (random(2) * 2 - 1);
        z = Math.sin(rungT) * radius * (random(2) * 2 - 1);
      }
    }

    if (type === "cell") {
      const theta = random(1) * Math.PI * 2;
      const phi = Math.acos(2 * random(2) - 1);
      const radius = 3.5 + random(3) * 0.65;

      x = radius * Math.sin(phi) * Math.cos(theta);
      y = radius * Math.sin(phi) * Math.sin(theta);
      z = radius * Math.cos(phi);
    }

    if (type === "brain") {
      const side = random(1) > 0.5 ? 1 : -1;
      const theta = random(2) * Math.PI * 2;
      const phi = random(3) * Math.PI;

      const lobeX = side * 1.45;
      const lobeRadius = 2.15;

      x = lobeX + Math.cos(theta) * Math.sin(phi) * lobeRadius;
      y = Math.sin(theta) * Math.sin(phi) * lobeRadius * 1.15;
      z = Math.cos(phi) * lobeRadius * 0.85;
    }

    if (type === "network") {
      const tower = Math.floor(random(1) * 11);
      const angle = (tower / 11) * Math.PI * 2;
      const radius = 3.2 + random(2) * 3.5;

      x = Math.cos(angle) * radius + (random(3) - 0.5) * 0.9;
      y = (random(4) - 0.5) * 10;
      z = Math.sin(angle) * radius + (random(5) - 0.5) * 0.9;
    }

    positions[p] = x;
    positions[p + 1] = y;
    positions[p + 2] = z;

    const mixed = orange.clone().lerp(amber, random(6) * 0.75);
    colors[p] = mixed.r;
    colors[p + 1] = mixed.g;
    colors[p + 2] = mixed.b;
  }

  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute(
    "position",
    new THREE.BufferAttribute(positions, 3)
  );
  geometry.setAttribute(
    "color",
    new THREE.BufferAttribute(colors, 3)
  );

  return geometry;
}

function ParticleCloud({ type, count = 2600, size = 0.045 }) {
  const geometry = useMemo(
    () => createParticleGeometry(type, count),
    [type, count]
  );

  useEffect(() => {
    return () => geometry.dispose();
  }, [geometry]);

  return (
    <points geometry={geometry}>
      <pointsMaterial
        size={size}
        vertexColors
        transparent
        opacity={0.92}
        sizeAttenuation
        depthWrite={false}
        blending={THREE.AdditiveBlending}
      />
    </points>
  );
}

// --------------------------------------------------
// DNA ENVIRONMENT
// --------------------------------------------------

function DNAEnvironment() {
  const group = useRef();

  return (
    <group ref={group} position={[0, 0, 0]}>
      <Float speed={0.55} rotationIntensity={0.12} floatIntensity={0.18}>
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[4.2, 0.045, 12, 160]} />
          <meshStandardMaterial
            color="#ff4b24"
            emissive="#ff2600"
            emissiveIntensity={2.2}
            metalness={0.8}
            roughness={0.25}
          />
        </mesh>

        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <torusGeometry args={[3.65, 0.018, 8, 120]} />
          <meshBasicMaterial color="#ff8b36" transparent opacity={0.7} />
        </mesh>

        <ParticleCloud type="dna" count={3200} size={0.052} />
      </Float>
    </group>
  );
}

// --------------------------------------------------
// CELL ENVIRONMENT
// --------------------------------------------------

function CellEnvironment() {
  return (
    <group position={[0, 0, -25]}>
      <Float speed={0.4} rotationIntensity={0.16} floatIntensity={0.12}>
        <mesh>
          <icosahedronGeometry args={[3.8, 2]} />
          <meshBasicMaterial
            color="#ff4b24"
            wireframe
            transparent
            opacity={0.17}
          />
        </mesh>

        <mesh>
          <sphereGeometry args={[2.1, 32, 32]} />
          <meshStandardMaterial
            color="#44140e"
            emissive="#9d240d"
            emissiveIntensity={0.7}
            metalness={0.6}
            roughness={0.4}
            transparent
            opacity={0.55}
          />
        </mesh>

        <mesh>
          <sphereGeometry args={[0.75, 24, 24]} />
          <meshStandardMaterial
            color="#ff6a35"
            emissive="#ff3b1d"
            emissiveIntensity={2}
          />
        </mesh>

        <ParticleCloud type="cell" count={3000} size={0.045} />
      </Float>
    </group>
  );
}

// --------------------------------------------------
// NEURAL ENVIRONMENT
// --------------------------------------------------

function BrainEnvironment() {
  return (
    <group position={[0, 0, -50]}>
      <Float speed={0.35} rotationIntensity={0.12} floatIntensity={0.1}>
        <mesh position={[-1.3, 0, 0]}>
          <sphereGeometry args={[2.1, 32, 32]} />
          <meshBasicMaterial
            color="#ff4b24"
            wireframe
            transparent
            opacity={0.2}
          />
        </mesh>

        <mesh position={[1.3, 0, 0]}>
          <sphereGeometry args={[2.1, 32, 32]} />
          <meshBasicMaterial
            color="#ff8a36"
            wireframe
            transparent
            opacity={0.2}
          />
        </mesh>

        <ParticleCloud type="brain" count={3500} size={0.05} />
      </Float>
    </group>
  );
}

// --------------------------------------------------
// BIOMEDICAL DATA ENVIRONMENT
// --------------------------------------------------

function DataEnvironment() {
  const blocks = useMemo(() => {
    return Array.from({ length: 65 }, (_, i) => {
      const angle = (i / 65) * Math.PI * 2;
      const radius = 4 + (i % 5) * 0.65;

      return {
        x: Math.cos(angle) * radius,
        y: ((i * 17) % 11) - 5,
        z: Math.sin(angle) * radius,
        height: 0.8 + ((i * 7) % 8) * 0.28,
      };
    });
  }, []);

  return (
    <group position={[0, 0, -75]}>
      {blocks.map((block, i) => (
        <mesh key={i} position={[block.x, block.y, block.z]}>
          <boxGeometry args={[0.55, block.height, 0.55]} />
          <meshStandardMaterial
            color="#25100d"
            emissive="#9c2b14"
            emissiveIntensity={0.75}
            metalness={0.85}
            roughness={0.3}
          />
        </mesh>
      ))}

      <ParticleCloud type="network" count={3000} size={0.045} />

      <mesh>
        <torusGeometry args={[3.2, 0.025, 8, 100]} />
        <meshBasicMaterial color="#ff4b24" />
      </mesh>
    </group>
  );
}

// --------------------------------------------------
// CAMERA AND SCENE CONTROLLER
// --------------------------------------------------

function BiomedicalWorld({ progressRef }) {
  useFrame((state, delta) => {
    const progress = progressRef.current.value;

    const targetZ = 18 - progress * 93;
    const targetX = Math.sin(progress * Math.PI * 2) * 1.15;
    const targetY = Math.sin(progress * Math.PI * 3) * 0.55;

    state.camera.position.x = THREE.MathUtils.damp(
      state.camera.position.x,
      targetX,
      2.2,
      delta
    );

    state.camera.position.y = THREE.MathUtils.damp(
      state.camera.position.y,
      targetY,
      2.2,
      delta
    );

    state.camera.position.z = THREE.MathUtils.damp(
      state.camera.position.z,
      targetZ,
      2.2,
      delta
    );

    state.camera.lookAt(
      targetX * 0.35,
      targetY * 0.35,
      targetZ - 10
    );
  });

  return (
    <>
      <color attach="background" args={["#050505"]} />
      <fog attach="fog" args={["#050505", 24, 105]} />

      <ambientLight intensity={0.5} />

      <pointLight
        color="#ff3b1d"
        intensity={65}
        distance={45}
        position={[0, 3, 8]}
      />

      <pointLight
        color="#ff8b36"
        intensity={45}
        distance={40}
        position={[-5, -2, -30]}
      />

      <pointLight
        color="#a51c14"
        intensity={55}
        distance={55}
        position={[4, 4, -65]}
      />

      <Stars
        radius={100}
        depth={70}
        count={900}
        factor={3}
        saturation={0}
        fade
        speed={0.35}
      />

      <DNAEnvironment />
      <CellEnvironment />
      <BrainEnvironment />
      <DataEnvironment />
    </>
  );
}

// --------------------------------------------------
export default function Scene({ progressRef }) {
  return (
    <Canvas camera={{ position: [0, 0, 18], fov: 55 }} dpr={[1, 1.5]}
      gl={{ antialias: false, alpha: false, powerPreference: "high-performance" }}>
      <BiomedicalWorld progressRef={progressRef} />
    </Canvas>
  );
}
