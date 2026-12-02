import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  Download,
  RefreshCw,
  RotateCcw,
  Save,
  Wand2,
  X,
} from "lucide-react";
import { Scene3DSlot } from "../components/Scene3DSlot";
import { api, apiUrl, mediaUrl } from "../api";
import { Confetti } from "../components/Confetti";
import { Filmstrip } from "../components/Filmstrip";
import { PipelineStepper } from "../components/PipelineStepper";
import { StatusBadge } from "../components/StatusBadge";
import { getAutopilot, setAutopilot } from "../lib/autopilot";
import { ACTIVE_STATUSES, STAGES, currentStageIndex } from "../lib/stages";
import { useIsDark } from "../lib/theme";
import type { Shot } from "../types";



/* ---------------- Scene (shot) dialog ---------------- */
function ShotDialog({
  shot,
  episodeId,
  onClose,
}: {
  shot: Shot;
  episodeId: number;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [prompt, setPrompt] = useState(shot.prompt);
  const dirty = prompt !== shot.prompt;
  const busy = shot.status === "keyframing" || shot.status === "animating";

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["episode", episodeId] });
  const save = useMutation({
    mutationFn: () => api.updateShot(shot.id, { prompt }),
    onSuccess: invalidate,
  });
  const redo = useMutation({
    mutationFn: () => api.regenerateShot(shot.id, { prompt }),
    onSuccess: () => {
      invalidate();
      onClose();
    },
  });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  const img = mediaUrl(shot.keyframe);
  const clip = mediaUrl(shot.clip);
  const v = encodeURIComponent(shot.updated_at);

  return (
    <motion.div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-4 backdrop-blur-sm"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      onClick={onClose}
    >
      <motion.div
        role="dialog"
        aria-modal="true"
        aria-label={`Scene ${shot.order}`}
        onClick={(e) => e.stopPropagation()}
        initial={{ scale: 0.92, y: 20, rotateX: 8 }}
        animate={{ scale: 1, y: 0, rotateX: 0 }}
        exit={{ scale: 0.95, opacity: 0 }}
        className="max-h-[92vh] border border-line/15 bg-panel shadow-card w-full max-w-2xl overflow-y-auto rounded-3xl p-5 sm:p-6"
      >
        <div className="mb-4 flex items-center justify-between">
          <div>
            <p className="eyebrow">Scene {shot.order}</p>
            <h3 className="font-display text-2xl font-semibold">What happens here</h3>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="rounded-full p-2 text-muted hover:bg-line/10 hover:text-fg"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="aspect-video overflow-hidden rounded-2xl bg-black">
          {clip ? (
            <video
              key={`${clip}-${v}`}
              src={`${clip}?t=${v}`}
              controls
              autoPlay
              loop
              muted
              playsInline
              className="h-full w-full object-cover"
            />
          ) : img ? (
            <img src={`${img}?t=${v}`} alt="" className="h-full w-full object-cover" />
          ) : (
            <div className="shimmer flex h-full items-center justify-center text-sm text-white/70">
              Not made yet
            </div>
          )}
        </div>

        {shot.characters_detail.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-2">
            {shot.characters_detail.map((c) => (
              <span key={c.id} className="rounded-full bg-line/10 px-3 py-1 text-sm">
                🎭 {c.name}
              </span>
            ))}
          </div>
        )}

        <label htmlFor="shot-prompt" className="mt-4 mb-1.5 block text-sm font-semibold">
          Describe this scene
        </label>
        <textarea
          id="shot-prompt"
          rows={4}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          className="field text-sm"
        />
        <p className="mt-1.5 text-sm text-muted">
          Change the words, then press “Redo this scene” to see a new version.
        </p>
        {shot.error_message && (
          <p className="mt-2 text-sm text-red-600 dark:text-coral-400">
            This scene hit a problem. Press “Redo this scene” to try again.
          </p>
        )}

        <div className="mt-5 flex flex-wrap justify-end gap-2">
          {dirty && (
            <button onClick={() => save.mutate()} disabled={save.isPending} className="btn-ghost">
              <Save className="h-4 w-4" /> Save words
            </button>
          )}
          <button
            onClick={() => redo.mutate()}
            disabled={redo.isPending || busy}
            className="btn-primary !py-3 text-sm"
          >
            <RefreshCw className={`h-4 w-4 ${redo.isPending || busy ? "animate-spin" : ""}`} />
            Redo this scene
          </button>
        </div>
      </motion.div>
    </motion.div>
  );
}

/* ---------------- Page ---------------- */
export function EpisodeViewPage() {
  const { episodeId } = useParams();
  const id = Number(episodeId);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const dark = useIsDark();

  const { data: episode, isLoading } = useQuery({
    queryKey: ["episode", id],
    queryFn: () => api.getEpisode(id),
    refetchInterval: (q) => {
      const ep = q.state.data;
      if (!ep) return 1500;
      const active = ACTIVE_STATUSES.includes(ep.status);
      const shotBusy = ep.shots.some((s) => s.status === "keyframing" || s.status === "animating");
      return active || shotBusy ? 1500 : false;
    },
  });

  const [title, setTitle] = useState("");
  const [script, setScript] = useState("");
  const [dirty, setDirty] = useState(false);
  const [autopilot, setAutopilotState] = useState(() => getAutopilot(id));
  const [openShot, setOpenShot] = useState<number | null>(null);
  const [celebrate, setCelebrate] = useState(false);
  const [scriptOpen, setScriptOpen] = useState(false);

  useEffect(() => {
    if (episode && !dirty) {
      setTitle(episode.title);
      setScript(episode.script);
    }
  }, [episode, dirty]);

  const invalidate = () => {
    queryClient.invalidateQueries({ queryKey: ["episode", id] });
    if (episode) queryClient.invalidateQueries({ queryKey: ["series", episode.series] });
  };

  const saveScript = useMutation({
    mutationFn: () => api.updateEpisode(id, { title, script }),
    onSuccess: () => {
      setDirty(false);
      invalidate();
    },
  });
  const approve = useMutation({
    mutationFn: (p?: { title: string; script: string }) => api.approveEpisode(id, p),
    onSuccess: () => {
      setDirty(false);
      invalidate();
    },
  });
  const resume = useMutation({ mutationFn: () => api.resumeEpisode(id), onSuccess: invalidate });
  const nextEpisode = useMutation({
    mutationFn: async () => {
      const ep = await api.generateNextEpisode(episode!.series);
      setAutopilot(ep.id, true);
      return ep;
    },
    onSuccess: (ep) => navigate(`/episodes/${ep.id}`),
  });

  // Autopilot: when the script is ready, approve it automatically (once).
  const autoFired = useRef(false);
  useEffect(() => {
    if (episode?.status === "review" && autopilot && !autoFired.current && !approve.isPending) {
      autoFired.current = true;
      approve.mutate({ title: episode.title, script: episode.script });
    }
    if (episode?.status !== "review") autoFired.current = false;
  }, [episode?.status, autopilot]); // eslint-disable-line react-hooks/exhaustive-deps

  // Celebrate the moment it finishes (not when opening an already-finished episode).
  const prevStatus = useRef<string | undefined>(undefined);
  useEffect(() => {
    if (prevStatus.current && prevStatus.current !== "completed" && episode?.status === "completed") {
      setCelebrate(true);
      const t = setTimeout(() => setCelebrate(false), 3500);
      return () => clearTimeout(t);
    }
    prevStatus.current = episode?.status;
  }, [episode?.status]);

  if (isLoading || !episode) {
    return <div className="shimmer h-64 rounded-3xl bg-line/10" aria-label="Loading" />;
  }

  const finalUrl = mediaUrl(episode.final_video);
  const working = ACTIVE_STATUSES.includes(episode.status);
  const inReview = episode.status === "review";
  const failed = episode.status === "failed";
  const done = episode.status === "completed";
  const stage = STAGES[Math.min(currentStageIndex(episode.status), STAGES.length - 1)];
  const shotOpen = episode.shots.find((s) => s.id === openShot);

  const toggleAutopilot = () => {
    const next = !autopilot;
    setAutopilotState(next);
    setAutopilot(id, next);
  };

  return (
    <div className="space-y-8">
      {celebrate && <Confetti />}

      <div>
        <Link
          to={`/series/${episode.series}`}
          className="mb-3 inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-fg"
        >
          <ArrowLeft className="h-4 w-4" /> Back to {episode.series_title}
        </Link>
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="font-display text-3xl font-semibold sm:text-5xl">
            <span className="text-accent">Episode {episode.number}</span>
            {episode.title ? `: ${episode.title}` : ""}
          </h1>
          <StatusBadge status={episode.status} />
        </div>
      </div>

      {/* Mission banner: always says what's happening and what to do next */}
      <section className="glass-strong relative overflow-hidden rounded-[2rem]">
        <div className="grid items-center gap-2 md:grid-cols-[1.3fr_1fr]">
          <div className="p-6 sm:p-8">
            <AnimatePresence mode="wait">
              <motion.div
                key={episode.status}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -10 }}
              >
                {done ? (
                  <>
                    <p className="eyebrow">Finished</p>
                    <h2 className="font-display text-3xl font-semibold">Your episode is ready 🎬</h2>
                    <p className="mt-2 text-muted">Watch it below, download it, or make the next one.</p>
                  </>
                ) : failed ? (
                  <>
                    <p className="eyebrow">Small hiccup</p>
                    <h2 className="font-display text-3xl font-semibold">Something stopped the show</h2>
                    <p className="mt-2 text-muted">
                      No worries — everything already finished is saved. Press try again to continue.
                    </p>
                    {episode.error_message && (
                      <details className="mt-2 text-sm text-muted">
                        <summary className="cursor-pointer">Technical details</summary>
                        <p className="mt-1 break-words">{episode.error_message}</p>
                      </details>
                    )}
                  </>
                ) : inReview ? (
                  <>
                    <p className="eyebrow">Your turn</p>
                    <h2 className="font-display text-3xl font-semibold">
                      {autopilot ? "Approving automatically…" : "Happy with the script?"}
                    </h2>
                    <p className="mt-2 text-muted">
                      Read it below. Change anything you like, then approve to start filming.
                    </p>
                  </>
                ) : (
                  <>
                    <p className="eyebrow">Working on it</p>
                    <h2 className="font-display text-3xl font-semibold">
                      {stage.emoji} {stage.title}
                    </h2>
                    <p className="mt-2 text-muted">{stage.doing}</p>
                  </>
                )}
              </motion.div>
            </AnimatePresence>

            <div className="mt-6 flex flex-wrap items-center gap-3">
              {inReview && (
                <button
                  onClick={() => approve.mutate({ title, script })}
                  disabled={approve.isPending}
                  className="btn-primary text-lg"
                >
                  <CheckCircle2 className="h-5 w-5" />
                  {approve.isPending ? "Starting…" : "Approve & start filming"}
                </button>
              )}
              {failed && (
                <button onClick={() => resume.mutate()} disabled={resume.isPending} className="btn-primary">
                  <RotateCcw className="h-5 w-5" /> Try again
                </button>
              )}
              {done && finalUrl && (
                <a href={apiUrl(`/api/episodes/${episode.id}/download/`)} className="btn-primary">
                  <Download className="h-5 w-5" /> Download video
                </a>
              )}
              {done && (
                <button onClick={() => nextEpisode.mutate()} disabled={nextEpisode.isPending} className="btn-ghost">
                  <Wand2 className="h-4 w-4" />
                  {nextEpisode.isPending ? "Starting…" : "Make next episode"}
                </button>
              )}
            </div>

            {!done && (
              <button
                role="switch"
                aria-checked={autopilot}
                onClick={toggleAutopilot}
                className="mt-6 flex items-center gap-3 text-left"
              >
                <span
                  className={`relative h-7 w-12 shrink-0 rounded-full transition ${
                    autopilot ? "bg-amberglow-500" : "bg-line/25"
                  }`}
                >
                  <span
                    className={`absolute top-1 h-5 w-5 rounded-full bg-white shadow transition-all ${
                      autopilot ? "left-6" : "left-1"
                    }`}
                  />
                </span>
                <span>
                  <span className="block text-sm font-semibold">Autopilot</span>
                  <span className="block text-sm text-muted">
                    {autopilot
                      ? "On — I’ll carry on without asking."
                      : "Off — I’ll stop and ask you to check the script."}
                  </span>
                </span>
              </button>
            )}
          </div>

          <div className="relative hidden h-64 md:block" aria-hidden>
            <div className="absolute inset-8 rounded-full bg-gradient-to-br from-amberglow-400/30 to-plum-500/30 blur-3xl" />
            <Scene3DSlot speed={working ? 2.4 : 0.8} dark={dark} />
          </div>
        </div>
      </section>

      {/* Final video */}
      {done && finalUrl && (
        <motion.section
          initial={{ opacity: 0, scale: 0.96 }}
          animate={{ opacity: 1, scale: 1 }}
          className="glass-strong rounded-[2rem] p-4 sm:p-6"
        >
          <video
            key={`${finalUrl}-${episode.updated_at}`}
            src={`${finalUrl}?t=${encodeURIComponent(episode.updated_at)}`}
            controls
            playsInline
            className="mx-auto aspect-video w-full max-w-4xl rounded-2xl bg-black shadow-glow"
          />
        </motion.section>
      )}

      <PipelineStepper episode={episode} />

      <Filmstrip shots={episode.shots} onOpen={(s) => setOpenShot(s.id)} />

      {/* Script */}
      <section className="glass rounded-3xl">
        <button
          onClick={() => setScriptOpen((o) => !o)}
          aria-expanded={scriptOpen || inReview}
          className="flex w-full items-center justify-between gap-3 p-5 text-left sm:p-6"
        >
          <div>
            <p className="eyebrow">The script</p>
            <h2 className="font-display text-2xl font-semibold">
              {inReview ? "Read & edit the script" : "Read the script"}
            </h2>
          </div>
          <ChevronDown
            className={`h-6 w-6 text-muted transition ${scriptOpen || inReview ? "rotate-180" : ""}`}
          />
        </button>
        <AnimatePresence initial={false}>
          {(scriptOpen || inReview) && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: "auto", opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <div className="space-y-3 px-5 pb-5 sm:px-6 sm:pb-6">
                <input
                  value={title}
                  onChange={(e) => {
                    setTitle(e.target.value);
                    setDirty(true);
                  }}
                  aria-label="Episode title"
                  placeholder="Episode title"
                  className="field font-semibold"
                />
                <textarea
                  rows={12}
                  value={script}
                  onChange={(e) => {
                    setScript(e.target.value);
                    setDirty(true);
                  }}
                  aria-label="Episode script"
                  placeholder="The script will appear here once the AI writer is done…"
                  className="field text-[15px] leading-relaxed"
                />
                {dirty && (
                  <button onClick={() => saveScript.mutate()} disabled={saveScript.isPending} className="btn-ghost">
                    <Save className="h-4 w-4" /> Save changes
                  </button>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </section>

      <AnimatePresence>
        {shotOpen && (
          <ShotDialog key={shotOpen.id} shot={shotOpen} episodeId={episode.id} onClose={() => setOpenShot(null)} />
        )}
      </AnimatePresence>
    </div>
  );
}
