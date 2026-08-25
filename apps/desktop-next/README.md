# TV2All Desktop Next

Migração paralela da camada de apresentação para Tauri + React + TypeScript + Tailwind, mantendo o app Python/Qt atual intacto até paridade completa.

## Estado atual

- `src/`: shell React do produto, com sidebar Plex-like, TV Ao Vivo, Filmes, Séries, Grade EPG, Multiview e Configurações.
- `src-tauri/`: shell Tauri com comandos IPC para libmpv.
- `src-tauri/src/native_player.rs`: adaptador nativo que carrega `apps/legacy-qt/runtime/libmpv-2.dll` em desenvolvimento e chama a API C do libmpv por FFI dinâmica.
- `backend/`: API local FastAPI para dados do núcleo Python. O Tauri inicia esse serviço automaticamente em `127.0.0.1:8765`.
- `docs/native-player-poc.md`: protocolo de validação do risco técnico de overlay, resize, fullscreen e zapping.
- `docs/parity-checklist.md`: checklist de paridade contra o legado.
- `docs/architecture.md`: arquitetura atual do player nativo, API local, viewport compartilhado e ciclo de vida entre seções.

## Execução

```powershell
cd C:\projetos\iptv\apps\desktop-next
npm install
npm run tauri:dev
```

O app sobe a API local automaticamente. Se quiser testar a API isolada:

```powershell
cd C:\projetos\iptv
python -m uvicorn tv2all_api:app --app-dir apps/desktop-next/backend --host 127.0.0.1 --port 8765
```

OpenAPI: `http://127.0.0.1:8765/docs`

## Padrão de player

TV Ao Vivo, Filmes e Séries usam a mesma base operacional:

- `useNativePlayerViewport` para posicionamento do HWND/libmpv.
- OSD com auto-hide em fullscreen.
- Atalhos consistentes de mídia.
- `player_stop` antes de trocar seções.
- `NativePlayer.video_visible_allowed` para impedir overlay preto residual após navegação.

## Regra de migração

O app Qt em `src/iptv_player.py` continua sendo o produto funcional. Esta pasta só deve virar o app principal depois que a paridade funcional e o zapping forem validados.
