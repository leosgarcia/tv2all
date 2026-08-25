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
  -> FastAPI em apps/desktop-next/backend/tv2all_api.py
  -> módulos Python legados em src/
  -> JSON de perfis, catálogo, EPG, favoritos, VOD, backup e settings
  -> React UI
```

Esse fluxo não carrega vídeo. Ele só resolve dados e URLs de stream.

## Fluxo de Vídeo

```text
React UI
  -> Tauri invoke(player_play)
  -> Rust em apps/desktop-next/src-tauri/src/lib.rs
  -> NativePlayer em apps/desktop-next/src-tauri/src/native_player.rs
  -> libmpv-2.dll em runtime/
  -> child window Win32 vinculada ao HWND principal
  -> vídeo renderizado na área medida pela UI React
```

O React mede a área do player com `ResizeObserver` e chama `player_set_video_rect`. O Rust move/redimensiona a child window com `SetWindowPos`. O mpv recebe o handle da child window pela opção `wid`.

O padrão atual do projeto é usar uma única abstração de viewport para todos os players principais: `src/hooks/useNativePlayerViewport.ts`. TV Ao Vivo, Filmes e Séries não devem manter lógica própria de posicionamento do HWND. Qualquer alteração em fullscreen, resize, DPI scaling, maximizar ou transição de tela deve passar por esse hook comum.

## Padrão de Player e OSD

TV Ao Vivo, Filmes e Séries devem parecer a mesma aplicação para o usuário. Por isso, os fluxos compartilham os mesmos conceitos operacionais:

- comandos de mídia via Tauri IPC (`player_play`, `player_stop`, `player_set_pause`, `player_set_mute`, `player_set_volume`, `player_cycle_aspect_ratio`, `player_cycle_audio`, `player_cycle_subtitle`);
- atalhos consistentes: espaço para pausar/continuar, `M` para mute, `S` para stop, `A` para aspecto, `+`/`-` para volume e `F`/`F11`/`ESC` para fullscreen;
- OSD translúcido com auto-hide em aproximadamente 4 segundos;
- movimento do mouse ou interação de teclado reexibe o OSD pelo mesmo período;
- troca de seção deve parar o player nativo antes de desmontar a tela atual.

No Windows, a child window nativa do libmpv fica fora da árvore da WebView. HTML/CSS não é uma camada confiável para desenhar por cima dela. A decisão aceita do projeto é: quando o OSD está visível em fullscreen, o hook comum aplica um inset temporário no retângulo do vídeo para liberar espaço clicável/visível para os controles; quando o OSD recolhe, o vídeo volta a ocupar 100% da tela.

Esse comportamento é intencional e faz parte do padrão visual atual do TV2All Next.

## Ciclo de Vida do Player Nativo

A aplicação deve impedir que o overlay nativo sobreviva a uma troca de tela. O `App.tsx` executa parada centralizada antes de navegar entre abas, e `VodPage` também para o player no unmount.

No Rust, `NativePlayer` mantém uma flag `video_visible_allowed`. Eventos atrasados do mpv (`file-loaded`, `video-reconfig`, `playback-restart`) só podem chamar `ShowWindow(SW_SHOW)` se essa flag estiver ativa. `player_stop` desliga essa permissão antes de enviar `stop` ao mpv. Isso evita a tela preta nativa cobrindo Filmes, Séries, TV Ao Vivo ou outras seções após navegação.

## Backend Python Local

O backend em `apps/desktop-next/backend/tv2all_api.py` expõe:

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

`native_player.rs` carrega dinamicamente `libmpv-2.dll`, `libmpv-1.dll` ou `libmpv.dll`. Em desenvolvimento, o Tauri prefere `apps/legacy-qt/runtime/libmpv-2.dll` quando esse arquivo existe; no empacotamento, a resolução deve cair para o runtime incluído como recurso da aplicação.

Comandos expostos pelo Tauri:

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
- `backend_status`
- `get_channel_logo`
- `cursor_position`

## Riscos e Pendências Técnicas

- Reprodução real no app principal: validada em TV Ao Vivo e em Filmes/VOD com fonte real durante desenvolvimento local.
- Overlay nativo sob WebView: funciona, mas exige o padrão documentado acima. Não desenhar controles HTML diretamente sobre a child window nativa sem inset/coordenação explícita.
- Watchdog: política de reconexão existe, mas ainda não está baseada em eventos reais do libmpv como `end-file`, erro de rede/demuxer ou estado de cache.
- Zapping: a métrica atual mede retorno do comando `loadfile`; a métrica correta deve vir de evento de primeiro frame ou evento libmpv equivalente.
- Multiview: múltiplas child windows libmpv dentro da mesma shell Tauri ainda não foram validadas e permanecem risco técnico.
- Empacotamento: o backend Python e o runtime libmpv ainda precisam de estratégia final de distribuição para instalação fora do checkout de desenvolvimento.
