import { useRef } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { Float, MeshDistortMaterial } from "@react-three/drei";
import type { Group } from "three";

/** A film reel: a ring with round "holes" around a hub. */
function Reel({ speed }: { speed: number }) {
  const ref = useRef<Group>(null);
  useFrame((_, dt) => {
    if (ref.current) ref.current.rotation.z += dt * 0.25 * speed;
  });
  const holes = Array.from({ length: 6 }, (_, i) => (i / 6) * Math.PI * 2);
  return (
    <group ref={ref}>
      <mesh>
        <torusGeometry args={[1.25, 0.2, 24, 64]} />
        <meshStandardMaterial color="#ff9d3a" metalness={0.5} roughness={0.25} />
      </mesh>
      <mesh rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.38, 0.38, 0.3, 32]} />
        <meshStandardMaterial color="#ffd08a" metalness={0.6} roughness={0.2} />
      </mesh>
      {holes.map((a, i) => (
        <mesh key={i} position={[Math.cos(a) * 0.8, Math.sin(a) * 0.8, 0]}>
          <sphereGeometry args={[0.2, 24, 24]} />
          <meshStandardMaterial color="#ff6b5b" metalness={0.3} roughness={0.35} />
        </mesh>
      ))}
    </group>
  );
}

function Scene({ speed }: { speed: number }) {
  const group = useRef<Group>(null);
  // Gentle parallax: the whole scene leans toward the mouse.
  useFrame((state) => {
    if (!group.current) return;
    const { x, y } = state.pointer;
    group.current.rotation.y += (x * 0.5 - group.current.rotation.y) * 0.05;
    group.current.rotation.x += (-y * 0.3 - group.current.rotation.x) * 0.05;
  });

  return (
    <group ref={group}>
      <Float speed={1.6 * speed} rotationIntensity={0.6} floatIntensity={1.2}>
        <Reel speed={speed} />
      </Float>

      <Float speed={2 * speed} floatIntensity={2} position={[2.3, 1.2, -0.5]}>
        <mesh>
          <icosahedronGeometry args={[0.5, 1]} />
          <MeshDistortMaterial
            color="#9a6bff"
            distort={0.4}
            speed={2 * speed}
            roughness={0.15}
            metalness={0.3}
          />
        </mesh>
      </Float>

      <Float speed={2.4 * speed} floatIntensity={2.5} position={[-2.4, -1, 0.3]}>
        <mesh>
          <sphereGeometry args={[0.38, 32, 32]} />
          <MeshDistortMaterial
            color="#ff6b5b"
            distort={0.5}
            speed={2.5 * speed}
            roughness={0.2}
          />
        </mesh>
      </Float>

      <Float speed={1.8 * speed} floatIntensity={2} position={[-1.9, 1.5, -1]}>
        <mesh rotation={[0.5, 0.4, 0]}>
          <boxGeometry args={[0.55, 0.38, 0.08]} />
          <meshStandardMaterial color="#34d399" roughness={0.3} metalness={0.2} />
        </mesh>
      </Float>

      <Float speed={2.2 * speed} floatIntensity={2} position={[2.1, -1.3, 0.2]}>
        <mesh>
          <octahedronGeometry args={[0.32]} />
          <meshStandardMaterial color="#ffd08a" roughness={0.2} metalness={0.5} />
        </mesh>
      </Float>
    </group>
  );
}

/**
 * Decorative 3D scene. `speed` > 1 makes everything livelier while the AI is working.
 */
export default function Scene3D({
  speed = 1,
  dark = false,
}: {
  speed?: number;
  dark?: boolean;
}) {
  return (
    <Canvas
      dpr={[1, 1.75]}
      camera={{ position: [0, 0, 6], fov: 45 }}
      gl={{ alpha: true, antialias: true }}
      style={{ background: "transparent" }}
    >
      <ambientLight intensity={dark ? 0.7 : 1.1} />
      <directionalLight position={[4, 5, 5]} intensity={dark ? 2.2 : 2.6} />
      <pointLight position={[-4, -2, 3]} intensity={dark ? 18 : 10} color="#ff9d3a" />
      <pointLight position={[3, 3, -2]} intensity={dark ? 12 : 6} color="#9a6bff" />
      <Scene speed={speed} />
    </Canvas>
  );
}
