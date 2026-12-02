import { useMemo } from "react";
import { motion } from "framer-motion";

const COLORS = ["#ff9d3a", "#ff6b5b", "#9a6bff", "#34d399", "#ffd08a"];

/** One-shot celebration burst. Mount it when something finishes. */
export function Confetti({ count = 40 }: { count?: number }) {
  const pieces = useMemo(
    () =>
      Array.from({ length: count }, (_, i) => ({
        id: i,
        x: (Math.random() - 0.5) * 900,
        y: -(Math.random() * 420 + 120),
        rot: Math.random() * 720 - 360,
        size: Math.random() * 8 + 6,
        color: COLORS[i % COLORS.length],
        delay: Math.random() * 0.15,
      })),
    [count]
  );
  return (
    <div className="pointer-events-none fixed inset-x-0 top-1/2 z-50 flex justify-center">
      {pieces.map((p) => (
        <motion.span
          key={p.id}
          initial={{ x: 0, y: 0, opacity: 1, rotate: 0 }}
          animate={{ x: p.x, y: [0, p.y, p.y + 600], opacity: [1, 1, 0], rotate: p.rot }}
          transition={{ duration: 2.2, delay: p.delay, ease: "easeOut" }}
          style={{
            position: "absolute",
            width: p.size,
            height: p.size * 0.5,
            background: p.color,
            borderRadius: 2,
          }}
        />
      ))}
    </div>
  );
}
