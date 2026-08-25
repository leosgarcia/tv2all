# Relatório Técnico: Paridade da TV Ao Vivo (Categorias, Logos e Sidebar)

> Documento histórico. Para o estado atual da interface e do player, consulte `design-system.md`, `architecture.md` e `parity-checklist.md`.

Data de entrega: 2026-08-22  
Módulo: `apps/desktop-next/` (TV2All Desktop Next)

---

## 1. Origem Real de Categorias e Logos

As categorias e logos são extraídas diretamente dos dados brutos recebidos das fontes cadastradas (Xtream Codes API `/get.php`, `/player_api.php` ou playlists M3U/M3U8):
- **Categorias/Grupos**: Extraídos de `channel.group` ou `category_name`. Espaços duplicados são normalizados para um único espaço. Canais sem grupo recebem `"Sem categoria"`.
- **Logos**: Extraídas de `channel.logo` / `channel.logo_url` (`tvg-logo`). Se ausentes, o frontend aciona o fallback automático por iniciais.

---

## 2. Contrato de Dados Frontend/Backend

### Tipo `LiveChannel` / `Channel` (`types.ts`):
```ts
export interface LiveChannel {
  id: string;
  name: string;
  group: string | null;
  logoUrl: string | null;
  streamUrl?: string;
  isFavorite: boolean;
  // Aliases de compatibilidade
  url?: string;
  logo?: string | null;
  epg_id?: string | null;
  tvg_name?: string | null;
  stream_id?: string;
  favorite?: boolean;
  adult?: boolean;
  visible?: boolean;
}
```

### Tipo `Category` (`types.ts`):
```ts
export interface Category {
  name: string;
  count: number;
}
```

---

## 3. Estratégia de Cache de Logos com Segurança

1. **Sem download direto arbitrário na UI**: O frontend nunca injeta `<img src="URL externa">` sem passar pela camada segura de cache.
2. **Deduplicação de Requisições**: O frontend mantém um `Map` de promises pendentes por URL para evitar requisições repetidas durante renders rápidos.
3. **Backend Local com TLS Estrito e Limites**: A rota `/logo` e `/logo/data` em `tv2all_api.py` valida o esquema de URL via `validate_url_scheme`, aplica limite máximo de `MAX_IMAGE_BYTES` (2 MB) com `fetch_bytes`, valida os magic bytes da imagem via `is_valid_image_payload` (JPEG, PNG, WEBP, GIF, BMP) e realiza escrita atômica no diretório `%LOCALAPPDATA%\TV2All\cache\images`.
4. **Comando Tauri Rust**: `get_channel_logo(url)` atua como gateway nativo seguro para o frontend.

---

## 4. Comportamento de Fallback de Logos

- **Carregando**: Exibe spinner discreto em azul `#0ea5e9`.
- **Sem Logo ou Falha de Download/TLS/Payload**: Exibe um badge moderno estilizado com as iniciais do canal (ex: `SP` para *SPORTV*, `BA` para *BAND*) em texto `#38bdf8` com fundo `#111827`.
- **Acessibilidade**: Todas as logos contêm a propriedade `alt="Logo do canal {channelName}"`.

---

## 5. Comportamento da Sidebar Recolhível

- **Expandida (224px)**: Ícones e rótulos de navegação legíveis, cabeçalho com botão de recolhimento (`PanelLeftClose`), status completo `libmpv Core: Pronto` na base.
- **Recolhida (64px)**: Apenas ícones centralizados, tooltips nativos indicando a rota ao passar o mouse, botão de expansão (`PanelLeftOpen`), status compacto em LED verde pulsante.
- **Transição e Tokens**: Utiliza `--primary-sidebar-width: 224px` e `--primary-sidebar-collapsed-width: 64px` com transição CSS fluida de 150ms.
- **Persistência**: Estado salvo em `localStorage.getItem("tv2all_sidebar_collapsed")` e restaurado ao inicializar a aplicação.
- **Acessibilidade**: Atributos `aria-expanded`, `aria-label` e foco por teclado preservados.

---

## 6. Arquivos Criados e Alterados

- [`apps/desktop-next/backend/tv2all_api.py`](file:///c:/projetos/iptv/apps/desktop-next/backend/tv2all_api.py): Atualizado `_channel_payload`, `_category_counts` e criadas rotas seguras `/logo` e `/logo/data`.
- [`apps/desktop-next/src-tauri/src/lib.rs`](file:///c:/projetos/iptv/apps/desktop-next/src-tauri/src/lib.rs): Adicionado e registrado o comando Tauri `get_channel_logo`.
- [`apps/desktop-next/src/types.ts`](file:///c:/projetos/iptv/apps/desktop-next/src/types.ts): Definidos tipos `LiveChannel` e `Category` com contadores reais.
- [`apps/desktop-next/src/api.ts`](file:///c:/projetos/iptv/apps/desktop-next/src/api.ts): Implementado `fetchChannelLogo` com deduplicação e normalização de catálogo.
- [`apps/desktop-next/src/components/ChannelLogo.tsx`](file:///c:/projetos/iptv/apps/desktop-next/src/components/ChannelLogo.tsx): Novo componente de logo segura com fallback por iniciais.
- [`apps/desktop-next/src/components/Sidebar.tsx`](file:///c:/projetos/iptv/apps/desktop-next/src/components/Sidebar.tsx): Sidebar recolhível com acessibilidade, tooltips e persistência.
- [`apps/desktop-next/src/components/LiveTvPage.tsx`](file:///c:/projetos/iptv/apps/desktop-next/src/components/LiveTvPage.tsx): Categorias reais, contadores, logos e filtros combinados.
- [`apps/desktop-next/src/index.css`](file:///c:/projetos/iptv/apps/desktop-next/src/index.css): Adicionados tokens de largura da sidebar.
- [`apps/legacy-qt/tests/test_desktop_next_api.py`](file:///c:/projetos/iptv/apps/legacy-qt/tests/test_desktop_next_api.py): Adicionados testes para categorias, canais e endpoint de logos.
- [`apps/desktop-next/docs/live-tv-ui-validation.md`](file:///c:/projetos/iptv/apps/desktop-next/docs/live-tv-ui-validation.md): Checklist de validação manual PASS/FAIL.

---

## 7. Testes Executados e Resultados

| Suíte / Comando | Resultado |
|---|:---:|
| `python -m pytest -q --tb=short` | ✅ **144/144 Aprovados (100%)** |
| `cargo check` (em `src-tauri`) | ✅ **Aprovado (0 erros, 0.95s)** |
| `npm run build` (em `desktop-next`) | ✅ **Aprovado (0 erros, 2.14s)** |

---

## 8. Limitações Conhecidas e Próximos Passos

- **EPG Completo na Grade**: EPG rápido sob demanda implementado; a grade timeline semanal/catch-up será o foco da próxima fase.
- **VOD & Séries**: Modal de temporadas e catálogo de filmes planejado para a fase subsequente.
- **Multiview**: Múltiplas instâncias nativas libmpv sob janela child reservadas para a última fase de paridade.
