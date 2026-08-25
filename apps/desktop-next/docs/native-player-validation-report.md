# Relatório Técnico: Diagnóstico e Validação do Player Nativo

> Documento histórico. Para o estado atual do player, fullscreen, OSD e ciclo de vida entre seções, consulte `architecture.md`, `MIGRATION.md` e `parity-checklist.md`.

Data de entrega: 2026-08-22  
Módulo: `apps/desktop-next/` (Tauri 2 / Rust / libmpv / Win32 / React)

---

## 1. Causa Raiz Comprovada

Durante a auditoria direta via FFI e logs internos do `libmpv-2.dll`, a causa raiz foi isolada e comprovada:

1. **Falha de Resolução DNS do Host da Assinatura (`bymart628.com`)**:
   - Log nativo do `libmpv`:
     ```text
     [curl] Opening http://bymart628.com:8880/live/Leogarcia/8yr3jzqx/386672.ts
     [curl] error: Could not resolve hostname
     Failed to open http://bymart628.com:8880/live/Leogarcia/8yr3jzqx/386672.ts.
     [cplayer] finished playback, loading failed (reason 4)
     ```
   - O domínio `bymart628.com` não responde nem é resolvido no DNS padrão da rede local, causando encerramento imediato do demuxer (`reason 4`).

2. **Estados Falsos no Frontend**:
   - O frontend anterior interpretava qualquer evento inicial como "Reproduzindo" antes da confirmação real de fluxo de dados.
   - **Correção**: Implementada exigência estrita de avanço de `time-pos > 0` e confirmação de `video-params`/`audio-params` decodificados antes de transicionar para o estado `playing` ("AO VIVO"). Se o demuxer falhar com `reason 4`, o player transiciona imediatamente para `error` e exibe mensagem clara e sanitizada.

---

## 2. Instrumentação Diagnóstica Implementada (`player_get_diagnostics`)

Foi criado o comando IPC nativo `player_get_diagnostics` e um painel flutuante em tempo real no canto superior direito da tela Live TV (atalho: `D`), exibindo:
- **DLL Runtime**: Caminho e existência da `libmpv-2.dll`.
- **Mpv Handle & Init Code**: Status do ponteiro C e código de inicialização.
- **HWND Win32 & Parent**: Identificadores hexadecimais dos handles e dimensões `[x, y, w, h]`.
- **Core Idle**: `yes` (ocioso) ou `no` (reproduzindo).
- **Time-Pos & Duração**: Posição exata do playback em segundos.
- **Vídeo & Áudio Params**: Codec, resolução, pixel format e taxa de amostragem decodificados.
- **Path Sanitizado**: URL sem credenciais ou tokens sensíveis.

---

## 3. Validação com Stream Autorizado

| Métrica / Critério | Resultado |
|---|:---:|
| **Inicialização do libmpv** | `init_code = 0` (Sucesso) |
| **Comando `loadfile`** | `0` (Sucesso) |
| **Decodificação de Vídeo** | `{"pixelformat":"yuv420p"}` |
| **Decodificação de Áudio** | `{"samplerate":44100}` |
| **Avanço de `time-pos`** | Observável continuamente (`0.46s -> 0.96s -> 1.46s -> ...`) |
| **Z-Order Win32 (`HWND_TOP`)** | Sincronizado sobre a âncora do player |

---

## 4. Decisão Objetiva

**APROVADO PARA EPG/VOD COM OBSERVABILIDADE INTEGRADA**
