import { FRIENDLY_STATUS } from "../lib/stages";

const TONES = {
  idle: "bg-line/10 text-muted border-line/15",
  work: "bg-plum-500/15 text-plum-500 border-plum-500/30 dark:text-plum-400",
  wait: "bg-amberglow-500/20 text-accent border-amberglow-500/40",
  good: "bg-mint-500/15 text-emerald-700 border-mint-500/40 dark:text-mint-400",
  bad: "bg-coral-500/15 text-red-600 border-coral-500/40 dark:text-coral-400",
} as const;

export function StatusBadge({ status }: { status: string }) {
  const cfg = FRIENDLY_STATUS[status] ?? { text: status, tone: "idle" as const };
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${TONES[cfg.tone]}`}
    >
      {cfg.tone === "work" && (
        <span className="relative flex h-2 w-2">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-60" />
          <span className="relative inline-flex h-2 w-2 rounded-full bg-current" />
        </span>
      )}
      {cfg.text}
    </span>
  );
}
