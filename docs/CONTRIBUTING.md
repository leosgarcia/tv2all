# Guia de Contribuição — TV2All

Este documento é a **fonte única de verdade** sobre configuração do ambiente de desenvolvimento, convenções de código, diretrizes de concorrência, execução de testes automatizados e fluxo de contribuição do **TV2All**.

---

## 1. Configuração do Ambiente de Desenvolvimento

### 1.1. Pré-requisitos
* **Python 3.10** ou superior instalado no Windows.
* **Git** instalado e configurado.
* **libmpv-2.dll** (para execução da interface gráfica) presente na pasta `runtime/`.

### 1.2. Criação do Ambiente Virtual e Instalação

Abra o terminal (PowerShell) na raiz do repositório:

```powershell
# Criação do ambiente virtual
python -m venv .venv

# Ativação do ambiente
.\.venv\Scripts\Activate.ps1

# Atualização de ferramentas de empacotamento
python -m pip install --upgrade pip setuptools wheel

# 1. Instalação das dependências da CLI de diagnóstico
python -m pip install -r checker/requirements.txt

# 2. Instalação das dependências da interface gráfica (PySide6)
python -m pip install -r apps/legacy-qt/requirements.txt
```

---

## 2. Convenções de Código e Padrões de Engenharia

* **Tipagem Estática**: Todo código novo deve incluir anotações de tipo explícitas (`from __future__ import annotations`, tipos em argumentos e retornos de funções).
* **Nomenclatura**:
  - Módulos e pacotes: `snake_case.py` (ex: `network_security.py`, `catalog_loader.py`).
  - Classes: `PascalCase` (ex: `DnsResolver`, `CatalogLoader`, `PlaybackController`).
  - Funções, métodos e variáveis: `snake_case`.
  - Constantes: `UPPER_SNAKE_CASE`.
* **Segurança e Rede por Padrão (Fase 4)**:
  - **Nunca** utilize `ssl.CERT_NONE` ou desative `check_hostname`. Utilize `get_default_ssl_context()` de `apps/legacy-qt/src/network_security.py`.
  - Downloads devem respeitar limites máximos de bytes e validação prévia de esquemas (`http`, `https`).
  - Não realize monkey-patching em `socket.getaddrinfo`. Utilize a classe `DnsResolver` explicitamente.
  - Sempre utilize `redact_url()` antes de serializar ou logar endpoints externos.
* **Concorrência e Operações Assíncronas**:
  - **Nunca** realize operações de rede na thread principal do Qt. Encapsule tarefas em `BackgroundTask` e execute via `QThreadPool.globalInstance()`.

---

## 3. Execução da Suíte de Testes Automatizados

Antes de abrir qualquer Pull Request, certifique-se de que toda a suíte de testes automatizados está passando com sucesso:

```powershell
# Execução da suíte completa
python -m pytest -v

# Execução focada nos testes do player Qt
python -m pytest apps/legacy-qt/tests/ -v

# Execução focada nos testes do Checker CLI
python -m pytest checker/tests/ -v
```

### 3.1. Smoke Test de UI (Modo Offscreen)
Para testar os componentes de interface gráfica sem necessidade de renderização interativa na tela:

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.\.venv\Scripts\python.exe -m unittest discover -s .\tests -v
$env:QT_QPA_PLATFORM=""
```

---

## 4. Mapeamento de Cobertura de Testes Automatizados

A suíte evolui junto com o projeto. Use `python -m pytest -v` como fonte atual da contagem e dos arquivos coletados. A tabela abaixo registra a cobertura histórica dos módulos principais:

| Arquivo de Teste | Módulos Testados | Quantidade de Testes |
|---|---|:---:|
| [`tests/test_app_paths.py`](file:///c:/projetos/iptv/tests/test_app_paths.py) | `src/app_paths.py` | 5 |
| [`tests/test_backup_manager.py`](file:///c:/projetos/iptv/tests/test_backup_manager.py) | `src/backup_manager.py` | 7 |
| [`tests/test_catalog_loader.py`](file:///c:/projetos/iptv/tests/test_catalog_loader.py) | `src/catalog_loader.py` | 3 |
| [`tests/test_checker.py`](file:///c:/projetos/iptv/tests/test_checker.py) | `src/checker/*` (`cli.py`, `network.py`, `state.py`, `report.py`) | 10 |
| [`tests/test_custom_dns.py`](file:///c:/projetos/iptv/tests/test_custom_dns.py) | `src/custom_dns.py` | 6 |
| [`tests/test_epg_catchup_ui.py`](file:///c:/projetos/iptv/tests/test_epg_catchup_ui.py) | `src/catchup_core.py`, `src/epg_core.py`, `src/iptv_player.py` | 3 |
| [`tests/test_epg_xtream.py`](file:///c:/projetos/iptv/tests/test_epg_xtream.py) | `src/epg_core.py`, `src/xtream_client.py` | 2 |
| [`tests/test_image_loader.py`](file:///c:/projetos/iptv/tests/test_image_loader.py) | `src/image_loader.py` | 6 |
| [`tests/test_new_features.py`](file:///c:/projetos/iptv/tests/test_new_features.py) | `src/catchup_core.py`, `src/zapping_engine.py`, `src/parental_manager.py`, `src/stalker_client.py`, `src/vod_core.py`, `src/epg_core.py` | 7 |
| [`tests/test_phase2_1_startup.py`](file:///c:/projetos/iptv/tests/test_phase2_1_startup.py) | `src/iptv_player.py`, `src/catalog_loader.py`, `src/catalog_cache.py` | 9 |
| [`tests/test_phase2_workers.py`](file:///c:/projetos/iptv/tests/test_phase2_workers.py) | `src/ui/workers.py`, `src/iptv_player.py`, `src/epg_core.py` | 8 |
| [`tests/test_phase3_credential_store.py`](file:///c:/projetos/iptv/tests/test_phase3_credential_store.py) | `src/credential_store.py`, `src/source_core.py`, `src/source_store.py`, `src/iptv_player.py`, `src/catalog_loader.py`, `src/backup_manager.py` | 18 |
| [`tests/test_phase4_network_security.py`](file:///c:/projetos/iptv/tests/test_phase4_network_security.py) | `src/network_security.py`, `src/custom_dns.py`, `src/image_loader.py`, `src/epg_core.py` | 19 |
| [`tests/test_playback_controller.py`](file:///c:/projetos/iptv/tests/test_playback_controller.py) | `src/services/playback_controller.py` | 4 |
| [`tests/test_player_core.py`](file:///c:/projetos/iptv/tests/test_player_core.py) | `src/player_core.py`, `src/mpv_player.py` | 3 |
| [`tests/test_reauthentication.py`](file:///c:/projetos/iptv/tests/test_reauthentication.py) | `src/ui/dialogs/reauthentication_dialog.py`, `src/catalog_loader.py` | 5 |
| [`tests/test_source_core.py`](file:///c:/projetos/iptv/tests/test_source_core.py) | `src/source_core.py`, `src/source_store.py`, `src/catalog_cache.py` | 7 |
| [`tests/test_tmdb_client.py`](file:///c:/projetos/iptv/tests/test_tmdb_client.py) | `src/tmdb_client.py` | 9 |
| [`tests/test_ui_dialogs.py`](file:///c:/projetos/iptv/tests/test_ui_dialogs.py) | `src/ui/dialogs/*`, `src/ui/splash.py`, `src/iptv_player.py` | 4 |
| **Total Geral** | | **135 testes** |

---

## 5. Checklist para Envio de Pull Requests (PR)

Antes de submeter suas alterações:

- [ ] A suíte automatizada está passando com sucesso (`python -m pytest -v`).
- [ ] O teste de UI em modo offscreen foi executado sem gerar erros ou regressões.
- [ ] Conexões de rede utilizam TLS estrito e leitura limitada via `network_security.py`.
- [ ] Nenhuma credencial, token ou endpoint sensível foi incluído no código ou nos testes.
- [ ] O arquivo `CHANGELOG.md` foi atualizado descrevendo as mudanças.
