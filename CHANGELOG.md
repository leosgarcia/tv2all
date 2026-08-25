# Changelog

Todas as mudanças notáveis no projeto **TV2All** estão documentadas neste arquivo.

O formato é baseado em [Keep a Changelog](https://keepachangelog.com/pt-BR/1.0.0/),
e este projeto adere ao versionamento semântico conceitual para suas entregas e releases.

---

## [Unreleased]

### Saneamento documental do desktop-next
- **Indice canonico criado**: `apps/desktop-next/docs/README.md` agora separa documentos vivos de historico arquivado e define precedencia dos docs vivos.
- **Relatorios historicos arquivados**: POCs, validacoes e relatorios de fase foram movidos para `apps/desktop-next/docs/archive/2026-08/`.
- **Estado atual consolidado**: arquitetura, migracao e checklist passam a descrever Multiview como pool multi-slot de players nativos, sem tratar relatorios antigos como fonte principal.
- **Regra documental**: relatorios de fase nao substituem documentos vivos; depois de consolidados, devem ser arquivados.

### Correções Runtime e Paridade do desktop-next
- **EPG e Multiview corrigidos**: removidas chamadas ao comando inexistente `player_load`; EPG/Catch-up usam `player_play` via helper compartilhado e Multiview usa comandos `multiview_player_*` com pool de players por slot.
- **Backup desktop funcional**: exportação/importação agora usa diálogo nativo Tauri e envia `{ path }` ao backend FastAPI, mantendo senhas fora do arquivo exportado.
- **Controle parental na TV Ao Vivo**: desbloqueio adulto explícito por PIN, estado temporário por sessão e ação para bloquear novamente.
- **Reautenticação Xtream sob demanda**: resposta 401 do catálogo abre modal de senha protegido e recarrega catálogo após sucesso.
- **User-Agent nas Configurações**: campo editável com restauração do padrão, validação local/backend e aplicação no libmpv em nova reprodução.
- **Cobertura frontend mínima**: adicionado `npm run test:frontend` com Vitest para filtros de canais, backup/API, validação de User-Agent e contrato de playback.

### Padronização do Player no desktop-next
- **Fluxo único de player para TV Ao Vivo, Filmes e Séries**: `useNativePlayerViewport` centraliza a geometria da child window nativa do libmpv, incluindo resize, DPI scaling, fullscreen e polling de estabilidade.
- **OSD consistente em fullscreen**: controles aparecem por alguns segundos ao entrar em tela cheia ou interagir; por limitação de z-order Win32/WebView, o vídeo recua temporariamente enquanto o OSD está visível e volta a ocupar 100% da tela quando recolhe.
- **Ciclo de vida seguro entre seções**: troca de aba executa `player_stop` antes de desmontar a tela, e o Rust bloqueia eventos atrasados do mpv de reexibirem a janela nativa depois do stop.
- **VOD/Séries estabilizados**: reprodução de filme validada no app principal; Filmes e Séries usam estado isolado por rota e não deixam overlay preto ao alternar entre seções.
- **Janela frameless movível entre monitores**: titlebar customizada passou a usar `startDragging()` explícito.
- **Auditoria documental do desktop-next**: documentação viva separada de relatórios históricos, caminhos corrigidos para `apps/desktop-next`, endpoints revisados contra o código e checklist ajustado para a suíte atual do backend.
- **Disclaimer legal ampliado**: aba Disclaimer e documento `LEGAL_DISCLAIMER.md` atualizados com Termo de Responsabilidade e Uso.

### 🎬 Validação Real e Observabilidade do Player Nativo no desktop-next
- **Loop de Eventos C do libmpv**: Thread dedicada em Rust consumindo `mpv_wait_event` e emitindo eventos IPC estruturados (`player://state`, `player://loaded`, `player://first-frame`, `player://error`, `player://metrics`).
- **Máquina de Estados Única**: Estados formais `idle`, `creating`, `loading`, `playing`, `paused`, `stopped`, `ended`, `error`, `destroyed` com backend Rust como fonte de verdade.
- **Win32 Z-Order e DPI Awareness**: Posicionamento da child window `STATIC` com `HWND_TOP` e conversão de coordenadas CSS para pixels físicos do monitor via `scale_factor`.
- **Resolução Automática do .venv Python**: O backend FastAPI é iniciado explicitamente pelo executável `.venv/Scripts/python.exe`, garantindo que dependências de API e cache de logos funcionem de forma confiável.

---

## [2.4.0] - 2026-08-22 (Fase 4: Hardening de Rede, TLS, Downloads, Parsing e Resolução DNS)

### 🚀 Features & Inovações
- **Camada Central de Segurança de Rede (`src/network_security.py`)**:
  - Contexto SSL estrito por padrão (`check_hostname=True`, `verify_mode=ssl.CERT_REQUIRED`). Rejeição de certificados autoassinados, expirados ou inválidos.
  - Limites rígidos de download: Imagens (10 MB), M3U (25 MB), EPG compactado (50 MB), EPG descompactado (250 MB), JSON API (10 MB).
  - Leitura em blocos de 64 KB com interrupção cumulativa e cancelamento cooperativo via `CancellationToken`.
  - `SafeRedirectHandler`: limitação a 5 saltos, bloqueio de transição para esquemas proibidos e expurgo preventivo de cabeçalhos de autenticação ao mudar de host.
- **EPG Seguro, Proteção Contra GZIP Bombs e API Xtream em Tempo Real (`src/epg_core.py`, `src/xtream_client.py`)**:
  - `safe_decompress_gzip`: Descompressão em streaming com barreira estrita de 250 MB.
  - Sincronização inteligente de EPG sob demanda via API Xtream (`get_short_epg` e `get_simple_data_table`) para canais ao vivo em tempo real com decodificação Base64 e suporte a múltiplos formatos de data.
  - Algoritmo de normalização e fuzzy matching `normalize_channel_name()` para casar canais decorados (`TV SPORTV FHD¹`, etc.) com o guia.
  - Restauração automática de credenciais do cofre seguro do Windows antes da sincronização de EPG ao iniciar a partir do cache local.
  - Tratamento tolerante de XML malformado (`ET.ParseError`) sem corromper o estado em memória e preservando o guia anterior.
- **Cache de Imagens Atômico e Limpeza LRU (`src/image_loader.py`)**:
  - Eliminação total do `ssl.CERT_NONE` permissivo.
  - Gravação atômica via arquivos `.tmp` promovidos com `replace`.
  - Limpeza automática de cache em disco com limite de 500 MB ordenada por `mtime`.
- **DNS Explícito Sem Monkey-Patch Global (`src/custom_dns.py`)**:
  - Implementação da classe `DnsResolver` com resolução explícita de IPv4/IPv6 literais sem chamadas desnecessárias de rede.
  - Remoção do monkey-patch global de `socket.getaddrinfo` na inicialização da aplicação, preservando SNI e TLS em chamadas Python.

### 🧪 Testes Automatizados
- Criação de `tests/test_phase4_network_security.py` com 19 novos testes unitários automatizados, elevando a suíte de 116 para **135 testes unitários automatizados** com 100% de aprovação.

---

## [2.3.0] - 2026-08-21 (Fase 3: Cofre Local Seguro de Credenciais no Windows)

### 🚀 Features & Inovações
- **Cofre Nativo Seguro com Windows Credential Manager (`src/credential_store.py`)**:
  - Implementação isolada e resiliente via `ctypes` (`advapi32.dll`: `CredWriteW`, `CredReadW`, `CredDeleteW`, `CredFree`) sob namespace `TV2All/Xtream/<profile_id>`.
  - Opção no cadastro/edição de fontes: *"Lembrar senha neste dispositivo (Windows Credential Manager)"*.
  - A senha nunca é serializada em `player_sources.json`, caches de catálogo, backups ou logs.
- **Hardening de Backup e Isolamento de Dispositivos (`src/backup_manager.py`)**:
  - Ao importar backup de outro dispositivo, todas as flags `remember_password` são convertidas para `False` e novos UUIDs são gerados, exigindo reautenticação explícita.

### 🧪 Testes Automatizados
- Criação de `tests/test_phase3_credential_store.py` com 18 testes unitários automatizados.

---

## [2.2.1] - 2026-08-21 (Fase 2.1: Correção de Concorrência no Splash e Inicialização)

### 🚀 Features & Inovações
- **Desacoplamento Rigoroso de Rede no Splash Screen**:
  - Eliminação de qualquer I/O remoto ou chamada síncrona de rede durante a abertura da aplicação.
  - Leitura rápida de cache local em disco com fallback assíncrono para sincronização remota via `BackgroundTask`.

---

## [2.2.0] - 2026-08-21 (Fase 2: Concorrência, Workers e Encerramento Ordenado)

### 🚀 Features & Inovações
- **Infraestrutura de Tarefas Assíncronas (`src/ui/workers.py`)**:
  - Implementação de `BackgroundTask` (`QRunnable`), `WorkerSignals` e `CancellationToken` cooperativo.
  - Controle incremental de geração (`generation: int`) para anular respostas obsoletas.
  - Encerramento determinístico com `closeEvent` na janela principal.

---

## [2.1.0] - 2026-08-21 (Fase 1: Estabilização de Paths e Reautenticação)
 
### 🚀 Features & Inovações
- **Centralização de Caminhos (`src/app_paths.py`)**:
  - Resolução determinística e idempotente de diretórios do usuário em `%LOCALAPPDATA%\TV2All\`.
  - Reautenticação sob demanda em memória com `ReauthenticationDialog` (`AUTH_REQUIRED`).

---

## [2.0.0] - 2026-08-21
- **Arquitetura Modular UI & Serviços**: Separação das páginas da interface em submódulos dedicados em [`src/ui/pages/`](file:///c:/projetos/iptv/src/ui/pages).
- **Catch-up / Timeshift Integrado**: Conexão da grade EPG e do botão de replay diretamente com o `PlaybackController`.
- **Checker Modularizado**: Separação do verificador CLI em [`src/checker/`](file:///c:/projetos/iptv/src/checker).

---

## [1.0.0] - 2026-08-21

### 📦 Initial Release
- Importação inicial do projeto TV2All:
  - Reprodutor desktop com PySide6 e motor libmpv.
  - Verificador de conectividade de hosts IPTV com relatórios em Markdown e CSV.
  - Suporte básico a M3U, Xtream Codes e portal Stalker.

---

## 📜 Histórico de Auditorias e Fases Consolidadas

1. **Auditoria Arquitetural Inicial (21/08/2026 — base de 71 testes)**:
   - Diagnosticou riscos em caminhos mutáveis na pasta de instalação, chamadas síncronas de rede travando a UI, descarte de senhas sem reautenticação e ausência de `closeEvent` seguro para handles libmpv.
2. **Fase 1 — Estabilização de Caminhos e Reautenticação (81 testes)**:
   - Isolamento em `%LOCALAPPDATA%\TV2All\`, migração de dados legados (`app_paths.py`), limite de 5MB no backup e fluxo `AUTH_REQUIRED`.
3. **Fase 2 — Concorrência, Workers e Encerramento Ordenado (89 testes)**:
   - Criação de `workers.py` assíncrono com controle de gerações e `closeEvent`.
4. **Fase 2.1 — Concorrência no Splash e Startup (98 testes)**:
   - Desacoplamento de rede durante o splash screen e inicialização limpa.
5. **Fase 3 — Cofre Local Seguro no Windows (116 testes)**:
   - *Windows Credential Manager* via `advapi32.dll` sob namespace `TV2All/Xtream/<profile_id>`.
6. **Fase 4 — Hardening de Rede, TLS, Downloads, Parsing e DNS (135 testes)**:
   - Camada `network_security.py`, TLS estrito, limites de download e descompressão segura de EPG, cache atômico de imagens, `DnsResolver` explícito e eliminação do monkey-patch global de sockets.
