# TV2All — Ultimate IPTV Player & Diagnostic Suite

> **Website Oficial**: [tv2all.com.br](https://tv2all.com.br)  
> Monorepo integrado contendo reprodutores desktop de alta performance (versão estável Qt e reescrita moderna Tauri) e utilitário CLI de diagnóstico avançado de conectividade IPTV.

---

## 📑 Índice da Documentação Técnica

Para consultar as especificações detalhadas, consulte os documentos dedicados:

* 🏛️ **[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)** — Arquitetura de software, estrutura monorepo, módulos e decisões de design.
* ⚙️ **[docs/CONFIGURATION.md](docs/CONFIGURATION.md)** — Variáveis de ambiente, schemas JSON, configurações da interface e flags da CLI.
* 🤝 **[docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)** — Guia de desenvolvimento, padrões de código e suíte de testes automatizados.
* 🔒 **[docs/SECURITY.md](docs/SECURITY.md)** — Modelo de ameaças, TLS estrito, limites de download, cofre nativo e checklist de segurança.
* 📜 **[CHANGELOG.md](CHANGELOG.md)** — Histórico cronológico de versões, entregas e notas de release.

---

## 1. Visão Geral dos Subprojetos

O repositório organiza-se em três domínios funcionais:

1. **[apps/legacy-qt/](apps/legacy-qt/README.md) (TV2All Player Pro)**: Reprodutor desktop em PySide6/Qt6 com decodificação acelerada por hardware via motor embutido **libmpv** (ctypes). Possui interface dark moderna com glassmorphism, suporte completo a playlists M3U/M3U8, API Xtream Codes e portais Stalker/Ministra, catálogo de Filmes e Séries (com modal de temporadas e episódios), grade de programação EPG (XMLTV com suporte a GZIP e proteção contra expansão excessiva), Catch-up/Timeshift integrado, modo Multiview (2 e 4 telas), controle parental (+18 com hash PBKDF2), resolvedor DNS explícito e zapping HW+.
2. **[apps/desktop-next/](apps/desktop-next/README.md) (Desktop Next - Tauri)**: Reescrita moderna do player desktop em **Tauri 2 + React + TypeScript + libmpv nativo em Rust**, combinando a fluidez de interface web com zapping instantâneo em janela C/Rust nativa.
3. **[checker/](checker/README.md) (IPTV Diagnostic Checker CLI)**: Utilitário robusto e independente de linha de comando para auditoria técnica de servidores IPTV: resolução DNS com múltiplos servidores, testes de conectividade TCP em portas de serviço e portal, validação de playlists (`/get.php`), portais (`/c/`), EPG (`/xmltv.php`), API Xtream (`/player_api.php`), trava de execução exclusiva (`.iptv_checker.lock`) e política de quarentena.

---

## 2. Estrutura do Monorepo

```
c:/projetos/iptv/
├── apps/
│   ├── legacy-qt/                       # App TV2All Player Pro (PySide6 / libmpv)
│   │   ├── src/                         # Código-fonte da aplicação Qt
│   │   ├── tests/                       # Suíte de testes unitários do player
│   │   ├── data/                        # Assets (logo) e demo_playlist.m3u
│   │   ├── runtime/                     # Binário nativo libmpv (libmpv-2.dll)
│   │   ├── requirements.txt             # Dependências Python (PySide6)
│   │   └── README.md                    # Documentação do app legado Qt
│   └── desktop-next/                    # Nova reescrita Tauri + React + libmpv
│       ├── backend/                     # API FastAPI local de persistência
│       ├── src-tauri/                   # Backend Rust Tauri e bindings libmpv
│       ├── package.json                 # Dependências frontend React/Vite
│       └── README.md                    # Documentação do app Tauri
├── checker/                             # IPTV Diagnostic Checker CLI
│   ├── checker/                         # Pacote modular da CLI (cli, network, report, etc.)
│   ├── data/                            # Lista de hosts (iptv_hosts.list) e estado local
│   ├── reports/                         # Diretório de saída de relatórios
│   ├── tests/                           # Testes automatizados do checker
│   ├── check_iptv_service.py            # Ponto de entrada executável
│   ├── requirements.txt                 # Dependências Python (dnspython)
│   └── README.md                        # Documentação do Checker CLI
├── shared/                              # Utilitários compartilhados (url_security, iptv_urls)
│   └── src/
├── docs/                                # Documentação técnica unificada
├── CHANGELOG.md                         # Histórico completo de releases
└── .gitignore                           # Regras de exclusão do repositório
```

---

## 3. Como Executar Cada Aplicação

### 3.1. Executar o Player Legado (PySide6 / Qt)

```powershell
# Instalação das dependências
python -m pip install -r apps/legacy-qt/requirements.txt

# Execução
python apps/legacy-qt/src/iptv_player.py
```

### 3.2. Executar o Verificador de Conectividade (Checker CLI)

```powershell
# Instalação das dependências
python -m pip install -r checker/requirements.txt

# Execução com lista de hosts
python checker/check_iptv_service.py --hosts-file checker/data/iptv_hosts.list
```

### 3.3. Executar o Desktop Next (Tauri)

```powershell
cd apps/desktop-next
npm install
npm run tauri:dev
```

---

## 4. Testes Automatizados

Para rodar a suíte completa de testes (141 testes) a partir da raiz:

```powershell
python -m pytest -v
```

Ou executar testes de um subprojeto específico:

```powershell
# Testes do Player Qt:
python -m pytest apps/legacy-qt/tests/ -v

# Testes do Checker CLI:
python -m pytest checker/tests/ -v
```
