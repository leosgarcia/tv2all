import { invoke } from "@tauri-apps/api/core";
import { getPlaybackTarget } from "./api";
import { PlaybackTarget } from "./types";

export interface PlayResolvedStreamInput {
  channelId: string;
  url: string;
}

export async function playResolvedStream(input: PlayResolvedStreamInput): Promise<PlaybackTarget> {
  const target = await getPlaybackTarget(input.url);
  await invoke("player_play", {
    channelId: input.channelId,
    url: target.playbackUrl,
    httpHost: target.customDnsApplied ? target.logicalHost : undefined,
    userAgent: target.userAgent || undefined,
  });
  return target;
}

export function safePlaybackErrorMessage(fallback = "Falha ao iniciar reprodução."): string {
  return fallback;
}
