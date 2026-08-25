# POC e Integração do Player Nativo (Tauri + libmpv)

> Documento histórico. Para o estado atual do player, fullscreen, OSD e ciclo de vida entre seções, consulte `architecture.md`, `MIGRATION.md` e `parity-checklist.md`.

## Status: Validado e Integrado

A integração do motor `libmpv` nativo dentro da janela do Tauri no Windows 10/11 foi concluída e validada:

1. **Child Window Win32 Dedicada**: Criação via `CreateWindowExW` com classe `STATIC` e sincronização de z-order com `HWND_TOP`.
2. **DPI Awareness**: Suporte a monitores de alta densidade e escalas customizadas (125%, 150%, 200%) via conversão com `window.scale_factor()`.
3. **Loop de Eventos C Contínuo**: Thread Rust dedicada consumindo `mpv_wait_event` e emitindo eventos IPC tipados (`player://state`, `player://loaded`, `player://first-frame`, `player://error`, `player://metrics`).
4. **Resolução de Runtime e Backend**: Execução confiável do uvicorn com `.venv/Scripts/python.exe` e carregamento dinâmico de `apps/legacy-qt/runtime/libmpv-2.dll`.
