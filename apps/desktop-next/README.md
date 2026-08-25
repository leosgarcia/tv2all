# TV2All Desktop Next

Desktop Next e o app principal em evolucao do TV2All. Ele usa Tauri 2 + Rust, React + TypeScript, FastAPI local e libmpv nativo.

O app Qt legado continua como referencia funcional e fallback historico. Ele nao deve ser apagado nem ignorado, mas a evolucao de produto deve priorizar `apps/desktop-next`.

Documentacao canonica: `apps/desktop-next/docs/README.md`.

## Estrutura

- `src/`: shell React com TV Ao Vivo, Filmes, Series, Grade EPG, Multiview e Configuracoes.
- `src-tauri/`: shell Tauri, comandos IPC e bindings libmpv.
- `src-tauri/src/native_player.rs`: adaptador nativo libmpv.
- `backend/`: API local FastAPI para dados, perfis, catalogo, EPG, VOD, backup e settings.
- `docs/`: documentacao viva e arquivo historico.

## Comandos

Instalar dependencias frontend:

```powershell
cd C:\projetos\iptv\apps\desktop-next
npm install
```

Rodar app em desenvolvimento:

```powershell
npm run tauri:dev
```

Build frontend:

```powershell
npm run build
```

Testes frontend:

```powershell
npm run test:frontend
```

Testes Python a partir da raiz do repo:

```powershell
cd C:\projetos\iptv
python -m pytest -v
```

Checagem Rust/Tauri:

```powershell
cd C:\projetos\iptv\apps\desktop-next\src-tauri
cargo check
```

API local isolada, quando necessario:

```powershell
cd C:\projetos\iptv
python -m uvicorn tv2all_api:app --app-dir apps/desktop-next/backend --host 127.0.0.1 --port 8765
```

OpenAPI: `http://127.0.0.1:8765/docs`

## Player

TV Ao Vivo, Filmes, Series, EPG e Catch-up usam o player principal Tauri/libmpv. Multiview usa um pool separado de players nativos por slot, com foco de audio por slot e demais slots em mute.

Antes de mudar arquitetura de player, leia `docs/architecture.md` e `docs/MIGRATION.md`.
