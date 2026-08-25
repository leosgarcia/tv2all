export const DEFAULT_USER_AGENT = "TV2All/2.4.0 (Windows; Desktop Player Pro)";

export function validateUserAgent(value: string): string | null {
  const trimmed = value.trim();
  if (trimmed.length < 8 || trimmed.length > 200) return "User-Agent deve ter entre 8 e 200 caracteres.";
  if (/[\r\n]/.test(trimmed)) return "User-Agent não pode conter quebras de linha.";
  return null;
}
