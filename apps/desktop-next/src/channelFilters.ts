import { Channel } from "./types";

export const UNCATEGORIZED_LABEL = "Sem categoria";
export const CATEGORY_SPLIT_PATTERN = /[;/]/;

export function cleanCategoryLabel(value: string | null | undefined): string {
  const normalized = String(value || "").normalize("NFKC").trim().replace(/\s+/g, " ");
  return normalized || UNCATEGORIZED_LABEL;
}

export function categoryKey(value: string): string {
  return cleanCategoryLabel(value).toLocaleLowerCase("pt-BR");
}

export function channelCategoryParts(group: string | null | undefined): Array<{ name: string; key: string }> {
  const cleaned = cleanCategoryLabel(group);
  return cleaned
    .split(CATEGORY_SPLIT_PATTERN)
    .map(cleanCategoryLabel)
    .filter(Boolean)
    .map((name) => ({ name, key: categoryKey(name) }));
}

export function computeCategories(channels: Channel[]): Array<{ name: string; count: number }> {
  const countsMap = new Map<string, { name: string; count: number }>();
  channels.forEach((ch) => {
    if (ch.visible === false) return;
    channelCategoryParts(ch.group).forEach((cat) => {
      const current = countsMap.get(cat.key);
      if (current) current.count += 1;
      else countsMap.set(cat.key, { name: cat.name, count: 1 });
    });
  });
  return Array.from(countsMap.values())
    .filter((cat) => cat.count > 0)
    .sort((a, b) => a.name.localeCompare(b.name, undefined, { sensitivity: "base" }));
}

export function filterChannels(
  channels: Channel[],
  selectedCategory: string,
  searchQuery: string,
  favorites: Set<string>
): Channel[] {
  const query = searchQuery.trim().toLocaleLowerCase("pt-BR");
  return channels.filter((ch) => {
    if (ch.visible === false) return false;
    const chUrl = ch.streamUrl || ch.url || "";
    const isFav = favorites.has(chUrl);
    const matchesCategory =
      selectedCategory === "all" ||
      (selectedCategory === "favorites" && isFav) ||
      (selectedCategory !== "favorites" &&
        channelCategoryParts(ch.group).some((cat) => cat.key === selectedCategory));
    const matchesSearch = query === "" || ch.name.toLocaleLowerCase("pt-BR").includes(query);
    return matchesCategory && matchesSearch;
  });
}
