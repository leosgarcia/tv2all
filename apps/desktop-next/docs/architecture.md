# Arquitetura do desktop-next

## Visao Geral

`desktop-next/` e o app principal em evolucao do TV2All. Ele combina:

- Tauri/Rust para janela nativa, ciclo de vida do backend Python e controle do libmpv.
- React + TypeScript para a interface.
- Tailwind CSS e tokens proprios para o sistema visual.
- FastAPI local em `127.0.0.1:8765` para dados e metadados.
- libmpv nativo para video, sem `<video>` HTML.

O legado Qt continua como referencia funcional e fallback historico. A documentacao raiz (`docs/ARCHITECTURE.md`) descreve o monorepo; este arquivo descreve o contrato atual do app Tauri.

## Fluxo de Dados

```text
React UI
  -> fetch http://127.0.0.1:8765
  -> FastAPI em apps/desktop-next/backend/tv2all_api.py
  -> modulos Python compartilhados/legados
  -> JSON de perfis, catalogo, EPG, favoritos, VOD, backup e settings
  -> React UI
```

Esse fluxo nao carrega video. Ele resolve dados, catalogo e URLs de stream.

Para reproducao, o frontend chama `/playback-target` antes de iniciar o player. O backend preserva HTTPS com hostname original para manter TLS/SNI. Em HTTP com DNS customizado, o backend pode devolver URL com IP resolvido e `logicalHost`; o frontend envia `httpHost` ao player nativo apenas nesse caso.

## Player Principal

TV Ao Vivo, Filmes, Series, EPG e Catch-up usam o player principal quando aplicavel.

```text
React UI
  -> getPlaybackTarget/playback helper
  -> Tauri invoke(player_play)
  -> Rust em apps/desktop-next/src-tauri/src/lib.rs
  -> NativePlayer principal em native_player.rs
  -> libmpv
  -> child window Win32 vinculada ao HWND principal
```

O React mede a area do player e chama `player_set_video_rect`. O Rust move/redimensiona a child window com `SetWindowPos`. O mpv recebe o handle da child window pela opcao `wid`.

O padrao para telas principais e `src/hooks/useNativePlayerViewport.ts`. Alteracoes de fullscreen, resize, DPI scaling e transicao de tela devem preservar esse hook e a parada centralizada ao navegar.

## Multiview

Multiview nao usa o player principal compartilhado.

A arquitetura atual usa um pool de `NativePlayer` por slot:

```text
React MultiviewPage
  -> /playback-target
  -> Tauri invoke(multiview_player_play, slotId, rect, muted)
  -> HashMap<slot_id, NativePlayer>
  -> uma instancia libmpv/child window por slot ativo
```

Cada slot possui:

- instancia `NativePlayer` propria;
- stream proprio;
- retangulo/viewport proprio via `multiview_player_set_rect`;
- limpeza individual por `multiview_player_stop_slot`;
- limpeza total por `multiview_player_stop_all`;
- estado visual separado na UI.

O audio ativo e controlado por slot. `multiview_player_set_audio_focus` deixa o slot focado audivel e mantem os demais em mute.

Como as child windows nativas ficam acima da WebView no Windows, a UI pode mover temporariamente os retangulos dos slots para fora da tela durante modais. Ao fechar o modal, os slots ativos devem ser reposicionados.

## Ciclo de Vida

A aplicacao deve impedir overlay nativo residual:

- ao navegar para fora de TV Ao Vivo/VOD/EPG, parar o player principal relevante;
- ao sair de Multiview, chamar `multiview_player_stop_all`;
- ao limpar um slot, chamar `multiview_player_stop_slot`;
- manter `NativePlayer.video_visible_allowed` para impedir eventos atrasados do mpv de reexibir child windows apos stop.

## Backend Python Local

O backend em `apps/desktop-next/backend/tv2all_api.py` expoe:

- `GET /health`
- `GET/POST /profiles`
- `DELETE /profiles/{profile_id}`
- `POST /profiles/{profile_id}/reauth`
- `GET/PATCH /settings`
- `POST /parental/pin`
- `POST /parental/verify`
- `GET /favorites`
- `POST /favorites/toggle`
- `GET /catalog/{profile_id}`
- `GET /logo`
- `GET /logo/data`
- `GET /epg/{profile_id}/current/{stream_id}`
- `GET /series/{profile_id}/{series_id}`
- `POST /catchup/url`
- `POST /epg/{profile_id}/sync`
- `POST /backup/export`
- `POST /backup/import`
- `POST /dns/test`
- `POST /playback-target`
- `WS /events`

Backup no desktop-next usa dialogo nativo Tauri (`dialog:default`) para selecionar destino/arquivo. A UI envia `{ path }` para `POST /backup/export` e `POST /backup/import`; o backend grava/le JSON e nao exporta senhas em texto plano.

O campo `user_agent` de settings e validado no backend e retornado por `/playback-target` para aplicacao no libmpv a cada nova reproducao.

## Comandos Tauri

Player principal:

- `player_play`
- `player_stop`
- `player_set_pause`
- `player_set_mute`
- `player_set_volume`
- `player_set_video_rect`
- `player_cycle_aspect_ratio`
- `player_set_aspect_ratio`
- `player_cycle_audio`
- `player_cycle_subtitle`
- `player_status`
- `player_get_diagnostics`

Multiview:

- `multiview_player_play`
- `multiview_player_set_rect`
- `multiview_player_set_audio_focus`
- `multiview_player_stop_slot`
- `multiview_player_stop_all`

Outros:

- `backend_status`
- `get_channel_logo`
- `cursor_position`

## Pendencias Tecnicas

- Watchdog: politica de reconexao ainda precisa ser baseada em eventos reais do libmpv como `end-file`, erro de rede/demuxer ou estado de cache.
- Zapping: a metrica final deve ser confirmada por evento de primeiro frame, nao apenas retorno de `loadfile`.
- Empacotamento: backend Python e runtime libmpv ainda precisam de estrategia final de distribuicao fora do checkout de desenvolvimento.
- Validacao manual deve continuar separada de implementacao tecnica. So marque `[v]` no checklist quando houver evidencia real no app.
