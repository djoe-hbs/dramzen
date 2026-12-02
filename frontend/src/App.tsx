import { BrowserRouter, Link, Route, Routes, useLocation } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import { Clapperboard, Moon, Sun } from "lucide-react";
import { api } from "./api";
import { useTheme } from "./lib/theme";
import { HomePage } from "./pages/HomePage";
import { SeriesDetailPage } from "./pages/SeriesDetailPage";
import { EpisodeViewPage } from "./pages/EpisodeViewPage";

function Layout({ children }: { children: React.ReactNode }) {
  const { theme, toggle } = useTheme();
  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    refetchInterval: 30000,
  });

  return (
    <div className="relative min-h-screen">
      <div className="aurora" aria-hidden />
      <div className="grain" aria-hidden />

      <header className="sticky top-0 z-30 border-b border-line/10 bg-page/70 backdrop-blur-xl">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3 sm:px-6">
          <Link to="/" className="flex items-center gap-3">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-gradient-to-br from-amberglow-400 to-coral-500 text-white shadow-glow">
              <Clapperboard className="h-5 w-5" />
            </span>
            <span className="font-display text-2xl font-semibold tracking-tight">Dramzen</span>
          </Link>

          <div className="flex items-center gap-3">
            {health && (
              <span
                title={
                  health.mode === "gpu"
                    ? "Connected to the real AI video engine"
                    : "Running with sample AI so you can try everything instantly"
                }
                className="hidden items-center gap-2 rounded-full border border-line/15 bg-panel/60 px-3 py-1.5 text-xs font-medium sm:inline-flex"
              >
                <span
                  className={`h-2 w-2 rounded-full ${
                    health.mode === "gpu" ? "bg-mint-500" : "bg-amberglow-500"
                  }`}
                />
                {health.mode === "gpu" ? "Live AI engine" : "Demo engine"}
              </span>
            )}
            <button
              onClick={toggle}
              aria-label={theme === "light" ? "Switch to dark theme" : "Switch to light theme"}
              title={theme === "light" ? "Dark mode" : "Light mode"}
              className="flex h-10 w-10 items-center justify-center rounded-full border border-line/15 bg-panel/60 transition hover:bg-panel focus:outline-none focus-visible:ring-4 focus-visible:ring-amberglow-400/40"
            >
              <AnimatePresence mode="wait" initial={false}>
                <motion.span
                  key={theme}
                  initial={{ rotate: -90, opacity: 0, scale: 0.6 }}
                  animate={{ rotate: 0, opacity: 1, scale: 1 }}
                  exit={{ rotate: 90, opacity: 0, scale: 0.6 }}
                  transition={{ duration: 0.18 }}
                >
                  {theme === "light" ? <Moon className="h-5 w-5" /> : <Sun className="h-5 w-5" />}
                </motion.span>
              </AnimatePresence>
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-10">{children}</main>

      <footer className="mx-auto max-w-6xl px-6 pb-10 text-center text-xs text-muted">
        Dramzen · AI micro-drama studio
      </footer>
    </div>
  );
}

function AnimatedRoutes() {
  const location = useLocation();
  return (
    <motion.div
      key={location.pathname}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
    >
      <Routes location={location}>
        <Route path="/" element={<HomePage />} />
        <Route path="/series/:seriesId" element={<SeriesDetailPage />} />
        <Route path="/episodes/:episodeId" element={<EpisodeViewPage />} />
      </Routes>
    </motion.div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <AnimatedRoutes />
      </Layout>
    </BrowserRouter>
  );
}
