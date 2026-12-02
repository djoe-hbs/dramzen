import type { EpisodeStatus } from "../types";

export type StageId =
  | "write"
  | "approve"
  | "scenes"
  | "film"
  | "edit"
  | "remember";

export interface Stage {
  id: StageId;
  title: string; // short plain-English name
  who: string; // who does the work
  emoji: string;
  doing: string; // sentence shown while this step is running
  explain: string; // sentence explaining the step to a first-time viewer
  statuses: EpisodeStatus[];
}

export const STAGES: Stage[] = [
  {
    id: "write",
    title: "Write the story",
    who: "AI Writer",
    emoji: "✍️",
    doing: "The AI writer is drafting the script and planning every shot…",
    explain:
      "Our AI reads your idea and writes a short script, split into shots — just like a real film crew would.",
    statuses: ["pending", "scripting"],
  },
  {
    id: "approve",
    title: "You take a look",
    who: "You",
    emoji: "👀",
    doing: "Waiting for you — read the script, change anything, then approve.",
    explain:
      "You stay in control. Read the story, tweak any line you like, and press approve.",
    statuses: ["review"],
  },
  {
    id: "scenes",
    title: "Paint the scenes",
    who: "AI Artist",
    emoji: "🎨",
    doing: "The AI artist is painting the first picture of every scene…",
    explain:
      "Every shot gets a picture. The same characters keep the same faces from scene to scene.",
    statuses: ["keyframing"],
  },
  {
    id: "film",
    title: "Bring it to life",
    who: "AI Film Crew",
    emoji: "🎬",
    doing: "Each picture is now becoming a moving video clip…",
    explain: "The pictures turn into short moving clips with real motion.",
    statuses: ["animating"],
  },
  {
    id: "edit",
    title: "Edit it together",
    who: "AI Editor",
    emoji: "✂️",
    doing: "The editor is joining all the clips into one finished episode…",
    explain: "All the clips are joined in order into one episode you can download.",
    statuses: ["stitching"],
  },
  {
    id: "remember",
    title: "Remember the story",
    who: "AI Memory",
    emoji: "🧠",
    doing: "The AI is noting what happened so the next episode continues the story…",
    explain:
      "The AI keeps notes on the plot and characters, so Episode 2 continues perfectly from Episode 1.",
    statuses: ["updating_memory"],
  },
];

export type StageState = "done" | "active" | "waiting" | "todo" | "failed";

/** Index (0-5) of the step an episode is currently on; 6 means finished. */
export function currentStageIndex(status: EpisodeStatus): number {
  if (status === "completed") return STAGES.length;
  const idx = STAGES.findIndex((s) => s.statuses.includes(status));
  return idx === -1 ? 0 : idx;
}

export function stageState(
  index: number,
  status: EpisodeStatus,
  failedAtIndex?: number
): StageState {
  const cur = currentStageIndex(status);
  if (status === "failed") {
    const at = failedAtIndex ?? 2;
    if (index < at) return "done";
    if (index === at) return "failed";
    return "todo";
  }
  if (index < cur) return "done";
  if (index === cur) return STAGES[index].id === "approve" ? "waiting" : "active";
  return "todo";
}

/** Friendly one-line status for lists and badges. */
export const FRIENDLY_STATUS: Record<
  string,
  { text: string; tone: "idle" | "work" | "wait" | "good" | "bad" }
> = {
  pending: { text: "Getting ready", tone: "work" },
  scripting: { text: "Writing the story", tone: "work" },
  review: { text: "Needs your OK", tone: "wait" },
  keyframing: { text: "Painting scenes", tone: "work" },
  keyframe_done: { text: "Scene ready", tone: "work" },
  animating: { text: "Filming", tone: "work" },
  stitching: { text: "Editing", tone: "work" },
  updating_memory: { text: "Taking notes", tone: "work" },
  completed: { text: "Ready to watch", tone: "good" },
  failed: { text: "Needs a retry", tone: "bad" },
};

export const ACTIVE_STATUSES: EpisodeStatus[] = [
  "pending",
  "scripting",
  "keyframing",
  "animating",
  "stitching",
  "updating_memory",
];
