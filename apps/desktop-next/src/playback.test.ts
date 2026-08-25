import { describe, expect, it, vi } from "vitest";

vi.mock("@tauri-apps/api/core", () => ({
  invoke: vi.fn().mockResolvedValue({}),
}));

vi.mock("./api", () => ({
  getPlaybackTarget: vi.fn().mockResolvedValue({
    playbackUrl: "http://1.2.3.4/live",
    customDnsApplied: true,
    logicalHost: "example.test",
    userAgent: "TV2All/Test",
  }),
}));

describe("playResolvedStream", () => {
  it("chama player_play com URL final, Host lógico e User-Agent", async () => {
    const { invoke } = await import("@tauri-apps/api/core");
    const { playResolvedStream } = await import("./playback");

    await playResolvedStream({ channelId: "Canal", url: "http://example.test/live" });

    expect(invoke).toHaveBeenCalledWith("player_play", {
      channelId: "Canal",
      url: "http://1.2.3.4/live",
      httpHost: "example.test",
      userAgent: "TV2All/Test",
    });
  });
});
