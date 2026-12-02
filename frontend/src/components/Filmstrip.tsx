import { motion } from "framer-motion";
import { Play } from "lucide-react";
import { mediaUrl } from "../api";
import type { Shot } from "../types";

/** Live storyboard: each shot is a "frame" that fills in as the AI finishes it. */
export function Filmstrip({
  shots,
  onOpen,
}: {
  shots: Shot[];
  onOpen?: (shot: Shot) => void;
}) {
  if (!shots.length) return null;
  return (
    <div className="glass rounded-3xl p-5 sm:p-6">
      <div className="mb-3 flex items-end justify-between">
        <div>
          <p className="eyebrow">Live storyboard</p>
          <h2 className="font-display text-2xl font-semibold">Scenes appear here as they’re made</h2>
        </div>
        <span className="text-sm text-muted">{shots.length} scenes</span>
      </div>

      <div className="rounded-2xl bg-sunken p-2">
        <div className="perforation h-4" />
        <div className="flex gap-3 overflow-x-auto px-1 py-2">
          {shots.map((s, i) => {
            const img = mediaUrl(s.keyframe);
            const busy = s.status === "keyframing" || s.status === "animating";
            const done = s.status === "completed";
            return (
              <motion.button
                key={s.id}
                onClick={() => onOpen?.(s)}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: Math.min(i * 0.04, 0.6) }}
                whileHover={{ y: -4, scale: 1.03 }}
                className="group relative aspect-video w-44 shrink-0 overflow-hidden rounded-xl border border-line/15 bg-panel text-left focus:outline-none focus-visible:ring-4 focus-visible:ring-amberglow-400/40"
                aria-label={`Open scene ${s.order}`}
              >
                {img ? (
                  <img
                    src={`${img}?t=${encodeURIComponent(s.updated_at)}`}
                    alt={`Scene ${s.order}`}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <div className={`h-full w-full bg-line/10 ${busy ? "shimmer" : ""}`} />
                )}
                <span className="absolute left-2 top-2 rounded-full bg-black/60 px-2 py-0.5 text-[11px] font-semibold text-white">
                  {s.order}
                </span>
                {busy && (
                  <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 to-transparent px-2 pb-1.5 pt-6 text-[11px] font-medium text-white">
                    {s.status === "keyframing" ? "Painting…" : "Filming…"}
                  </span>
                )}
                {done && (
                  <span className="absolute inset-0 flex items-center justify-center bg-black/0 opacity-0 transition group-hover:bg-black/30 group-hover:opacity-100">
                    <Play className="h-8 w-8 fill-white text-white" />
                  </span>
                )}
                {s.status === "failed" && (
                  <span className="absolute inset-x-0 bottom-0 bg-red-600/90 px-2 py-1 text-[11px] font-semibold text-white">
                    Needs retry
                  </span>
                )}
              </motion.button>
            );
          })}
        </div>
        <div className="perforation h-4" />
      </div>
    </div>
  );
}
