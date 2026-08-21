# TV2All — Ultimate IPTV Player & Diagnostic Suite

> **Website Oficial**: [tv2all.com.br](https://tv2all.com.br)  
> Solução integrada para reprodução de mídia de alta performance (GUI) e diagnóstico avançado de conectividade IPTV (CLI).

---

## 1. Visão Geral do Projeto

O projeto é composto por dois componentes principais integrados:

1. **TV2All Player Pro (`src/iptv_player.py`)**: Reprodutor desktop profissional em PySide6/Qt6 alimentado pelo motor de mídia de baixa latência **libmpv** (ctypes), com interface moderna dark/glassmorphism, aceleração por hardware, grade de programação EPG interativa, catálogo de VOD (filmes) e Séries (temporadas e episódios), modo Multiview (até 4 telas), controle parental (+18) com PIN protegido por hash SHA-256, DNS anti-bloqueio customizado e zapping numérico otimizado para TV.
2. **IPTV Diagnostic & Connectivity Checker (`src/check_iptv_service.py`)**: Utilitário robusto de linha de comando para auditoria de endpoints IPTV: resolução DNS com suporte a múltiplos servidores, conectividade TCP, testes HTTP de playlists (`/get.php`), portais Ministra/Stalker (`/c/`), EPG (`/xmltv.php`), API Xtream (`/player_api.php`), controle de concorrência por arquivo de trava (`.iptv_checker.lock`) e quarentena de falhas persistentes.

---

## 2. Estrutura de Módulos e Componentes

```
c:/projetos/iptv/
├── data/
│   ├── assets/
│   │   └── tv2all_logo.jpg          # Logotipo oficial da aplicação
│   ├── cache/                       # Cache local de catálogo e imagens
│   ├── iptv_hosts.list              # Lista de hosts para o verificador CLI
│   ├── iptv_host_state.json         # Histórico de falhas diárias e quarentena do checker
│   └── player_sources.json          # Configurações locais, fontes e favoritos do player
├── docs/
│   └── divergencias_e_auditoria.md  # Relatório comparativo detalhado da documentação
├── reports/                         # Relatórios em Markdown, logs e CSVs do verificador
├── runtime/                         # DLLs do libmpv (libmpv-2.dll) para o player
├── src/
│   ├── backup_manager.py            # Exportação e importação de configurações em JSON
│   ├── catalog_cache.py             # Cache de catálogo local em disco (TTL configurável)
│   ├── catchup_core.py              # Gerador de URLs para Catch-up/Timeshift (Flussonic/Xtream)
│   ├── check_iptv_service.py        # Verificador CLI de conectividade e segurança
│   ├── custom_dns.py                # Resolvedor DNS customizado anti-bloqueio de operadoras
│   ├── epg_core.py                  # Parser XMLTV (com suporte a GZIP) e EpgStore
│   ├── image_loader.py              # Carregador assíncrono de logos/pôsteres (QThreadPool + LRU)
│   ├── iptv_player.py               # Interface gráfica principal TV2All (PySide6)
│   ├── mpv_player.py                # Adaptador ctypes para motor libmpv embutido
│   ├── multiview_player.py          # Gerenciador de instâncias simultâneas do multiview
│   ├── parental_manager.py          # Controle parental, PIN SHA-256 e filtro de categorias adultas
│   ├── player_core.py               # Parser de playlists M3U/M3U8 com metadados estendidos
│   ├── source_core.py               # Modelo de dados SourceProfile e geradores de URLs
│   ├── source_store.py              # Persistência de fontes, favoritos e settings
│   ├── stalker_client.py            # Cliente da API Stalker/Ministra Portal
│   ├── tmdb_client.py               # Integração com API The Movie Database (TMDB v3)
│   ├── vod_core.py                  # Modelos de dados e parsers de VOD (filmes e séries)
│   ├── xtream_client.py             # Cliente completo da API Xtream Codes (player_api.php)
│   └── zapping_engine.py            # Perfis de buffer e cache de rede para zapping rápido
├── tests/                           # Suíte de testes automatizados (unittest)
├── requirements.txt                 # Dependências do verificador CLI (dnspython)
└── requirements-player.txt          # Dependências da interface gráfica (PySide6)
```

---

## 3. Instalação e Configuração

### Pré-requisitos
* Python 3.10 ou superior instalado no Windows.
* Dependências do projeto instaladas no ambiente virtual (`.venv`).

### Passo 1: Instalar dependências

```powershell
# Dependências do verificador CLI
python -m pip install -r .\requirements.txt

# Dependências da interface gráfica TV2All
python -m pip install -r .\requirements-player.txt
```

### Passo 2: Motor de Mídia (`runtime/`)
Para reprodução de vídeo, coloque o arquivo `libmpv-2.dll` (ou `libmpv-1.dll`/`libmpv.dll`) dentro da pasta `runtime/`.

---

## 4. Como Executar o TV2All Player Pro (GUI)

Para iniciar o aplicativo desktop:

```powershell
python .\src\iptv_player.py
```

### Navegação Principal da Interface

1. **📺 TV Ao Vivo**:
   - Navegação por Categorias com contadores de canais em tempo real.
   - Lista de canais com logotipos em alta definição carregados assincronamente.
   - Painel informativo com programa EPG atual e sinopse.
   - Player de vídeo com OSD flutuante centralizado e indicador de canal (overlay).
2. **🎬 Filmes & Séries**:
   - **Filmes (VOD)**: Grade de pôsteres com notas ⭐, busca e reprodução direta.
   - **Séries de TV**: Catálogo de séries com modal interativo (`SeriesDetailDialog`) contendo detalhes, seletor de temporadas, episódios com duração e botão de play.
3. **📅 Grade EPG**:
   - Tabela de programação por horário com busca instantânea.
4. **🔲 Multiview**:
   - Divisão em 2 telas (1x2) ou 4 telas (2x2 Quad) com reprodução independente.
5. **⚙️ Configurações**:
   - Adição e gerenciamento de perfis (M3U, Xtream Codes, Stalker).
   - Definição de PIN parental e bloqueio de conteúdo adulto.
   - Backup e Restauração de configurações em arquivo JSON.
   - Seleção de perfis de buffer de rede (Ultra Rápido, Equilibrado, Alta Estabilidade).
6. **🔄 Atualizar Lista**:
   - Limpa o cache local e sincroniza todo o catálogo diretamente do servidor.

### Atalhos de Teclado e Controle Remoto de TV

| Tecla / Atalho | Ação |
|---|---|
| `Espaço` | Pausar / Continuar Reprodução |
| `ESC` / `F` / `F11` | Alternar Modo Tela Cheia (com auto-hide do OSD) |
| `0` a `9` | Zapping Numérico de Canais (com confirmação automática) |
| `Page Up` / `Seta Cima` | Próximo Canal |
| `Page Down` / `Seta Baixo`| Canal Anterior |
| `M` / `Volume Mute` | Mutar / Desmutar Áudio |
| `+` / `=` / `Volume Up` | Aumentar Volume |
| `-` / `_` / `Volume Down`| Diminuir Volume |
| `A` | Alternar Proporção de Vídeo (`16:9` → `4:3` → `21:9` → `Auto`) |
| `S` | Parar Reprodução |
| `F5` | Adicionar / Remover Canal dos Favoritos |

---

## 5. Como Executar o Verificador de Conectividade (CLI)

O script `src/check_iptv_service.py` audita listas de servidores com segurança e controle de concorrência.

### Configuração de Credenciais (`.env`)

Crie ou edite o arquivo `.env` na raiz do projeto:

```dotenv
IPTV_USERNAME=seu_usuario
IPTV_PASSWORD=sua_senha
```

### Comandos de Diagnóstico

#### 1. Verificação pública sem credenciais (Padrão e Recomendado)
```powershell
python .\src\check_iptv_service.py --hosts-file .\data\iptv_hosts.list --no-credentials --skip-portal --timeout 3 --retries 1 --verbose
```

#### 2. Verificação autenticada (Exige `--with-credentials` e HTTPS por padrão)
```powershell
python .\src\check_iptv_service.py --hosts-file .\data\iptv_hosts.list --with-credentials --scheme https --verbose
```

#### 3. Substituir credenciais na linha de comando
```powershell
python .\src\check_iptv_service.py --hosts-file .\data\iptv_hosts.list --with-credentials --username meu_user --password minha_senha --scheme https
```

#### 4. Auditoria com servidores DNS customizados (repetível)
```powershell
python .\src\check_iptv_service.py --hosts-file .\data\iptv_hosts.list --no-credentials --dns-server 1.1.1.1 --dns-server 8.8.8.8 --verbose
```

#### 5. Verificar endpoints de EPG e API Xtream
```powershell
python .\src\check_iptv_service.py --hosts-file .\data\iptv_hosts.list --with-credentials --scheme https --check-epg --check-api --verbose
```

#### 6. Exportar resultado estruturado em JSON
```powershell
python .\src\check_iptv_service.py --hosts-file .\data\iptv_hosts.list --no-credentials --json
```

### Todas as Opções e Parâmetros da CLI (`check_iptv_service.py`)

| Flag / Parâmetro | Tipo | Padrão | Descrição |
|---|---|---|---|
| `hosts` | Posicional | `[]` | Host(s) informados diretamente na linha de comando |
| `--hosts-file` | `Path` | `None` | Caminho para arquivo de texto contendo lista de hosts/URLs |
| `--username` | `str` | `None` | Usuário Xtream (usado com `--with-credentials`) |
| `--password` | `str` | `None` | Senha Xtream (usado com `--with-credentials`) |
| `--with-credentials` | `flag` | `False` | Habilita envio de credenciais do `.env` ou CLI |
| `--no-credentials` | `flag` | `True` | Bloqueia envio de credenciais (política segura) |
| `--allow-insecure-http`| `flag`| `False` | Permite envio de credenciais sobre HTTP sem criptografia |
| `--allow-private-addresses`| `flag`| `False`| Permite envio de credenciais para IPs locais/privados |
| `--service-port` | `int` | `8880` | Porta TCP do serviço principal get.php |
| `--portal-port` | `int` (repetível) | `[80, 443]` | Portas a testar para o portal /c/ |
| `--skip-portal` | `flag` | `False` | Pula testes do portal /c/ para acelerar listas grandes |
| `--scheme` | `str` (repetível) | `['http', 'https']` | Protocolos para teste (`http` ou `https`) |
| `--playlist-path` | `str` | `"/get.php"` | Caminho do endpoint da playlist |
| `--portal-path` | `str` | `"/c/"` | Caminho do endpoint do portal |
| `--check-epg` | `flag` | `False` | Testa endpoint `xmltv.php` |
| `--check-api` | `flag` | `False` | Testa endpoint `player_api.php` |
| `--timeout` | `float` | `12.0` | Tempo limite em segundos por tentativa |
| `--retries` | `int` | `3` | Número de tentativas por teste |
| `--dns-server` | `str` (repetível) | `None` (DNS SO) | Endereço IP do servidor DNS para resolução direta |
| `--verbose` | `flag` | `False` | Exibe logs detalhados em tempo real no terminal |
| `--json` | `flag` | `False` | Retorna o relatório em formato JSON estruturado |

---

## 6. Estado Real das Funcionalidades

| Recurso | Status no Núcleo (`src/`) | Status na Interface (`TV2All`) | Arquivo Principal |
|---|:---:|:---:|---|
| **Player MPV HW/HW+** | ✅ Completo | ✅ Conectado | `src/mpv_player.py` |
| **Playlists M3U / M3U8** | ✅ Completo | ✅ Conectado | `src/player_core.py` |
| **Xtream Codes API** | ✅ Completo | ✅ Conectado | `src/xtream_client.py` |
| **Catálogo VOD (Filmes)** | ✅ Completo | ✅ Conectado | `src/vod_core.py` |
| **Séries & Episódios** | ✅ Completo | ✅ Conectado | `src/vod_core.py` + `SeriesDetailDialog` |
| **Guia EPG XMLTV** | ✅ Completo | ✅ Conectado | `src/epg_core.py` |
| **Modo Multiview** | ✅ Completo | ✅ Conectado | `src/multiview_player.py` |
| **Controle Parental (+18)** | ✅ Completo | ✅ Conectado | `src/parental_manager.py` |
| **Cache Local de Catálogo** | ✅ Completo | ✅ Conectado | `src/catalog_cache.py` |
| **Cache de Imagens Assíncrono**| ✅ Completo | ✅ Conectado | `src/image_loader.py` |
| **DNS Anti-Bloqueio** | ✅ Completo | ✅ Conectado | `src/custom_dns.py` |
| **Backup / Restauração JSON** | ✅ Completo | ✅ Conectado | `src/backup_manager.py` |
| **Zapping Otimizado & Buffers** | ✅ Completo | ✅ Conectado | `src/zapping_engine.py` |
| **Stalker / Ministra Portal** | ✅ Completo | ⚠️ Em backend | `src/stalker_client.py` |
| **Metadados TMDB v3** | ✅ Completo | ⚠️ Em backend | `src/tmdb_client.py` |
| **Catch-up / Timeshift URLs** | ✅ Completo | ⚠️ Em backend | `src/catchup_core.py` |

---

## 7. Segurança, Privacidade e Tratamento de Credenciais

1. **Aviso Legal Obrigatório**: O TV2All exige a leitura e aceite do termo de responsabilidade no primeiro acesso, declarando expressamente que o software funciona exclusivamente como player de mídia e não hospeda nem distribui nenhum tipo de conteúdo.
2. **Armazenamento de Senhas**:
   - As senhas de perfis Xtream **não são gravadas no arquivo JSON de fontes** (`data/player_sources.json`).
   - A serialização usa `to_dict(include_sensitive=False)`, mantendo credenciais apenas na memória de sessão.
3. **PIN Parental com Hashing Seguro**:
   - O PIN de controle parental é armazenado como hash SHA-256 (com salt), nunca em texto puro.
4. **Proteção no Verificador CLI**:
   - O envio de credenciais é bloqueado em HTTP inseguro por padrão (`--allow-insecure-http` é exigido explicitamente se necessário).
   - O envio de credenciais para IPs locais/privados é bloqueado por padrão contra vazamentos SSRF (`--allow-private-addresses` é exigido se intencional).
   - Credenciais em URLs de log são ofuscadas (`redact_url`).

---

## 8. Execução da Suíte de Testes Automatizados

O projeto possui suíte de testes unitários automatizados cobrindo o verificador, parsers, persistência, controle parental e motores de buffer.

```powershell
python -m unittest discover -s .\tests -v
```

Resultado da execução:
```text
Ran 25 tests in 0.77s
OK
```

---

## 9. Auditoria e Divergências Documentadas

Para consultar a análise detalhada item a item entre a documentação legada e a implementação real do código, consulte o arquivo:
📄 **[`docs/divergencias_e_auditoria.md`](docs/divergencias_e_auditoria.md)**
