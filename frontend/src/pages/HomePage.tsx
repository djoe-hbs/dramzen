import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  Dices,
  Film,
  PenLine,
  Plus,
  Sparkles,
  Users,
  Wand2,
  X,
} from "lucide-react";
import { Scene3DSlot } from "../components/Scene3DSlot";
import { api } from "../api";
import { TiltCard } from "../components/TiltCard";
import { setAutopilot } from "../lib/autopilot";
import { GENRES, pickIdea, titleFromPremise, type DramaIdea } from "../lib/ideas";
import { STAGES } from "../lib/stages";
import { useIsDark } from "../lib/theme";



const COVER_GRADIENTS = [
  "from-amberglow-400 to-coral-500",
  "from-plum-400 to-coral-400",
  "from-mint-400 to-plum-500",
  "from-coral-400 to-amberglow-500",
  "from-plum-500 to-amberglow-400",
];
function coverFor(id: number) {
  return COVER_GRADIENTS[id % COVER_GRADIENTS.length];
}

type Mode = "auto" | "own";
type Draft = { name: string; look_description: string };

function Hero({ onStart }: { onStart: () => void }) {
  const dark = useIsDark();
  return (
    <section className="relative grid items-center gap-6 lg:grid-cols-2">
      <div>
        <motion.p
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="eyebrow mb-4 inline-flex items-center gap-2 rounded-full border border-amberglow-500/30 bg-amberglow-500/10 px-3 py-1.5"
        >
          <Sparkles className="h-3.5 w-3.5" /> AI micro-drama studio
        </motion.p>
        <motion.h1
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.08 }}
          className="font-display text-4xl font-semibold leading-[1.05] tracking-tight sm:text-6xl"
        >
          Turn an idea into a{" "}
          <span className="bg-gradient-to-r from-amberglow-500 via-coral-500 to-plum-500 bg-clip-text text-transparent">
            ready-to-watch drama
          </span>
        </motion.h1>
        <motion.p
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.16 }}
          className="mt-5 max-w-lg text-lg leading-relaxed text-muted"
        >
          Write your own story — or press one button and let our AI invent the
          story, the characters, the pictures and the video for you.
        </motion.p>
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.24 }}
          className="mt-8 flex flex-wrap items-center gap-3"
        >
          <button onClick={onStart} className="btn-primary text-lg">
            <Wand2 className="h-5 w-5" /> Create a drama
          </button>
          <a href="#how" className="btn-ghost">
            See how it works
          </a>
        </motion.div>
      </div>

      <div className="relative h-[300px] sm:h-[420px]" aria-hidden>
        <div className="absolute inset-6 rounded-full bg-gradient-to-br from-amberglow-400/30 to-plum-500/30 blur-3xl" />
        <Scene3DSlot dark={dark} />
      </div>
    </section>
  );
}

function CreatePanel({ id }: { id: string }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [mode, setMode] = useState<Mode>("auto");
  const [genre, setGenre] = useState<string | null>(null);
  const [idea, setIdea] = useState<DramaIdea>(() => pickIdea());
  const [shuffleKey, setShuffleKey] = useState(0);

  const [title, setTitle] = useState("");
  const [premise, setPremise] = useState("");
  const [cast, setCast] = useState<Draft[]>([]);
  const [fullAuto, setFullAuto] = useState(false);

  const launch = useMutation({
    mutationFn: async (p: {
      title: string;
      premise: string;
      characters: Draft[];
      auto: boolean;
    }) => {
      const series = await api.createSeries({
        title: p.title,
        premise: p.premise,
        initial_characters: p.characters,
      });
      const ep = await api.generateNextEpisode(series.id);
      setAutopilot(ep.id, p.auto);
      return ep;
    },
    onSuccess: (ep) => {
      queryClient.invalidateQueries({ queryKey: ["series"] });
      navigate(`/episodes/${ep.id}`);
    },
  });

  const shuffle = (g: string | null = genre) => {
    setIdea((prev) => pickIdea(g, prev.title));
    setShuffleKey((k) => k + 1);
  };

  const makeSurprise = () =>
    launch.mutate({
      title: idea.title,
      premise: idea.premise,
      characters: idea.characters,
      auto: true,
    });

  const makeOwn = (e: React.FormEvent) => {
    e.preventDefault();
    if (!premise.trim()) return;
    launch.mutate({
      title: title.trim() || titleFromPremise(premise),
      premise: premise.trim(),
      characters: cast.filter((c) => c.name.trim() && c.look_description.trim()),
      auto: fullAuto,
    });
  };

  return (
    <section id={id} className="scroll-mt-24">
      <div className="glass-strong rounded-[2rem] p-5 sm:p-8">
        <div className="mb-6 text-center">
          <p className="eyebrow">Step 1</p>
          <h2 className="font-display text-3xl font-semibold sm:text-4xl">
            How would you like to start?
          </h2>
        </div>

        {/* Mode switch */}
        <div className="mx-auto mb-7 grid max-w-xl grid-cols-2 gap-2 rounded-2xl bg-sunken/80 p-1.5">
          {(
            [
              ["auto", "Surprise me", <Sparkles key="a" className="h-4 w-4" />],
              ["own", "I have my own idea", <PenLine key="b" className="h-4 w-4" />],
            ] as const
          ).map(([m, label, icon]) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`relative flex items-center justify-center gap-2 rounded-xl px-3 py-3 text-sm font-semibold transition sm:text-base ${
                mode === m ? "text-[#2b1305]" : "text-muted hover:text-fg"
              }`}
            >
              {mode === m && (
                <motion.span
                  layoutId="mode-pill"
                  className="absolute inset-0 rounded-xl bg-gradient-to-r from-amberglow-300 to-amberglow-500 shadow-glow"
                  transition={{ type: "spring", stiffness: 400, damping: 32 }}
                />
              )}
              <span className="relative flex items-center gap-2">
                {icon}
                {label}
              </span>
            </button>
          ))}
        </div>

        <AnimatePresence mode="wait">
          {mode === "auto" ? (
            <motion.div
              key="auto"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="mx-auto max-w-3xl"
            >
              <p className="mb-3 text-center text-muted">
                Pick a mood (or leave it open). We invent everything else.
              </p>
              <div className="mb-6 flex flex-wrap justify-center gap-2">
                {[{ id: null, label: "Any", emoji: "🎲" }, ...GENRES].map((g) => (
                  <button
                    key={g.label}
                    onClick={() => {
                      setGenre(g.id);
                      shuffle(g.id);
                    }}
                    className={`rounded-full border px-4 py-2 text-sm font-medium transition ${
                      genre === g.id
                        ? "border-amberglow-500 bg-amberglow-500/15 text-accent"
                        : "border-line/15 bg-panel/50 hover:border-line/30"
                    }`}
                  >
                    <span className="mr-1.5">{g.emoji}</span>
                    {g.label}
                  </button>
                ))}
              </div>

              <AnimatePresence mode="wait">
                <motion.div
                  key={shuffleKey}
                  initial={{ opacity: 0, rotateX: -25, y: 12 }}
                  animate={{ opacity: 1, rotateX: 0, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.3 }}
                  style={{ transformPerspective: 900 }}
                  className="rounded-3xl border border-line/10 bg-panel/70 p-6 text-left"
                >
                  <div className="mb-1 flex items-center justify-between gap-3">
                    <span className="eyebrow">{idea.genre} · your drama idea</span>
                    <button
                      onClick={() => shuffle()}
                      className="btn-ghost !px-3 !py-2"
                      aria-label="Show me a different idea"
                    >
                      <Dices className="h-4 w-4" /> Different idea
                    </button>
                  </div>
                  <h3 className="font-display text-2xl font-semibold sm:text-3xl">
                    {idea.title}
                  </h3>
                  <p className="mt-2 leading-relaxed text-muted">{idea.premise}</p>
                  <div className="mt-4 flex flex-wrap gap-2">
                    {idea.characters.map((c) => (
                      <span
                        key={c.name}
                        className="rounded-full border border-line/10 bg-sunken/70 px-3 py-1.5 text-sm"
                      >
                        🎭 {c.name}
                      </span>
                    ))}
                  </div>
                </motion.div>
              </AnimatePresence>

              <div className="mt-6 flex flex-col items-center gap-2">
                <button
                  onClick={makeSurprise}
                  disabled={launch.isPending}
                  className="btn-primary w-full text-lg sm:w-auto sm:min-w-[320px]"
                >
                  <Wand2 className="h-5 w-5" />
                  {launch.isPending ? "Setting up your studio…" : "Generate my drama"}
                </button>
                <p className="text-sm text-muted">
                  One click. We write, paint, film and edit it for you.
                </p>
              </div>
            </motion.div>
          ) : (
            <motion.form
              key="own"
              onSubmit={makeOwn}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              className="mx-auto max-w-3xl space-y-5"
            >
              <div>
                <label htmlFor="premise" className="mb-2 block font-semibold">
                  What is your story about?
                </label>
                <textarea
                  id="premise"
                  rows={4}
                  required
                  value={premise}
                  onChange={(e) => setPremise(e.target.value)}
                  placeholder="e.g. Two neighbours who never speak discover they have been writing letters to each other for years — without knowing it."
                  className="field resize-none"
                />
                <p className="mt-1.5 text-sm text-muted">
                  A sentence or two is enough. The AI fills in the rest.
                </p>
              </div>

              <div>
                <label htmlFor="title" className="mb-2 block font-semibold">
                  Title <span className="font-normal text-muted">(optional)</span>
                </label>
                <input
                  id="title"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="We’ll make one up if you leave this empty"
                  className="field"
                />
              </div>

              <div>
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-semibold">
                    Characters <span className="font-normal text-muted">(optional)</span>
                  </span>
                  <button
                    type="button"
                    onClick={() => setCast((c) => [...c, { name: "", look_description: "" }])}
                    className="btn-ghost !px-3 !py-2"
                  >
                    <Plus className="h-4 w-4" /> Add a character
                  </button>
                </div>
                {cast.length === 0 ? (
                  <p className="rounded-2xl border border-dashed border-line/20 p-4 text-center text-sm text-muted">
                    No characters added — the AI will invent them for you.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {cast.map((c, i) => (
                      <motion.div
                        key={i}
                        initial={{ opacity: 0, scale: 0.97 }}
                        animate={{ opacity: 1, scale: 1 }}
                        className="relative grid gap-2 rounded-2xl border border-line/10 bg-panel/60 p-3 sm:grid-cols-[1fr_2fr]"
                      >
                        <input
                          value={c.name}
                          onChange={(e) =>
                            setCast((cs) =>
                              cs.map((x, j) => (j === i ? { ...x, name: e.target.value } : x))
                            )
                          }
                          placeholder="Name"
                          className="field !py-2.5"
                        />
                        <input
                          value={c.look_description}
                          onChange={(e) =>
                            setCast((cs) =>
                              cs.map((x, j) =>
                                j === i ? { ...x, look_description: e.target.value } : x
                              )
                            )
                          }
                          placeholder="What do they look like? e.g. tall, red coat, kind eyes"
                          className="field !py-2.5"
                        />
                        <button
                          type="button"
                          aria-label="Remove character"
                          onClick={() => setCast((cs) => cs.filter((_, j) => j !== i))}
                          className="absolute -right-2 -top-2 flex h-7 w-7 items-center justify-center rounded-full border border-line/20 bg-panel text-muted hover:text-fg"
                        >
                          <X className="h-4 w-4" />
                        </button>
                      </motion.div>
                    ))}
                  </div>
                )}
              </div>

              <label className="flex cursor-pointer items-start gap-3 rounded-2xl border border-line/10 bg-panel/60 p-4">
                <input
                  type="checkbox"
                  checked={fullAuto}
                  onChange={(e) => setFullAuto(e.target.checked)}
                  className="mt-1 h-5 w-5 accent-amberglow-500"
                />
                <span>
                  <span className="block font-semibold">Make it all automatically</span>
                  <span className="text-sm text-muted">
                    Skip the script check. Leave this off if you want to read and edit the script
                    before filming starts.
                  </span>
                </span>
              </label>

              <button
                type="submit"
                disabled={launch.isPending || !premise.trim()}
                className="btn-primary w-full text-lg"
              >
                <Wand2 className="h-5 w-5" />
                {launch.isPending ? "Setting up your studio…" : "Create my drama"}
              </button>
            </motion.form>
          )}
        </AnimatePresence>

        {launch.isError && (
          <p
            role="alert"
            className="mx-auto mt-5 max-w-xl rounded-2xl border border-coral-500/40 bg-coral-500/10 p-3 text-center text-sm text-red-700 dark:text-coral-400"
          >
            We couldn’t start your drama. Please check the server is running and try again.
          </p>
        )}
      </div>
    </section>
  );
}

function HowItWorks() {
  return (
    <section id="how" className="scroll-mt-24">
      <div className="mb-8 text-center">
        <p className="eyebrow">Behind the scenes</p>
        <h2 className="font-display text-3xl font-semibold sm:text-4xl">
          Six simple steps, done for you
        </h2>
        <p className="mx-auto mt-3 max-w-xl text-muted">
          Just like a real film crew — except the crew is AI, and it works in minutes.
        </p>
      </div>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {STAGES.map((s, i) => (
          <motion.div
            key={s.id}
            initial={{ opacity: 0, y: 24 }}
            whileInView={{ opacity: 1, y: 0 }}
            viewport={{ once: true, margin: "-40px" }}
            transition={{ delay: i * 0.06 }}
          >
            <TiltCard className="glass h-full rounded-3xl p-6">
              <div className="mb-3 flex items-center justify-between">
                <span
                  style={{ transform: "translateZ(30px)" }}
                  className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-amberglow-300/70 to-coral-400/70 text-3xl shadow-glow"
                >
                  {s.emoji}
                </span>
                <span className="font-display text-4xl font-semibold text-line/20">{i + 1}</span>
              </div>
              <h3 className="text-xl font-semibold">{s.title}</h3>
              <p className="mt-1 text-xs font-semibold uppercase tracking-wider text-accent">
                {s.who}
              </p>
              <p className="mt-2 leading-relaxed text-muted">{s.explain}</p>
            </TiltCard>
          </motion.div>
        ))}
      </div>
    </section>
  );
}

function Gallery() {
  const { data: list, isLoading } = useQuery({
    queryKey: ["series"],
    queryFn: api.listSeries,
  });

  return (
    <section>
      <div className="mb-6 flex items-end justify-between">
        <div>
          <p className="eyebrow">Your library</p>
          <h2 className="font-display text-3xl font-semibold sm:text-4xl">Your dramas</h2>
        </div>
        {!!list?.length && <span className="text-muted">{list.length} total</span>}
      </div>

      {isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <div key={i} className="shimmer h-48 rounded-3xl bg-line/10" />
          ))}
        </div>
      ) : !list?.length ? (
        <div className="glass rounded-3xl p-10 text-center">
          <Film className="mx-auto mb-3 h-10 w-10 animate-float text-accent" />
          <p className="text-lg font-semibold">Nothing here yet</p>
          <p className="mt-1 text-muted">Your first drama will show up here — create one above!</p>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {list.map((s, i) => (
            <motion.div
              key={s.id}
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: i * 0.05 }}
            >
              <TiltCard className="h-full" max={6}>
                <Link
                  to={`/series/${s.id}`}
                  className="glass group flex h-full flex-col overflow-hidden rounded-3xl transition hover:border-amberglow-500/50"
                >
                  <div
                    className={`relative flex h-28 items-end bg-gradient-to-br p-4 ${coverFor(s.id)}`}
                  >
                    <span className="absolute right-4 top-3 font-display text-6xl font-semibold text-white/25">
                      {s.title.slice(0, 1).toUpperCase()}
                    </span>
                    <div className="perforation absolute inset-x-0 bottom-0 h-4 opacity-60" />
                  </div>
                  <div className="flex flex-1 flex-col p-5">
                    <h3 className="font-display text-xl font-semibold">{s.title}</h3>
                    <p className="mt-1 line-clamp-2 text-sm text-muted">{s.premise}</p>
                    <div className="mt-auto flex gap-2 pt-4 text-sm">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-line/10 px-3 py-1">
                        <Film className="h-3.5 w-3.5" /> {s.episode_count}{" "}
                        {s.episode_count === 1 ? "episode" : "episodes"}
                      </span>
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-line/10 px-3 py-1">
                        <Users className="h-3.5 w-3.5" /> {s.character_count}
                      </span>
                    </div>
                  </div>
                </Link>
              </TiltCard>
            </motion.div>
          ))}
        </div>
      )}
    </section>
  );
}

export function HomePage() {
  return (
    <div className="space-y-20 sm:space-y-28">
      <Hero
        onStart={() =>
          document.getElementById("create")?.scrollIntoView({ behavior: "smooth", block: "start" })
        }
      />
      <CreatePanel id="create" />
      <HowItWorks />
      <Gallery />
    </div>
  );
}
