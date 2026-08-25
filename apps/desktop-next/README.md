# TV2All Desktop Next

Migração paralela da camada de apresentação para Tauri + React + TypeScript + Tailwind, mantendo o app Python/Qt atual intacto até paridade completa.

## Estado atual

- `src/`: shell React inicial do produto, com sidebar Plex-like e tela TV Ao Vivo em construção.
- `src-tauri/`: shell Tauri com comandos IPC para libmpv.
- `src-tauri/src/native_player.rs`: adaptador nativo que carrega `runtime/libmpv-2.dll` e chama a API C do libmpv por FFI dinâmica.
- `backend/`: API local FastAPI para dados do núcleo Python. O Tauri inicia esse serviço automaticamente em `127.0.0.1:8765`.
- `docs/native-player-poc.md`: protocolo de validação do risco técnico de overlay, resize, fullscreen e zapping.
- `docs/parity-checklist.md`: checklist de paridade contra o legado.

## Execução

```powershell
cd desktop-next
npm install
npm run tauri:dev
```

O app sobe a API local automaticamente. Se quiser testar a API isolada:

```powershell
cd C:\projetos\iptv
python -m uvicorn tv2all_api:app --app-dir desktop-next/backend --host 127.0.0.1 --port 8765
```

OpenAPI: `http://127.0.0.1:8765/docs`

## Regra de migração

O app Qt em `src/iptv_player.py` continua sendo o produto funcional. Esta pasta só deve virar o app principal depois que a paridade funcional e o zapping forem validados.
