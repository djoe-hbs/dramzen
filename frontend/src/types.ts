export type EpisodeStatus =
  | "pending"
  | "scripting"
  | "review"
  | "keyframing"
  | "animating"
  | "stitching"
  | "updating_memory"
  | "completed"
  | "failed";

export type ShotStatus =
  | "pending"
  | "keyframing"
  | "keyframe_done"
  | "animating"
  | "completed"
  | "failed";

export interface Character {
  id: number;
  series: number;
  name: string;
  look_description: string;
  reference_image: string | null;
  created_at: string;
  updated_at: string;
}

export interface CharacterBrief {
  id: number;
  name: string;
  reference_image: string | null;
}

export interface EpisodeProgress {
  total_shots: number;
  keyframes_done: number;
  clips_done: number;
  percent: number;
}

export interface Shot {
  id: number;
  episode: number;
  order: number;
  scene_id: string;
  prompt: string;
  characters: number[];
  characters_detail: CharacterBrief[];
  keyframe: string | null;
  clip: string | null;
  status: ShotStatus;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface EpisodeSummary {
  id: number;
  series: number;
  number: number;
  title: string;
  status: EpisodeStatus;
  final_video: string | null;
  error_message: string;
  progress: EpisodeProgress;
  created_at: string;
  updated_at: string;
}

export interface EpisodeDetail extends EpisodeSummary {
  series_title: string;
  script: string;
  shots: Shot[];
}

export interface SeriesListItem {
  id: number;
  title: string;
  premise: string;
  summary: string;
  open_threads: string[];
  episode_count: number;
  character_count: number;
  created_at: string;
  updated_at: string;
}

export interface SeriesDetail {
  id: number;
  title: string;
  premise: string;
  summary: string;
  open_threads: string[];
  characters: Character[];
  episodes: EpisodeSummary[];
  created_at: string;
  updated_at: string;
}

export interface HealthStatus {
  status: string;
  mode: "mock" | "gpu";
  gpu_server_configured: boolean;
}
