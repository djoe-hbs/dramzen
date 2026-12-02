import type {
  Character,
  EpisodeDetail,
  HealthStatus,
  SeriesDetail,
  SeriesListItem,
  Shot,
} from "./types";

const BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");

export function apiUrl(path: string): string {
  return `${BASE}${path}`;
}

export function mediaUrl(path: string | null): string | null {
  if (!path) return null;
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${BASE}${path.startsWith("/") ? "" : "/"}${path}`;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const headers: Record<string, string> = {};
  if (!(init?.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const resp = await fetch(apiUrl(path), {
    ...init,
    headers: {
      ...headers,
      ...(init?.headers as Record<string, string> | undefined),
    },
  });

  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(text || `HTTP ${resp.status}`);
  }

  if (resp.status === 204) {
    return undefined as T;
  }
  return (await resp.json()) as T;
}

export const api = {
  getHealth: () => request<HealthStatus>("/api/health/"),

  listSeries: () => request<SeriesListItem[]>("/api/series/"),

  createSeries: (payload: {
    title: string;
    premise: string;
    initial_characters?: { name: string; look_description: string }[];
  }) =>
    request<SeriesListItem>("/api/series/", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getSeries: (seriesId: number) =>
    request<SeriesDetail>(`/api/series/${seriesId}/`),

  createCharacter: (
    seriesId: number,
    payload: { name: string; look_description: string }
  ) =>
    request<Character>(`/api/series/${seriesId}/characters/`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateCharacter: (
    characterId: number,
    payload: { name?: string; look_description?: string }
  ) =>
    request<Character>(`/api/characters/${characterId}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  uploadCharacterReference: (characterId: number, file: File) => {
    const formData = new FormData();
    formData.append("reference_image", file);
    return request<Character>(`/api/characters/${characterId}/`, {
      method: "PATCH",
      body: formData,
    });
  },

  regenerateCharacterReference: (characterId: number) =>
    request<Character>(`/api/characters/${characterId}/regenerate-reference/`, {
      method: "POST",
    }),

  generateNextEpisode: (seriesId: number) =>
    request<EpisodeDetail>(`/api/series/${seriesId}/episodes/generate/`, {
      method: "POST",
    }),

  getEpisode: (episodeId: number) =>
    request<EpisodeDetail>(`/api/episodes/${episodeId}/`),

  updateEpisode: (
    episodeId: number,
    payload: { title?: string; script?: string }
  ) =>
    request<EpisodeDetail>(`/api/episodes/${episodeId}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  approveEpisode: (
    episodeId: number,
    payload?: { title?: string; script?: string }
  ) =>
    request<EpisodeDetail>(`/api/episodes/${episodeId}/approve/`, {
      method: "POST",
      body: JSON.stringify(payload || {}),
    }),

  resumeEpisode: (episodeId: number) =>
    request<EpisodeDetail>(`/api/episodes/${episodeId}/resume/`, {
      method: "POST",
    }),

  updateShot: (
    shotId: number,
    payload: { prompt?: string; scene_id?: string; characters?: number[] }
  ) =>
    request<Shot>(`/api/shots/${shotId}/`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  regenerateShot: (shotId: number, payload?: { prompt?: string }) =>
    request<Shot>(`/api/shots/${shotId}/regenerate/`, {
      method: "POST",
      body: JSON.stringify(payload || {}),
    }),
};
