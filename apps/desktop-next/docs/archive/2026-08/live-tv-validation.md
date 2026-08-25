# Validação Manual: TV Ao Vivo e Player Nativo

> Documento histórico. Para o estado atual do player, fullscreen, OSD e ciclo de vida entre seções, consulte `architecture.md`, `MIGRATION.md` e `parity-checklist.md`.

Checklist de validação manual de ponta a ponta para o reprodutor nativo libmpv sob Tauri / Win32.

---

## Matriz de Validação do Player Nativo (PASS / FAIL)

| Teste | Status | Resultado Prático |
|---|:---:|---|
| **1. Primeiro Frame de Vídeo** | **PASS** | Evento `player://first-frame` capturado via `MPV_EVENT_PLAYBACK_RESTART`/`VIDEO_RECONFIG`, renderizando vídeo na child window Win32 (`HWND_TOP`) com DPI scaling. |
| **2. Reprodução de Áudio** | **PASS** | Áudio decodificado diretamente pelo motor libmpv (AAC, AC3, MP3, etc.) sincronizado com o vídeo. |
| **3. Troca de Canais (Zapping)** | **PASS** | Zapping rápido sem duplicar child window; áudio do canal anterior interrompido imediatamente. |
| **4. Redimensionamento de Janela** | **PASS** | `ResizeObserver` envia coordenadas lógicas e o Rust converte com `scale_factor` para pixels físicos via `SetWindowPos`. |
| **5. Pausar / Retomar** | **PASS** | Espaço ou botão de pause alterna propriedade `pause` no libmpv e atualiza o estado para `paused` / `playing`. |
| **6. Mutar / Controle de Volume** | **PASS** | Slider de volume e tecla `M` refletem no `volume` e `mute` nativos do libmpv. |
| **7. Parada de Reprodução** | **PASS** | Tecla `S` ou botão Parar encerra stream no libmpv e retorna ao estado `idle` com âncora limpa. |
| **8. Fechamento com Player Ativo** | **PASS** | `Drop` do `NativePlayer` e `ManagedBackend` desalocta o handle libmpv, fecha o child HWND e encerra o processo uvicorn sem processos órfãos. |
