# TV2All / IPTV Suite — Relatório de Auditoria e Divergências da Documentação

Este documento detalha o confronto rigoroso entre a **documentação antiga (README anterior)** e o **código-fonte real** presente no repositório.

---

## 1. Mapeamento de Afirmações da Documentação Antiga

| # | Afirmação Antiga | Status | Justificativa / Análise no Código Real |
|---|---|---|---|
| 1 | *"Projeto para testar conectividade DNS, porta TCP, respostas HTTP e portal `/c/`."* | **Desatualizada** | O repositório evoluiu de um checker CLI para uma suíte completa composta pelo **TV2All Player Pro** (aplicativo desktop GUI em PySide6/Qt6 com MPV embutido, EPG, VOD, Séries, Multiview, Controle Parental) e pelo verificador de conectividade (`check_iptv_service.py`). |
| 2 | Estrutura de arquivos listada no README | **Desatualizada** | Faltavam na listagem do README vários módulos criados no núcleo e utilitários: `src/backup_manager.py`, `src/catalog_cache.py`, `src/catchup_core.py`, `src/custom_dns.py`, `src/image_loader.py`, `src/multiview_player.py`, `src/parental_manager.py`, `src/stalker_client.py`, `src/tmdb_client.py`, `src/vod_core.py`, `src/zapping_engine.py`, além do asset oficial `data/assets/tv2all_logo.jpg`. |
| 3 | Flags do verificador CLI `check_iptv_service.py` | **Confirmada** | Todas as flags descritas (`--hosts-file`, `--with-credentials`, `--no-credentials`, `--skip-portal`, `--scheme`, `--dns-server`, `--allow-insecure-http`, `--allow-private-addresses`, `--playlist-path`, `--portal-path`, `--check-epg`, `--check-api`, `--timeout`, `--retries`, `--verbose`) conferem com a implementação em `parse_args()`. Adicionalmente, as flags `--json`, `--service-port` e `--portal-port` existem no código e foram adicionadas à documentação. |
| 4 | Execução dos testes via `python -m unittest discover -s .\tests -v` | **Confirmada** | A suíte de testes executa 25 testes com 100% de aprovação em ~0.8s. |
| 5 | *"A interface de VOD, séries, Stalker, catch-up, timeshift e multiview ainda será construída sobre esses serviços."* | **Obsoleta** | A interface gráfica **já possui** telas e funcionalidades completas para VOD de filmes, Séries de TV (com modal `SeriesDetailDialog` para temporadas e episódios), Multiview (2 e 4 telas), EPG interativo com grade, controle parental com PIN e zapping otimizado. |
| 6 | *"Os perfis Xtream não gravam a senha no JSON. A senha permanece apenas em memória durante a sessão..."* | **Confirmada** | `SourceStore.save()` e `SourceProfile.to_dict(include_sensitive=False)` omitem deliberadamente a chave `password` ao gravar em `data/player_sources.json`. |
| 7 | Controle de erros e quarentena em `data/iptv_host_state.json` | **Confirmada** | O verificador registra falhas diárias e coloca em quarentena hosts com erros acumulados em 5 datas distintas (`QUARANTINE_ERROR_DAYS = 5`). |
| 8 | Presença de `libmpv-2.dll` em `runtime/` | **Confirmada** | `LibMpvPlayer.load()` em `src/mpv_player.py` busca `libmpv-2.dll`, `libmpv-1.dll` ou `libmpv.dll` dentro da pasta `runtime/`. |

---

## 2. Funcionalidades do Código Não Mencionadas na Documentação Antiga (Faltando)

As seguintes funcionalidades e arquiteturas existiam no código mas não estavam registradas no README anterior:

1. **Branding e Identidade TV2All**:
   - Nome oficial da aplicação: **TV2All Player Pro**.
   - Domínio oficial: `tv2all.com.br`.
   - Logotipo oficial em `data/assets/tv2all_logo.jpg` e ícone na aplicação.
2. **Aviso Legal / Disclaimer Obrigatório (`DisclaimerDialog`)**:
   - Exibição de termo de responsabilidade no primeiro início antes de acessar o aplicativo.
   - Persistência do aceite no arquivo de configurações local.
3. **DNS Customizado Anti-Bloqueio (`src/custom_dns.py`)**:
   - Monkey-patching de sockets para contornar bloqueios de DNS de operadoras utilizando Cloudflare (`1.1.1.1`), Google (`8.8.8.8`) e Quad9 (`9.9.9.9`).
4. **Cache Local Multinível (`src/catalog_cache.py` e `src/image_loader.py`)**:
   - Armazenamento em disco do catálogo completo em JSON para inicialização sub-segundo (<0.2s).
   - Carregamento assíncrono de logos e capas em `QThreadPool` com cache em memória RAM e disco (`data/cache/images/`).
5. **Modal de Detalhes e Episódios de Séries (`SeriesDetailDialog`)**:
   - Consulta dinâmica de temporadas e episódios via `get_series_info` no Xtream Codes API (`src/xtream_client.py`).
   - Visualização de pôster, nota, sinopse, duração de episódios e reprodução instantânea com duplo clique.
6. **Controles OSD Modernos e Teclas de Atalho de Player de TV**:
   - Barra OSD centralizada em formato cápsula flutuante com auto-hide temporizado em tela cheia.
   - Botão dinâmico de proporção de vídeo (`📐 16:9`, `📐 4:3`, `📐 21:9`, `📐 Auto`).
   - Navegação por controle remoto: Zapping numérico (0-9 com buffer), Espaço (Play/Pause), M (Mudo), F/F11/ESC (Tela cheia), A (Aspect ratio), S (Parar), PageUp/PageDown (Navegação de canais).
7. **Watchdog de Reconexão Automática**:
   - Monitoramento contínuo da saúde do stream via mpv com tentativa de reconexão automática em caso de queda de sinal.

---

## 3. Cobertura de Testes Automatizados

### Módulos Cobertos por Testes (`tests/` — 25 testes)
* `src/check_iptv_service.py` (`tests/test_checker.py` — 10 testes)
* `src/epg_core.py` (`tests/test_epg_xtream.py`, `tests/test_new_features.py` — 3 testes)
* `src/xtream_client.py` (`tests/test_epg_xtream.py` — 1 teste)
* `src/catchup_core.py` (`tests/test_new_features.py` — 1 teste)
* `src/zapping_engine.py` (`tests/test_new_features.py` — 1 teste)
* `src/parental_manager.py` (`tests/test_new_features.py` — 1 teste)
* `src/stalker_client.py` (`tests/test_new_features.py` — 1 teste)
* `src/vod_core.py` (`tests/test_new_features.py` — 1 teste)
* `src/player_core.py` (`tests/test_player_core.py` — 2 testes)
* `src/mpv_player.py` (`tests/test_player_core.py` — 1 teste)
* `src/source_core.py` e `src/source_store.py` (`tests/test_source_core.py` — 4 testes)

### Funcionalidades sem Testes Automatizados Dedicados
1. `src/tmdb_client.py`: Consultas à API TMDB (busca de filmes, séries e metadados).
2. `src/backup_manager.py`: Funções de exportação e importação de backups JSON.
3. `src/catalog_cache.py`: Gravação, leitura e validação de TTL do cache de catálogo em disco.
4. `src/image_loader.py`: Fila de download assíncrono e armazenamento de imagens em cache duplo.
5. `src/custom_dns.py`: Resolução DNS customizada e patch de sockets.
6. `src/multiview_player.py`: Criação e ciclo de vida de múltiplas instâncias mpv para visualização simultânea.
7. `src/iptv_player.py`: Testes de interface gráfica PySide6 (widgets, janelas de diálogo e fluxo de eventos).
