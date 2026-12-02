import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Check, AlertTriangle } from "lucide-react";
import { STAGES, stageState, currentStageIndex, type StageState } from "../lib/stages";
import type { EpisodeDetail } from "../types";

function failedStageIndex(ep: EpisodeDetail): number {
  const { total_shots, keyframes_done, clips_done } = ep.progress;
  if (!total_shots) return 0;
  if (keyframes_done < total_shots) return 2;
  if (clips_done < total_shots) return 3;
  return 4;
}

const RING: Record<StageState, string> = {
  done: "bg-mint-500 text-white border-mint-500",
  active: "bg-amberglow-500 text-white border-amberglow-400 shadow-glow",
  waiting: "bg-amberglow-400 text-white border-amberglow-300 shadow-glow",
  todo: "bg-panel text-muted border-line/20",
  failed: "bg-coral-500 text-white border-coral-400",
};

export function PipelineStepper({ episode }: { episode: EpisodeDetail }) {
  const [picked, setPicked] = useState<number | null>(null);
  const failedAt = failedStageIndex(episode);
  const cur = currentStageIndex(episode.status);
  const shownIdx =
    picked ?? (episode.status === "failed" ? failedAt : Math.min(cur, STAGES.length - 1));
  const shown = STAGES[shownIdx];
  const shownState = stageState(shownIdx, episode.status, failedAt);
  const finished = episode.status === "completed";

  return (
    <div className="glass rounded-3xl p-5 sm:p-7">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <p className="eyebrow">How your drama is made</p>
          <h2 className="font-display text-2xl font-semibold">
            {finished ? "All done — enjoy the show! 🎉" : "Your film crew at work"}
          </h2>
        </div>
        <span className="hidden text-sm text-muted sm:block">Tap any step to learn more</span>
      </div>

      {/* Steps */}
      <ol className="relative grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        {STAGES.map((s, i) => {
          const st = stageState(i, episode.status, failedAt);
          const selected = i === shownIdx;
          return (
            <li key={s.id}>
              <button
                onClick={() => setPicked(i)}
                aria-current={st === "active" || st === "waiting" ? "step" : undefined}
                className={`group relative flex h-full w-full flex-col items-center gap-2 rounded-2xl border px-3 py-4 text-center transition duration-300 focus:outline-none focus-visible:ring-4 focus-visible:ring-amberglow-400/40 ${
                  selected
                    ? "border-amberglow-500/60 bg-amberglow-500/10"
                    : "border-line/10 bg-panel/40 hover:border-line/25"
                } ${st === "todo" ? "opacity-70" : ""}`}
                style={{ transform: selected ? "translateY(-4px)" : undefined }}
              >
                <span className="relative">
                  {(st === "active" || st === "waiting") && (
                    <span className="absolute inset-0 animate-pulse-ring rounded-full bg-amberglow-500/50" />
                  )}
                  <span
                    className={`relative flex h-12 w-12 items-center justify-center rounded-full border-2 text-xl transition ${RING[st]}`}
                  >
                    {st === "done" ? (
                      <Check className="h-6 w-6" strokeWidth={3} />
                    ) : st === "failed" ? (
                      <AlertTriangle className="h-5 w-5" />
                    ) : (
                      <span className={st === "active" ? "animate-float" : ""}>{s.emoji}</span>
                    )}
                  </span>
                </span>
                <span className="text-sm font-semibold leading-tight">{s.title}</span>
                <span className="text-[11px] uppercase tracking-wider text-muted">{s.who}</span>
              </button>
            </li>
          );
        })}
      </ol>

      {/* Progress bar */}
      <div className="mt-6">
        <div className="mb-1.5 flex justify-between text-xs font-medium text-muted">
          <span>Overall progress</span>
          <span className="text-accent">{episode.progress.percent}%</span>
        </div>
        <div className="h-3 overflow-hidden rounded-full bg-line/10">
          <motion.div
            className="h-full rounded-full bg-gradient-to-r from-amberglow-400 via-coral-500 to-plum-500"
            initial={false}
            animate={{ width: `${episode.progress.percent}%` }}
            transition={{ type: "spring", stiffness: 70, damping: 18 }}
          />
        </div>
      </div>

      {/* Plain-English explainer */}
      <AnimatePresence mode="wait">
        <motion.div
          key={shown.id + shownState}
          initial={{ opacity: 0, y: 8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.2 }}
          className="mt-5 rounded-2xl border border-line/10 bg-sunken/60 p-4"
        >
          <p className="font-semibold">
            <span className="mr-2">{shown.emoji}</span>
            {shown.title}
            <span className="ml-2 text-sm font-normal text-muted">by {shown.who}</span>
          </p>
          <p className="mt-1 text-[15px] leading-relaxed text-muted">{shown.explain}</p>
          {(shownState === "active" || shownState === "waiting") && (
            <p className="mt-2 text-sm font-medium text-accent">▶ Right now: {shown.doing}</p>
          )}
          {shownState === "failed" && (
            <p className="mt-2 text-sm font-medium text-red-600 dark:text-coral-400">
              Something went wrong here. Press “Try again” — finished work is kept.
            </p>
          )}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
