import { invoke } from "@tauri-apps/api/core";
import { Channel, Category, SourceProfile, AppSettings, EpgProgram, VodItem } from "./types";

const API_BASE = "http://127.0.0.1:8765";

// Cache em memória no frontend para deduplicar requisições de logos
const logoCache = new Map<string, string | null>();
const pendingLogoRequests = new Map<string, Promise<string | null>>();
const profilesCache = new Map<string, SourceProfile[]>();
const catalogCache = new Map<string, { status: string; channels: Channel[]; categories: Category[]; movies?: VodItem[]; series?: VodItem[]; stale?: boolean; error?: string }>();
const seriesDetailCache = new Map<string, import("./types").SeriesDetailData>();

export class AuthRequiredError extends Error {
  constructor(message = "Autenticação da fonte necessária") {
    super(message);
    this.name = "AuthRequiredError";
  }
}

function catalogCacheKey(profileId: string, forceRefresh: boolean, parentalUnlocked: boolean): string {
  return `${profileId}:${forceRefresh ? "force" : "cached"}:${parentalUnlocked ? "unlocked" : "locked"}`;
}

function clearCatalogCache(profileId: string) {
  for (const key of Array.from(catalogCache.keys())) {
    if (key.startsWith(`${profileId}:`)) {
      catalogCache.delete(key);
    }
  }
}

export async function fetchHealth(): Promise<{ status: string }> {
  const res = await fetch(`${API_BASE}/health`);
  return res.json();
}

export async function fetchProfiles(): Promise<SourceProfile[]> {
  const cached = profilesCache.get("profiles");
  if (cached) return cached;
  const res = await fetch(`${API_BASE}/profiles`);
  const data = await res.json();
  profilesCache.set("profiles", data);
  return data;
}

export async function createProfile(payload: Partial<SourceProfile> & { password?: string }): Promise<SourceProfile> {
  const res = await fetch(`${API_BASE}/profiles`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  profilesCache.delete("profiles");
  return res.json();
}

export async function updateProfile(profileId: string, payload: Partial<SourceProfile> & { password?: string }): Promise<SourceProfile> {
  const res = await fetch(`${API_BASE}/profiles/${profileId}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
    throw new Error(err.detail || `Falha ao atualizar fonte (${res.status})`);
  }
  profilesCache.delete("profiles");
  clearCatalogCache(profileId);
  return res.json();
}

export async function deleteProfile(profileId: string): Promise<void> {
  await fetch(`${API_BASE}/profiles/${profileId}`, { method: "DELETE" });
  profilesCache.delete("profiles");
  clearCatalogCache(profileId);
}

export async function reauthenticateProfile(profileId: string, password: string, rememberPassword = false): Promise<{ ok: boolean }> {
  const res = await fetch(`${API_BASE}/profiles/${profileId}/reauth`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ password, remember_password: rememberPassword }),
  });
  if (!res.ok) {
    throw new Error("Falha ao reautenticar a fonte");
  }
  profilesCache.delete("profiles");
  clearCatalogCache(profileId);
  return res.json();
}

export async function fetchCatalog(profileId: string, forceRefresh = false, parentalUnlocked = false): Promise<{
  status: string;
  channels: Channel[];
  categories: Category[];
  movies?: VodItem[];
  series?: VodItem[];
  stale?: boolean;
  error?: string;
}> {
  const cacheKey = catalogCacheKey(profileId, forceRefresh, parentalUnlocked);
  const cached = catalogCache.get(cacheKey);
  if (cached && !forceRefresh) return cached;
  const params = new URLSearchParams({
    force_refresh: String(forceRefresh),
    parental_unlocked: String(parentalUnlocked),
  });
  const res = await fetch(`${API_BASE}/catalog/${profileId}?${params.toString()}`);
  if (!res.ok) {
    if (res.status === 401) {
      throw new AuthRequiredError();
    }
    const err = await res.json().catch(() => ({ detail: "Falha ao carregar catálogo" }));
    throw new Error(err.detail || `Falha ao carregar catálogo (${res.status})`);
  }
  const data = await res.json();

  const rawChannels = data.channels || [];
  const normalizedChannels: Channel[] = rawChannels.map((ch: any, idx: number) => {
    const rawGroup = ch.group ? String(ch.group).trim().replace(/\s+/g, " ") : "Sem categoria";
    const streamUrl = ch.url || ch.streamUrl || "";
    const logoUrl = ch.logo || ch.logoUrl || null;
    const isFavorite = Boolean(ch.favorite || ch.isFavorite);
    const id = ch.id || ch.stream_id || `ch_${idx}_${streamUrl}`;

    return {
      id,
      name: ch.name || "Canal sem nome",
      group: rawGroup || "Sem categoria",
      logoUrl,
      logo: logoUrl,
      streamUrl,
      url: streamUrl,
      isFavorite,
      favorite: isFavorite,
      epg_id: ch.epg_id || null,
      tvg_name: ch.tvg_name || null,
      stream_id: ch.stream_id || id,
      adult: Boolean(ch.adult),
      visible: ch.visible !== false,
    };
  });

  const normalized = {
    status: data.status || "ok",
    channels: normalizedChannels,
    categories: data.categories || [],
    movies: data.vod_movies || [],
    series: data.vod_series || [],
    stale: Boolean(data.stale),
    error: data.error || undefined,
  };
  catalogCache.set(cacheKey, normalized);
  return normalized;
}

export async function fetchFavorites(): Promise<string[]> {
  const res = await fetch(`${API_BASE}/favorites`);
  return res.json();
}

export async function toggleFavorite(url: string): Promise<{ favorite: boolean; key: string }> {
  const res = await fetch(`${API_BASE}/favorites/toggle`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  return res.json();
}

export async function fetchSettings(): Promise<AppSettings> {
  const res = await fetch(`${API_BASE}/settings`);
  return res.json();
}

export async function updateSettings(settings: Partial<AppSettings>): Promise<AppSettings> {
  const res = await fetch(`${API_BASE}/settings`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(settings),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Falha ao salvar configurações" }));
    throw new Error(err.detail || "Falha ao salvar configurações");
  }
  return res.json();
}

export async function testDnsResolution(payload: {
  host: string;
  dns_mode: string;
  dns_servers?: string[];
  allow_local_network?: boolean;
}): Promise<import("./types").DnsTestResult> {
  const res = await fetch(`${API_BASE}/dns/test`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return res.json();
}

export async function getPlaybackTarget(url: string): Promise<import("./types").PlaybackTarget> {
  const res = await fetch(`${API_BASE}/playback-target`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) {
    throw new Error("Falha ao resolver destino de reprodução");
  }
  return res.json();
}

export async function fetchShortEpg(profileId: string, streamId: string): Promise<EpgProgram[]> {
  const res = await fetch(`${API_BASE}/epg/${profileId}/current/${streamId}`);
  if (!res.ok) return [];
  const data = await res.json();
  return data.programs || [];
}

export async function setParentalPin(pin: string): Promise<{ ok: boolean }> {
  const res = await fetch(`${API_BASE}/parental/pin`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin }),
  });
  return res.json();
}

export async function verifyParentalPin(pin: string): Promise<{ ok: boolean }> {
  const res = await fetch(`${API_BASE}/parental/verify`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin }),
  });
  return res.json();
}

export async function exportBackup(path: string): Promise<{ ok: boolean }> {
  const res = await fetch(`${API_BASE}/backup/export`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });
  if (!res.ok) {
    throw new Error("Falha ao exportar backup");
  }
  return res.json();
}

export async function importBackup(path: string): Promise<{ ok: boolean }> {
  const res = await fetch(`${API_BASE}/backup/import`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });
  if (!res.ok) {
    throw new Error("Arquivo de backup inválido ou incompatível");
  }
  profilesCache.delete("profiles");
  catalogCache.clear();
  return res.json();
}

/**
 * Busca de forma segura e deduplicada a logo do canal através do backend Tauri / cache local.
 * Nunca renderiza diretamente URL remota sem passar pela camada de cache seguro.
 */
export async function fetchChannelLogo(logoUrl: string | null | undefined): Promise<string | null> {
  if (!logoUrl || typeof logoUrl !== "string" || logoUrl.trim().length < 4) {
    return null;
  }

  const trimmed = logoUrl.trim();
  if (logoCache.has(trimmed)) {
    return logoCache.get(trimmed) || null;
  }

  if (pendingLogoRequests.has(trimmed)) {
    return pendingLogoRequests.get(trimmed)!;
  }

  const reqPromise = (async () => {
    try {
      // 1. Tenta buscar via comando Tauri nativo (Rust)
      const dataUrl = await invoke<string>("get_channel_logo", { url: trimmed });
      if (dataUrl && dataUrl.startsWith("data:image/")) {
        logoCache.set(trimmed, dataUrl);
        return dataUrl;
      }
    } catch {
      // Fallback para endpoint local FastAPI
      try {
        const resp = await fetch(`${API_BASE}/logo/data?url=${encodeURIComponent(trimmed)}`);
        if (resp.ok) {
          const json = await resp.json();
          if (json.data_url) {
            logoCache.set(trimmed, json.data_url);
            return json.data_url;
          }
        }
      } catch {
        // Falha segura sem vazar dados
      }
    }

    logoCache.set(trimmed, null);
    return null;
  })();

  pendingLogoRequests.set(trimmed, reqPromise);
  reqPromise.finally(() => {
    pendingLogoRequests.delete(trimmed);
  });

  return reqPromise;
}

export async function fetchSeriesDetail(profileId: string, seriesId: string): Promise<import("./types").SeriesDetailData> {
  const cacheKey = `${profileId}:${seriesId}`;
  const cached = seriesDetailCache.get(cacheKey);
  if (cached) return cached;
  const res = await fetch(`${API_BASE}/series/${profileId}/${seriesId}`);
  if (!res.ok) {
    throw new Error("Falha ao carregar detalhes e episódios da série");
  }
  const data = await res.json();
  seriesDetailCache.set(cacheKey, data);
  return data;
}

export async function buildCatchupUrl(channelUrl: string, startIso: string, durationSecs = 7200): Promise<string> {
  const res = await fetch(`${API_BASE}/catchup/url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ channel_url: channelUrl, start_iso: startIso, duration_secs: durationSecs }),
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Canal sem suporte a Catch-up" }));
    throw new Error(err.detail || "Canal sem suporte a Catch-up");
  }
  const data = await res.json();
  return data.url;
}

export async function syncEpg(profileId: string): Promise<{ channels: number; programs: number }> {
  const res = await fetch(`${API_BASE}/epg/${profileId}/sync`, { method: "POST" });
  if (!res.ok) {
    throw new Error("Falha ao sincronizar EPG XMLTV");
  }
  return res.json();
}
