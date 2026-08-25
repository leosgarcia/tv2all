import { describe, expect, it } from "vitest";
import { categoryKey, channelCategoryParts, computeCategories, filterChannels } from "./channelFilters";
import { Channel } from "./types";

const channels: Channel[] = [
  { id: "1", name: "Canal News", group: " News ", logoUrl: null, isFavorite: false, streamUrl: "http://a/1" },
  { id: "2", name: "Canal Educação", group: "Culture; Education ;Public", logoUrl: null, isFavorite: false, streamUrl: "http://a/2" },
  { id: "3", name: "Filme", group: "Movies", logoUrl: null, isFavorite: false, streamUrl: "http://a/3" },
  { id: "4", name: "Oculto", group: "Adult", logoUrl: null, isFavorite: false, streamUrl: "http://a/4", visible: false },
];

describe("channelFilters", () => {
  it("normaliza e divide categorias compostas", () => {
    expect(channelCategoryParts(" Culture; Education ;Public ").map((cat) => cat.name)).toEqual([
      "Culture",
      "Education",
      "Public",
    ]);
    expect(categoryKey("  EDUCAÇÃO  ")).toBe("educação");
  });

  it("calcula categorias sem canais invisíveis", () => {
    expect(computeCategories(channels).map((cat) => `${cat.name}:${cat.count}`)).toEqual([
      "Culture:1",
      "Education:1",
      "Movies:1",
      "News:1",
      "Public:1",
    ]);
  });

  it("filtra por categoria, favoritos e busca", () => {
    expect(filterChannels(channels, categoryKey("Education"), "", new Set()).map((ch) => ch.id)).toEqual(["2"]);
    expect(filterChannels(channels, "favorites", "", new Set(["http://a/3"])).map((ch) => ch.id)).toEqual(["3"]);
    expect(filterChannels(channels, "all", "news", new Set()).map((ch) => ch.id)).toEqual(["1"]);
  });
});
