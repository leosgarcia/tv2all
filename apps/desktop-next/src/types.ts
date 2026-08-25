export interface LiveChannel {
  id: string;
  name: string;
  group: string | null;
  logoUrl: string | null;
  streamUrl?: string;
  isFavorite: boolean;
  url?: string;
  logo?: string | null;
  epg_id?: string | null;
  tvg_name?: string | null;
  stream_id?: string;
  favorite?: boolean;
  adult?: boolean;
  visible?: boolean;
}

export type Channel = LiveChannel;

export interface Category {
  name: string;
  count: number;
}

export interface SourceProfile {
  profile_id: string;
  name: string;
  source_type: "m3u" | "xtream" | "stalker";
  source: string;
  username?: string | null;
  has_password?: boolean;
  remember_password?: boolean;
  epg_url?: string | null;
  enabled?: boolean;
}

export interface AppSettings {
  active_profile_id?: string | null;
  dns_mode?: "system" | "cloudflare" | "google" | "quad9" | "custom" | string;
  dns_servers?: string[];
  allow_local_network?: boolean;
  hwdec?: string;
  cache_secs?: number;
  user_agent?: string;
  disclaimer_accepted?: boolean;
  parental_pin_hash?: string | null;
}


export interface PlaybackTarget {
  originalScheme: "http" | "https";
  playbackUrl: string;
  logicalHost: string;
  userAgent?: string | null;
  resolvedIp?: string | null;
  ipFamily?: string | null;
  dnsMode: "system" | "cloudflare" | "google" | "quad9" | "custom" | string;
  customDnsApplied: boolean;
  decisionMessage: string;
  dnsResolved: boolean;
}

export interface DnsTestResult {
  status: "resolved" | "unresolved" | "timeout" | "invalid" | "system";
  message: string;
  ip_family?: string | null;
  masked_ip?: string | null;
  ips_count: number;
}

export interface EpgProgram {
  title: string;
  description: string;
  start: string;
  stop: string;
  channel_id: string;
}

export interface VodItem {
  id?: string;
  stream_id?: string;
  name?: string;
  title?: string;
  stream_type?: "movie" | "series";
  type?: "movie" | "series";
  category_id?: string;
  container_extension?: string;
  poster_url?: string;
  poster?: string;
  backdrop_url?: string;
  rating?: number | string;
  plot?: string;
  release_date?: string;
  year?: string;
  genre?: string;
  direct_source?: string;
  custom_data?: Record<string, any>;
}

export interface SeriesEpisode {
  id: string;
  episode_num: number;
  season_num?: number;
  title?: string;
  name?: string;
  container_extension?: string;
  plot?: string;
  duration_secs?: number;
  rating?: number;
  direct_source: string;
  info?: {
    movie_image?: string;
    plot?: string;
    duration_secs?: number;
    duration?: string;
  };
}

export interface SeriesDetailData {
  info: {
    name?: string;
    title?: string;
    cover?: string;
    plot?: string;
    cast?: string;
    director?: string;
    genre?: string;
    releaseDate?: string;
    release_date?: string;
    rating?: string | number;
    backdrop_path?: string[];
    youtube_trailer?: string;
  };
  seasons: Record<string, SeriesEpisode[]>;
}
