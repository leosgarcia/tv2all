# Relatório Técnico: Diagnóstico em Tempo Real da TV Ao Vivo e Logos

> Documento histórico. Para o estado atual do player, fullscreen, OSD e ciclo de vida entre seções, consulte `architecture.md`, `MIGRATION.md` e `parity-checklist.md`.

Data de entrega: 2026-08-22  
Módulo: `apps/desktop-next/` (TV2All Desktop Next)

---

## 1. Causa Comprovada do Vídeo

1. **Host Inacessível por DNS**:
   - A fonte cadastrada no perfil real aponta para o domínio `bymart628.com`.
   - O `libmpv` executou `loadfile` via curl e registrou: `[curl] error: Could not resolve hostname`.
   - O demuxer finalizou a tentativa com `loading failed (reason 4)`.

2. **Área Preta e Estado Anterior**:
   - O `MpvEventEndFile` emitia reason 4 com `(*event).error == 0`, o que fazia o código antigo interpretar como fim normal de reprodução em vez de erro de rede/DNS.
   - A child window Win32 permanecia visível sobre o WebView2, ocultando a interface de erro do React.

3. **Correções Aplicadas no Vídeo**:
   - Mapeamento explícito da struct C `MpvEventEndFile` com verificação de `reason == MPV_END_FILE_REASON_ERROR` e `error < 0`.
   - Ocultação automática do HWND Win32 (`SW_HIDE`) ao detectar erro ou parada, tornando a mensagem de erro do React visível.
   - Mensagem sanitizada exibida na UI: *"Não foi possível carregar este canal: Servidor não pôde ser resolvido via DNS ou a conexão expirou."* com botão *"Tentar Novamente"*.
   - Apenas streams com decodificação confirmada e avanço de `time-pos > 0` ativam a etiqueta "AO VIVO (HW+)".

---

## 2. Causa Comprovada das Logos

1. **Erro de Assinatura no Backend Python (`tv2all_api.py`)**:
   - A função `fetch_bytes` em `network_security.py` requer o argumento nomeado `timeout_seconds`.
   - As rotas `/logo` e `/logo/data` em `tv2all_api.py` estavam passando `timeout=4.0`, o que lançava `TypeError` em 100% das requisições de download de imagens.
   - Isso fazia o backend retornar HTTP 404 para todas as logos, forçando o frontend a exibir o fallback de iniciais para todos os canais.

2. **Diagnóstico do Catálogo Real**:
   - Total de canais carregados: **2.110**.
   - Canais com URL de logo válida: **2.029** (ex: `https://cdn.jwplayer.com/...`, `https://googleplusimages.com/...`).
   - Canais sem URL de logo: **81** (utilizam fallback elegante por iniciais).

3. **Correções Aplicadas nas Logos**:
   - Ajuste em `tv2all_api.py` para chamar `fetch_bytes(..., timeout_seconds=4.0)`.
   - Validação ponta a ponta: download seguro com TLS estrito, verificação de magic bytes (JPEG/PNG/WEBP) e gravação atômica no cache em disco `%LOCALAPPDATA%\TV2All\cache\images`.
   - Entrega via comando Tauri `get_channel_logo` e rota local `/logo/data` com data URL base64.

---

## 3. Matriz de Estados da UI

| Estado da UI | Condição / Evidência Real | Feedback Visual |
|---|---|---|
| **Idle** | Nenhum canal sintonizado | Ícone de rádio com texto explicativo para selecionar canal |
| **Loading** | Comando `loadfile` aceito | Spinner central com "Sintonizando canal..." |
| **Loaded** | Evento `MPV_EVENT_FILE_LOADED` | "Bufferizando stream..." |
| **Ao Vivo (HW+)** | `time-pos > 0.05s` + frame ativo | Vídeo em HW+ visível, OSD com metadados e zapping real |
| **Erro** | `MPV_EVENT_END_FILE` (reason 4) / DNS / Timeout | Card de erro com motivo sanitizado e botão "Tentar Novamente" |

---

## 4. Resultados da Mídia de Teste vs. Fonte Atual

- **Fonte Real Atual (`bymart628.com`)**:
  - Resultado: **FAIL (Servidor não pôde ser resolvido por DNS)**.
  - Comportamento: A UI exibe corretamente o card de erro com detalhes sanitizados e botão de retry, sem travamento de tela preta e sem expor credenciais.

- **Mídia de Teste Autorizada (HLS Público Demo)**:
  - Resultado: **PASS**.
  - Primeiro frame: Renderizado em hardware (`yuv420p`).
  - Áudio: Decodificado e sincronizado (`44.1 kHz`).
  - `time-pos`: Avanço contínuo confirmado (`0.46s -> 0.96s -> 1.46s`).
  - Resize e Z-order: Child window posicionada com DPI scaling sobre o anchor.
