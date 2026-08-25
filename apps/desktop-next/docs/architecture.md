# Arquitetura do desktop-next

## Visão Geral

`desktop-next/` é a nova shell desktop do TV2All. Ela combina:

- Tauri/Rust para janela nativa, ciclo de vida do backend Python e controle do libmpv.
- React + TypeScript para a interface.
- Tailwind CSS e tokens próprios para o sistema visual.
- FastAPI como API local de dados em `127.0.0.1:8765`.
- libmpv nativo para vídeo, sem `<video>` HTML.

## Fluxo de Dados

```text
React UI
  -> fetch http://127.0.0.1:8765
  -> FastAPI em desktop-next/backend/tv2all_api.py
  -> módulos Python legados em src/
  -> JSON de perfis, catálogo, EPG, favoritos, VOD, backup e settings
  -> React UI
```

Esse fluxo não carrega vídeo. Ele só resolve dados e URLs de stream.

## Fluxo de Vídeo

```text
React UI
  -> Tauri invoke(playNative / player_play)
  -> Rust em desktop-next/src-tauri/src/lib.rs
  -> NativePlayer em desktop-next/src-tauri/src/native_player.rs
  -> libmpv-2.dll em runtime/
  -> child window Win32 vinculada ao HWND principal
  -> vídeo renderizado na área marcada por #native-video-anchor
```

O React mede a área do player com `ResizeObserver` e chama `player_set_video_rect`. O Rust move/redimensiona a child window com `SetWindowPos`. O mpv recebe o handle da child window pela opção `wid`.

## Backend Python Local

O backend em `desktop-next/backend/tv2all_api.py` expõe:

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
- `GET /epg/{profile_id}/current/{stream_id}`
- `GET /series/{profile_id}/{series_id}`
- `POST /catchup/url`
- `POST /epg/{profile_id}/sync`
- `POST /backup/export`
- `POST /backup/import`
- `WS /events`

O processo Python é iniciado pelo Tauri no setup da aplicação usando Uvicorn. O frontend faz retry curto no bootstrap para aguardar a API subir.

## Player Nativo

`native_player.rs` carrega dinamicamente `libmpv-2.dll`, `libmpv-1.dll` ou `libmpv.dll` a partir do diretório `runtime/`. No build atual, o Tauri prefere `runtime/libmpv-2.dll` do repositório quando esse arquivo existe.

Comandos expostos pelo Tauri:

- `player_play`
- `player_stop`
- `player_set_pause`
- `player_set_mute`
- `player_set_volume`
- `player_set_video_rect`
- `player_watchdog_tick`
- `player_simulate_stream_drop`
- `player_status`
- `backend_status`

## Riscos e Pendências Técnicas

- Reprodução real no app principal: a cadeia UI -> Rust -> libmpv está conectada, mas a validação visual com stream real ainda depende de uma fonte cujo host resolva DNS nesta máquina.
- Overlay nativo sob WebView: funciona como arquitetura, mas precisa validação contínua em resize, maximizar e fullscreen.
- Watchdog: política de reconexão existe, mas ainda não está baseada em eventos reais do libmpv como `end-file`, erro de rede/demuxer ou estado de cache.
- Zapping: a métrica atual mede retorno do comando `loadfile`; a métrica correta deve vir de evento de primeiro frame ou evento libmpv equivalente.
- Multiview: múltiplas child windows libmpv dentro da mesma shell Tauri ainda não foram validadas e permanecem risco técnico.
- Empacotamento: o backend Python e o runtime libmpv ainda precisam de estratégia final de distribuição para instalação fora do checkout de desenvolvimento.

