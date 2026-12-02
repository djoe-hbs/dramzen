import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  BookOpen,
  Clapperboard,
  Eye,
  HelpCircle,
  Pencil,
  Plus,
  RefreshCw,
  Upload,
  UserPlus,
  Wand2,
} from "lucide-react";
import { api, mediaUrl } from "../api";
import { StatusBadge } from "../components/StatusBadge";
import { TiltCard } from "../components/TiltCard";
import { setAutopilot } from "../lib/autopilot";
import { ACTIVE_STATUSES } from "../lib/stages";
import type { Character } from "../types";

function CharacterCard({ character, seriesId }: { character: Character; seriesId: number }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(character.name);
  const [look, setLook] = useState(character.look_description);

  const invalidate = () => queryClient.invalidateQueries({ queryKey: ["series", seriesId] });

  const update = useMutation({
    mutationFn: () => api.updateCharacter(character.id, { name, look_description: look }),
    onSuccess: () => {
      setEditing(false);
      invalidate();
    },
  });
  const regen = useMutation({
    mutationFn: () => api.regenerateCharacterReference(character.id),
    onSuccess: invalidate,
  });
  const upload = useMutation({
    mutationFn: (file: File) => api.uploadCharacterReference(character.id, file),
    onSuccess: invalidate,
  });

  const img = mediaUrl(character.reference_image);

  return (
    <TiltCard className="glass flex h-full flex-col overflow-hidden rounded-3xl" max={6}>
      <div className="relative aspect-square bg-line/10">
        {img ? (
          <img
            src={`${img}?t=${encodeURIComponent(character.updated_at)}`}
            alt={character.name}
            className="h-full w-full object-cover"
          />
        ) : (
          <div
            className={`flex h-full flex-col items-center justify-center gap-2 text-muted ${
              regen.isPending ? "shimmer" : ""
            }`}
          >
            <span className="text-5xl">🎭</span>
            <span className="text-sm">Portrait not made yet</span>
          </div>
        )}
        {regen.isPending && (
          <div className="absolute inset-0 flex items-center justify-center bg-black/40 text-sm font-semibold text-white">
            Painting portrait…
          </div>
        )}
      </div>

      <div className="flex flex-1 flex-col gap-3 p-4">
        {editing ? (
          <div className="space-y-2">
            <input value={name} onChange={(e) => setName(e.target.value)} className="field !py-2" />
            <textarea
              rows={3}
              value={look}
              onChange={(e) => setLook(e.target.value)}
              className="field !py-2 text-sm"
            />
            <div className="flex gap-2">
              <button
                onClick={() => update.mutate()}
                disabled={update.isPending}
                className="btn-primary flex-1 !py-2 text-sm"
              >
                Save
              </button>
              <button onClick={() => setEditing(false)} className="btn-ghost !py-2">
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <>
            <div className="flex items-start justify-between gap-2">
              <h4 className="font-display text-xl font-semibold">{character.name}</h4>
              <button
                onClick={() => {
                  setName(character.name);
                  setLook(character.look_description);
                  setEditing(true);
                }}
                aria-label={`Edit ${character.name}`}
                className="rounded-full p-1.5 text-muted transition hover:bg-line/10 hover:text-fg"
              >
                <Pencil className="h-4 w-4" />
              </button>
            </div>
            <p className="flex-1 text-sm leading-relaxed text-muted">{character.look_description}</p>
          </>
        )}

        <div className="flex gap-2 border-t border-line/10 pt-3">
          <button
            onClick={() => regen.mutate()}
            disabled={regen.isPending}
            className="btn-ghost flex-1 !px-3 !py-2 text-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${regen.isPending ? "animate-spin" : ""}`} />
            {img ? "New portrait" : "Make portrait"}
          </button>
          <label
            className="btn-ghost cursor-pointer !px-3 !py-2 text-xs"
            title="Use your own photo"
          >
            <Upload className="h-3.5 w-3.5" />
            <span className="sr-only">Upload a photo</span>
            <input
              type="file"
              accept="image/*"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) upload.mutate(f);
              }}
            />
          </label>
        </div>
      </div>
    </TiltCard>
  );
}

export function SeriesDetailPage() {
  const { seriesId } = useParams();
  const id = Number(seriesId);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const [showAdd, setShowAdd] = useState(false);
  const [newName, setNewName] = useState("");
  const [newLook, setNewLook] = useState("");

  const { data: series, isLoading } = useQuery({
    queryKey: ["series", id],
    queryFn: () => api.getSeries(id),
    refetchInterval: (q) =>
      q.state.data?.episodes.some((e) => ACTIVE_STATUSES.includes(e.status)) ? 2000 : false,
  });

  const makeEpisode = useMutation({
    mutationFn: async (auto: boolean) => {
      const ep = await api.generateNextEpisode(id);
      setAutopilot(ep.id, auto);
      return ep;
    },
    onSuccess: (ep) => {
      queryClient.invalidateQueries({ queryKey: ["series", id] });
      navigate(`/episodes/${ep.id}`);
    },
  });

  const addChar = useMutation({
    mutationFn: () =>
      api.createCharacter(id, { name: newName.trim(), look_description: newLook.trim() }),
    onSuccess: () => {
      setNewName("");
      setNewLook("");
      setShowAdd(false);
      queryClient.invalidateQueries({ queryKey: ["series", id] });
    },
  });

  if (isLoading || !series) {
    return <div className="shimmer h-64 rounded-3xl bg-line/10" aria-label="Loading" />;
  }

  const nextNumber = (series.episodes.length ? Math.max(...series.episodes.map((e) => e.number)) : 0) + 1;

  return (
    <div className="space-y-12">
      <div>
        <Link
          to="/"
          className="mb-4 inline-flex items-center gap-1.5 text-sm font-medium text-muted hover:text-fg"
        >
          <ArrowLeft className="h-4 w-4" /> All dramas
        </Link>
        <div className="glass-strong flex flex-wrap items-center justify-between gap-6 rounded-[2rem] p-6 sm:p-8">
          <div className="max-w-2xl">
            <p className="eyebrow">Your drama</p>
            <h1 className="font-display text-4xl font-semibold sm:text-5xl">{series.title}</h1>
            <p className="mt-3 text-lg leading-relaxed text-muted">{series.premise}</p>
          </div>
          <div className="flex w-full flex-col gap-2 sm:w-auto">
            <button
              onClick={() => makeEpisode.mutate(true)}
              disabled={makeEpisode.isPending}
              className="btn-primary text-lg"
            >
              <Wand2 className="h-5 w-5" />
              {makeEpisode.isPending ? "Starting…" : `Make Episode ${nextNumber}`}
            </button>
            <button
              onClick={() => makeEpisode.mutate(false)}
              disabled={makeEpisode.isPending}
              className="btn-ghost"
            >
              <Eye className="h-4 w-4" /> Let me review the script first
            </button>
          </div>
        </div>
        {makeEpisode.isError && (
          <p role="alert" className="mt-3 text-sm text-red-600 dark:text-coral-400">
            We couldn’t start the episode. Please try again.
          </p>
        )}
      </div>

      {/* Episodes */}
      <section>
        <h2 className="mb-5 font-display text-3xl font-semibold">Episodes</h2>
        {!series.episodes.length ? (
          <div className="glass rounded-3xl p-8 text-center">
            <Clapperboard className="mx-auto mb-3 h-10 w-10 animate-float text-accent" />
            <p className="text-lg font-semibold">No episodes yet</p>
            <p className="mt-1 text-muted">Press “Make Episode 1” above to begin.</p>
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {series.episodes.map((ep, i) => (
              <motion.div
                key={ep.id}
                initial={{ opacity: 0, y: 16 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: i * 0.05 }}
              >
                <TiltCard className="h-full" max={6}>
                  <Link
                    to={`/episodes/${ep.id}`}
                    className="glass flex h-full flex-col rounded-3xl p-5 transition hover:border-amberglow-500/50"
                  >
                    <div className="flex items-center justify-between">
                      <span className="eyebrow">Episode {ep.number}</span>
                      <StatusBadge status={ep.status} />
                    </div>
                    <h3 className="mt-2 font-display text-xl font-semibold">
                      {ep.title || "Untitled — being written"}
                    </h3>
                    <div className="mt-auto pt-5">
                      <div className="h-2 overflow-hidden rounded-full bg-line/10">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-amberglow-400 to-coral-500 transition-all duration-500"
                          style={{ width: `${ep.progress.percent}%` }}
                        />
                      </div>
                      <p className="mt-1.5 text-xs text-muted">
                        {ep.status === "completed"
                          ? "Ready to watch ▶"
                          : `${ep.progress.percent}% complete`}
                      </p>
                    </div>
                  </Link>
                </TiltCard>
              </motion.div>
            ))}
          </div>
        )}
      </section>

      {/* Story memory */}
      <section className="grid gap-5 lg:grid-cols-2">
        <div className="glass rounded-3xl p-6">
          <div className="mb-2 flex items-center gap-2 text-accent">
            <BookOpen className="h-5 w-5" />
            <h2 className="text-lg font-semibold text-fg">The story so far</h2>
          </div>
          <p className="whitespace-pre-line leading-relaxed text-muted">
            {series.summary ||
              "Nothing yet — once Episode 1 is finished, the AI writes a short recap here."}
          </p>
        </div>
        <div className="glass rounded-3xl p-6">
          <div className="mb-2 flex items-center gap-2 text-accent">
            <HelpCircle className="h-5 w-5" />
            <h2 className="text-lg font-semibold text-fg">Mysteries still unsolved</h2>
          </div>
          {series.open_threads.length ? (
            <ul className="space-y-2">
              {series.open_threads.map((t, i) => (
                <li key={i} className="flex gap-2 text-muted">
                  <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-amberglow-500" />
                  {t}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-muted">
              Open questions the next episode can answer will appear here automatically.
            </p>
          )}
        </div>
      </section>

      {/* Cast */}
      <section>
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-display text-3xl font-semibold">Meet the cast</h2>
          <button onClick={() => setShowAdd((v) => !v)} className="btn-ghost">
            {showAdd ? <Plus className="h-4 w-4 rotate-45" /> : <UserPlus className="h-4 w-4" />}
            {showAdd ? "Close" : "Add a character"}
          </button>
        </div>

        {showAdd && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              if (newName.trim() && newLook.trim()) addChar.mutate();
            }}
            className="glass mb-5 grid gap-3 rounded-3xl p-4 md:grid-cols-[1fr_2fr_auto]"
          >
            <input
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Name"
              className="field"
            />
            <input
              required
              value={newLook}
              onChange={(e) => setNewLook(e.target.value)}
              placeholder="What do they look like?"
              className="field"
            />
            <button type="submit" disabled={addChar.isPending} className="btn-primary">
              Add
            </button>
          </form>
        )}

        {series.characters.length ? (
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {series.characters.map((c) => (
              <CharacterCard key={c.id} character={c} seriesId={series.id} />
            ))}
          </div>
        ) : (
          <div className="glass rounded-3xl p-8 text-center text-muted">
            No characters yet — the AI will invent them when it writes Episode 1.
          </div>
        )}
      </section>
    </div>
  );
}
