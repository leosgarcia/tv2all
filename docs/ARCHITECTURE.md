# TV2All — Arquitetura de Software e Guia de Design

Este documento descreve a arquitetura do monorepo TV2All: legado Qt, Desktop Next, checker CLI e módulos compartilhados. O contrato detalhado do app Tauri fica em `apps/desktop-next/docs/architecture.md`.

---

## 1. Visão Geral da Arquitetura

O projeto organiza-se em torno de tres frentes de execução:

1. **Camada de Aplicação Desktop GUI (`TV2All Player Pro`)**: Aplicação gráfica orientada a eventos construída em **PySide6 (Qt6)** com renderização e decodificação de vídeo acelerada por hardware via **libmpv** (ctypes).
2. **Desktop Next (`apps/desktop-next`)**: App principal em evolucao em Tauri/Rust + React/TypeScript, FastAPI local e libmpv nativo. Consulte `apps/desktop-next/docs/architecture.md` para o contrato atual.
3. **Camada de Diagnóstico & Auditoria CLI (`IPTV Diagnostic Checker`)**: Utilitário em linha de comando independente para validação de endpoints, resolução DNS, integridade TCP e conformidade de protocolos de streaming.

```
c:/projetos/iptv/
├── apps/
│   ├── legacy-qt/                       # Aplicação gráfica PySide6 / libmpv (Player Pro)
│   │   ├── src/                         # Código-fonte do app Qt
│   │   │   ├── services/                # Playback controller e serviços
│   │   │   ├── ui/                      # Páginas, diálogos e componentes gráficos
│   │   │   ├── iptv_player.py           # Janela principal e ciclo de vida
│   │   │   └── ...                      # Módulos de núcleo (mpv, cache, epg, dns, etc.)
│   │   ├── tests/                       # Suíte de testes unitários do player
│   │   ├── data/                        # Assets (tv2all_logo.jpg) e demo_playlist.m3u
│   │   ├── runtime/                     # DLLs do libmpv para renderização nativa
│   │   └── requirements.txt             # Dependências da GUI (PySide6)
│   └── desktop-next/                    # Nova reescrita em Tauri + React + libmpv
│       ├── backend/                     # API local de persistência
│       ├── src-tauri/                   # Backend Rust Tauri e bindings libmpv
│       └── package.json                 # Dependências frontend
├── checker/                             # Verificador de conectividade e auditoria CLI
│   ├── checker/                         # Pacote modular da CLI (cli, network, report, state, models)
│   ├── data/                            # Lista de hosts (iptv_hosts.list) e estado local
│   ├── reports/                         # Relatórios de auditoria gerados
│   ├── tests/                           # Testes da CLI
│   ├── check_iptv_service.py            # Ponto de entrada executável
│   └── requirements.txt                 # Dependências da CLI (dnspython)
├── shared/                              # Utilitários compartilhados (url_security, iptv_urls)
│   └── src/
├── docs/                                # Documentação técnica e operacional unificada
├── CHANGELOG.md                         # Histórico completo de versões
├── README.md                            # Visão geral do monorepo
└── .gitignore                           # Regras de exclusão do repositório
```

---

## 2. Divisão de Responsabilidades e Fronteiras de Módulos

### 2.1. Núcleo de Mídia e Reprodução
* **[`src/mpv_player.py`](file:///c:/projetos/iptv/src/mpv_player.py)**:
  - **Responsabilidade**: Carrega dinamicamente a DLL `libmpv-2.dll` via ctypes, instancia handles mpv associados a `window_id` (WID de widgets Qt), envia comandos de controle de reprodução (`loadfile`, `pause`, `mute`, `volume`, `video-aspect-override`, `cycle audio`), e monitora saúde do stream (`is_playing`).
  - **Fronteira**: Não toma decisões sobre URLs de stream, não manipula perfis de usuário nem acessa diretamente widgets Qt.
* **[`src/multiview_player.py`](file:///c:/projetos/iptv/src/multiview_player.py)**:
  - **Responsabilidade**: Gerencia um conjunto de instâncias independentes de `LibMpvPlayer` mapeadas por `slot_id`, garantindo que apenas o slot focado emita áudio enquanto os demais permanecem em reprodução com `mute=yes`.
* **[`src/zapping_engine.py`](file:///c:/projetos/iptv/src/zapping_engine.py)**:
  - **Responsabilidade**: Define configurações de buffers de rede e parâmetros de decodificação (`demuxer-max-bytes`, `cache-secs`, `hwdec`, `deinterlace`) formatados como dicionário de opções para o mpv.

### 2.2. Serviços, Rede e Segurança
* **[`src/network_security.py`](file:///c:/projetos/iptv/src/network_security.py)**:
  - **Responsabilidade**: Centraliza a criação de contextos SSL seguros (`check_hostname=True`, `verify_mode=ssl.CERT_REQUIRED`), limites estritos de download (10 MB imagens, 25 MB M3U, 50 MB EPG compactado, 250 MB EPG descompactado, 10 MB JSON), SafeRedirectHandler e descompressão segura de GZIP contra expansões descontroladas.
* **[`src/custom_dns.py`](file:///c:/projetos/iptv/src/custom_dns.py)**:
  - **Responsabilidade**: Fornece a classe `DnsResolver` explícita para resolução pontual sem alterar globalmente `socket.getaddrinfo`. Detecta endereços literais IPv4/IPv6 diretamente e realiza a conversão de URLs com cabeçalho `Host` para o mpv.
* **[`src/image_loader.py`](file:///c:/projetos/iptv/src/image_loader.py)**:
  - **Responsabilidade**: Gerencia download assíncrono de imagens sob TLS estrito, gravação atômica em disco via `.tmp` e limpeza LRU de cache em disco com limite de 500 MB.
* **[`src/services/playback_controller.py`](file:///c:/projetos/iptv/src/services/playback_controller.py)**:
  - **Responsabilidade**: Ponte entre a UI e o `LibMpvPlayer`. Aplica opções de buffer, watchdog de auto-reconexão após duas falhas e orquestra auto-hide do OSD.

---

## 3. Matriz de Estado dos Componentes do Sistema

| Componente / Recurso | Status no Núcleo (`src/`) | Status na Interface (`TV2All`) | Módulos Principais | Cobertura de Testes |
|---|:---:|:---:|---|---|
| **Reprodução de Vídeo libmpv** | ✅ Completo | ✅ Conectado | [`src/mpv_player.py`](file:///c:/projetos/iptv/src/mpv_player.py), [`src/services/playback_controller.py`](file:///c:/projetos/iptv/src/services/playback_controller.py) | `test_player_core.py`, `test_playback_controller.py` |
| **Playlists M3U / M3U8 (com limite 25MB)** | ✅ Completo | ✅ Conectado | [`src/player_core.py`](file:///c:/projetos/iptv/src/player_core.py), [`src/catalog_loader.py`](file:///c:/projetos/iptv/src/catalog_loader.py) | `test_player_core.py`, `test_catalog_loader.py` |
| **API Xtream Codes (com limite 10MB)** | ✅ Completo | ✅ Conectado | [`src/xtream_client.py`](file:///c:/projetos/iptv/src/xtream_client.py), [`src/catalog_loader.py`](file:///c:/projetos/iptv/src/catalog_loader.py) | `test_epg_xtream.py`, `test_catalog_loader.py` |
| **Portal Stalker / Ministra (MAC)** | ✅ Completo | ✅ Conectado | [`src/stalker_client.py`](file:///c:/projetos/iptv/src/stalker_client.py), [`src/catalog_loader.py`](file:///c:/projetos/iptv/src/catalog_loader.py) | `test_new_features.py`, `test_catalog_loader.py` |
| **Catálogo VOD de Filmes** | ✅ Completo | ✅ Conectado | [`src/vod_core.py`](file:///c:/projetos/iptv/src/vod_core.py), [`src/ui/pages/vod_page.py`](file:///c:/projetos/iptv/src/ui/pages/vod_page.py) | `test_new_features.py`, `test_catalog_loader.py` |
| **Catálogo de Séries & Modal de Episódios** | ✅ Completo | ✅ Conectado | [`src/vod_core.py`](file:///c:/projetos/iptv/src/vod_core.py), [`src/ui/dialogs/series_detail_dialog.py`](file:///c:/projetos/iptv/src/ui/dialogs/series_detail_dialog.py) | `test_new_features.py`, `test_ui_dialogs.py` |
| **Grade EPG (XMLTV GZIP Seguro até 250MB)**| ✅ Completo | ✅ Conectado | [`src/epg_core.py`](file:///c:/projetos/iptv/src/epg_core.py), [`src/ui/pages/epg_page.py`](file:///c:/projetos/iptv/src/ui/pages/epg_page.py) | `test_epg_xtream.py`, `test_phase4_network_security.py` |
| **Catch-up / Timeshift (Replay)** | ✅ Completo | ✅ Conectado | [`src/catchup_core.py`](file:///c:/projetos/iptv/src/catchup_core.py), [`src/ui/pages/epg_page.py`](file:///c:/projetos/iptv/src/ui/pages/epg_page.py) | `test_new_features.py`, `test_epg_catchup_ui.py` |
| **Modo Multiview (2 e 4 Telas)** | ✅ Completo | ✅ Conectado | [`src/multiview_player.py`](file:///c:/projetos/iptv/src/multiview_player.py), [`src/ui/pages/multiview_page.py`](file:///c:/projetos/iptv/src/ui/pages/multiview_page.py) | *Smoke test de UI* |
| **Controle Parental (+18 com PIN Hash)** | ✅ Completo | ✅ Conectado | [`src/parental_manager.py`](file:///c:/projetos/iptv/src/parental_manager.py), [`src/source_store.py`](file:///c:/projetos/iptv/src/source_store.py) | `test_new_features.py`, `test_source_core.py` |
| **Cofre de Senhas Windows & Reautenticação** | ✅ Completo | ✅ Conectado | [`src/credential_store.py`](file:///c:/projetos/iptv/src/credential_store.py), [`src/ui/dialogs/reauthentication_dialog.py`](file:///c:/projetos/iptv/src/ui/dialogs/reauthentication_dialog.py) | `test_phase3_credential_store.py` (18 testes) |
| **Camada Central TLS Estrito & Downloads** | ✅ Completo | ✅ Conectado | [`src/network_security.py`](file:///c:/projetos/iptv/src/network_security.py) | `test_phase4_network_security.py` (19 testes) |
| **Cache Atômico de Imagens & Limpeza 500MB**| ✅ Completo | ✅ Conectado | [`src/image_loader.py`](file:///c:/projetos/iptv/src/image_loader.py) | `test_image_loader.py`, `test_phase4_network_security.py` |
| **Resolvedor DNS Explícito (DnsResolver)** | ✅ Completo | ✅ Conectado | [`src/custom_dns.py`](file:///c:/projetos/iptv/src/custom_dns.py), [`src/ui/pages/settings_page.py`](file:///c:/projetos/iptv/src/ui/pages/settings_page.py) | `test_custom_dns.py`, `test_phase4_network_security.py` |
| **Aviso Legal Obrigatório (Disclaimer)** | ✅ Completo | ✅ Conectado | [`src/ui/dialogs/disclaimer_dialog.py`](file:///c:/projetos/iptv/src/ui/dialogs/disclaimer_dialog.py) | `test_ui_dialogs.py` |
| **Backup e Restauração de Settings** | ✅ Completo | ✅ Conectado | [`src/backup_manager.py`](file:///c:/projetos/iptv/src/backup_manager.py), [`src/ui/pages/settings_page.py`](file:///c:/projetos/iptv/src/ui/pages/settings_page.py) | `test_backup_manager.py` (7 testes) |
| **Zapping Numérico & Buffer Baixa Latência** | ✅ Completo | ✅ Conectado | [`src/zapping_engine.py`](file:///c:/projetos/iptv/src/zapping_engine.py), [`src/iptv_player.py`](file:///c:/projetos/iptv/src/iptv_player.py) | `test_new_features.py` |
| **Watchdog de Reconexão de Stream** | ✅ Completo | ✅ Conectado | [`src/services/playback_controller.py`](file:///c:/projetos/iptv/src/services/playback_controller.py) | `test_playback_controller.py` |
| **Operações Assíncronas (Workers/Splash)** | ✅ Completo | ✅ Conectado | [`src/ui/workers.py`](file:///c:/projetos/iptv/src/ui/workers.py), [`src/ui/splash.py`](file:///c:/projetos/iptv/src/ui/splash.py) | `test_phase2_workers.py`, `test_phase2_1_startup.py` |
| **Encerramento Ordenado & Idempotente** | ✅ Completo | ✅ Conectado | [`src/iptv_player.py`](file:///c:/projetos/iptv/src/iptv_player.py) (`closeEvent`) | `test_phase2_workers.py` |
| **Enriquecimento TMDB v3** | ✅ Completo | ⚠️ Em backend | [`src/tmdb_client.py`](file:///c:/projetos/iptv/src/tmdb_client.py) | `test_tmdb_client.py` (9 testes) |
| **Verificador CLI de Conectividade** | ✅ Completo | N/A (CLI) | [`src/checker/`](file:///c:/projetos/iptv/src/checker), [`src/check_iptv_service.py`](file:///c:/projetos/iptv/src/check_iptv_service.py) | `test_checker.py` (10 testes) |

---

## 4. Decisões de Design Relevantes (Fase 4)

1. **TLS Estrito por Padrão**:
   - Conexões HTTPS validam compulsoriamente o certificado digital e o hostname via `ssl.create_default_context()` com `verify_mode=ssl.CERT_REQUIRED`. Não há fallback silencioso para conexões inseguras.
2. **Limites Rígidos de Download e Descompressão**:
   - Proteção contra downloads gigantescos e descompressão abusiva de XMLTV (GZIP bomb limitado a 250 MB).
3. **Cache de Imagens com Gravação Atômica e Limpeza LRU**:
   - Downloads de imagem são gravados em arquivos temporários `.tmp` e promovidos atomicamente via `os.replace`. O cache em disco é limitado a 500 MB com expurgo automático por `mtime`.
4. **Descontinuação do Monkey-Patch Global de DNS**:
   - O player não altera mais `socket.getaddrinfo` na inicialização, utilizando a classe `DnsResolver` explicitamente e preservando SNI e TLS íntegros nas chamadas HTTP.
