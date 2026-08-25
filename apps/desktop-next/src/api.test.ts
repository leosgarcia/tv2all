import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthRequiredError, exportBackup, fetchCatalog, importBackup } from "./api";

describe("api client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("envia parental_unlocked ao buscar catálogo", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ channels: [], categories: [] }),
    });
    vi.stubGlobal("fetch", fetchMock);

    await fetchCatalog("profile-1", false, true);

    expect(fetchMock.mock.calls[0][0]).toContain("parental_unlocked=true");
  });

  it("converte 401 de catálogo em AuthRequiredError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 401, json: async () => ({}) }));
    await expect(fetchCatalog("profile-auth", true, false)).rejects.toBeInstanceOf(AuthRequiredError);
  });

  it("envia caminho para exportação e importação de backup", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => ({ ok: true }) });
    vi.stubGlobal("fetch", fetchMock);

    await exportBackup("C:\\backup\\tv2all.json");
    await importBackup("C:\\backup\\tv2all.json");

    expect(fetchMock.mock.calls[0][1].body).toBe(JSON.stringify({ path: "C:\\backup\\tv2all.json" }));
    expect(fetchMock.mock.calls[1][1].body).toBe(JSON.stringify({ path: "C:\\backup\\tv2all.json" }));
  });
});
