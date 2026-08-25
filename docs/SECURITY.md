# TV2All — Diretrizes e Políticas de Segurança

Este documento é a **fonte única de verdade** sobre o modelo de ameaças, tratamento de dados sensíveis, política de TLS estrito, limites de download/descompressão, integração com o cofre nativo do Windows (*Windows Credential Manager*), regras de sanitização de URLs e checklist de segurança do **TV2All**.

---

## 1. Modelo de Ameaças e Dados Sensíveis

No contexto do TV2All, são considerados **dados estritamente confidenciais e pontos de risco**:

1. **Credenciais Xtream Codes**:
   - Nomes de usuário (`username`, `user`) e senhas (`password`, `pass`).
   - Tokens de autenticação e chaves de API (`token`, `api_key`).
2. **Identificadores de Dispositivos Stalker**:
   - Endereço MAC de decodificadores/portais Stalker (`mac`).
3. **PIN Parental**:
   - Código numérico de 4 dígitos utilizado para restringir acesso a categorias adultas (+18).
4. **Transporte Inseguro e Payloads Abusivos (Fase 4)**:
   - Certificados expirados, autoassinados ou divergentes de hostname em conexões HTTPS.
   - Respostas remotas infinitas ou gigantescas (GZIP bombs em XMLTV, imagens de centenas de megabytes).
   - Redirecionamentos para esquemas locais perigosos (`file:`, `data:`, `ftp:`) ou destinos externos com vazamento de credenciais.

---

## 2. Política Central de TLS, HTTP e Limites de Download

A segurança de rede é centralizada em [`src/network_security.py`](file:///c:/projetos/iptv/src/network_security.py).

### 2.1. TLS Estrito por Padrão
* Todas as conexões HTTPS utilizam `ssl.create_default_context()` com:
  - `check_hostname = True`
  - `verify_mode = ssl.CERT_REQUIRED`
* Não há fallback silencioso para certificados inválidos nem uso de `CERT_NONE`. Imagens ou streams HTTPS com certificados inválidos falham de forma segura exibindo o placeholder visual correspondente.

### 2.2. Limites Máximos de Download
| Tipo de Conteúdo | Limite Máximo | Módulo Responsável |
|---|:---:|---|
| Imagens (Logos e Posters) | **10 MB** | `src/image_loader.py` |
| Playlists M3U / M3U8 | **25 MB** | `src/player_core.py` |
| Guia EPG Compactado (GZIP) | **50 MB** | `src/epg_core.py` |
| Guia EPG Descompactado (XML) | **250 MB** | `src/epg_core.py` (`safe_decompress_gzip`) |
| Respostas JSON de API (Xtream, Stalker, TMDB) | **10 MB** | `src/network_security.py` |

### 2.3. Validação de Esquemas e Redirecionamentos
* Apenas esquemas `http` e `https` são permitidos. Esquemas como `file:`, `ftp:`, `data:` e `javascript:` são bloqueados antes de qualquer chamada de rede.
* O `SafeRedirectHandler` limita a 5 o número máximo de saltos de redirecionamento, impede transição para esquemas proibidos e remove cabeçalhos sensíveis (`Authorization`, `Cookie`, `X-Auth-Token`) caso o domínio de destino mude.

---

## 3. Tratamento de Credenciais e Sanitização (`url_security.py`)

A sanitização de URLs é centralizada no módulo [`src/url_security.py`](file:///c:/projetos/iptv/src/url_security.py).

### 3.1. Como Funciona a Função `redact_url()`
A função `redact_url(url)` analisa e ofusca credenciais em duas frentes:

1. **Parâmetros de Consulta (Query String)**:
   Substitui o valor por `"REDACTED"` para qualquer chave presente no conjunto `SENSITIVE_QUERY_KEYS`:
   ```python
   SENSITIVE_QUERY_KEYS = {"username", "password", "user", "pass", "token", "api_key"}
   ```
   *Exemplo*: `https://server.com/get.php?username=joao&password=123`  
   *Resultado*: `https://server.com/get.php?username=REDACTED&password=REDACTED`

2. **Caminhos Posicionais Xtream**:
   Identifica prefixos de streaming e ofusca os dois segmentos seguintes (usuário e senha):
   ```python
   SENSITIVE_XTREAM_PATH_PREFIXES = {"live", "movie", "series", "timeshift"}
   ```
   *Exemplo*: `https://server.com/live/joao/123456/789.ts`  
   *Resultado*: `https://server.com/live/REDACTED/REDACTED/789.ts`

### 3.2. Onde a Sanitização é Aplicada
- **Salvamento de Catálogo em Disco (`src/catalog_cache.py`)**: As chaves `url` e `direct_source` são compulsoriamente ofuscadas via `_redact_urls()` antes de qualquer escrita no disco em `%LOCALAPPDATA%\TV2All\cache\catalogs\`.
- **Lista de Favoritos (`src/source_store.py`)**: As URLs de canais favoritos são convertidas com `redact_url()` antes de serem gravadas em `player_sources.json`.
- **Exceções e Logs de Rede (`src/network_security.py`, `src/checker/report.py`)**: Mensagens de erro e relatórios formatam URLs com `redact_url()`.

---

## 4. Política de Autenticação e Cofre de Credenciais

1. **Separação de Privilégios no Sistema de Arquivos (`app_paths.py`)**:
   - Binários estáticos e bibliotecas nativas de decodificação (`runtime/libmpv-2.dll`, assets) permanecem no diretório de instalação como somente-leitura.
   - Nenhum dado mutável é gravado no diretório da aplicação. Todos os caches, dados e estados residem em `%LOCALAPPDATA%\TV2All\`.
2. **Ciclo de Vida de Senhas Xtream**:
   - As senhas informadas no cadastro de fontes **nunca são gravadas em texto plano** nem salvas em arquivos JSON (`player_sources.json`), backups, logs ou caches.
   - **Padrão em Memória Volátil**: Por padrão, a senha reside estritamente em memória volátil. Ao fechar a aplicação, a senha é purgada da memória.
   - **Cofre Seguro Opcional (Windows Credential Manager)**:
     - O usuário pode optar por marcar *"Lembrar senha neste dispositivo"*.
     - Quando ativado, a credencial é armazenada pelo cofre nativo do Windows (*Windows Credential Manager* via `advapi32.dll` com target `TV2All/Xtream/<profile_id>`).
     - **Isolamento de Backup**: A exportação de backup não contém senhas nem dados de cofre; ao importar backup em outro dispositivo, o `remember_password` é revertido para `False` e novo `profile_id` é gerado, exigindo reautenticação explícita.
     - **Fallback**: Em falhas de cofre ou exclusão externa, solicita a senha através do diálogo de reautenticação sob demanda.

---

## 5. Checklist de Segurança para Novos Módulos

Qualquer novo módulo que persista dados em disco, gere logs ou manipule rede deve seguir a seguinte checklist:

- [ ] **Utilizar TLS Estrito**: Validar certificados e hostnames (`verify_mode = ssl.CERT_REQUIRED`, `check_hostname = True`).
- [ ] **Impor Limites de Download**: Usar `fetch_bytes`, `fetch_text` ou `fetch_json` com limites definidos em `network_security.py`.
- [ ] **Gravação Atômica em Cache**: Gravar arquivos temporários com sufixo `.tmp` e promover via `replace` para evitar arquivos corrompidos.
- [ ] **Não persistir senhas em texto puro**: Senhas residem apenas em memória volátil ou no cofre nativo do Windows.
- [ ] **Ofuscar URLs antes da escrita em disco ou log**: Chamar `redact_url(url)`.
- [ ] **Proteger PINs com Hash Criptográfico**: Utilizar PBKDF2 com salt aleatório (mínimo 200.000 iterações).
- [ ] **Bloquear destinos privados e HTTP inseguro na CLI**: Conforme flags `--allow-insecure-http` e `--allow-private-addresses`.

---

## 6. Política de `.gitignore`

O arquivo [`.gitignore`](file:///c:/projetos/iptv/.gitignore) garante que nenhum dado confidencial ou arquivo de estado de execução seja comitado acidentalmente:

| Padrão | Finalidade |
|---|---|
| `.env` | Credenciais locais de ambiente para a CLI |
| `.venv/` | Ambiente virtual local |
| `data/cache/` | Caches locais de catálogo e imagens |
| `data/iptv_host_state.json` | Estado de histórico de falhas e quarentena de hosts |
| `data/player_sources.json` | Configurações locais de fontes do usuário |
| `runtime/` | Binários nativos da libmpv |
| `reports/iptv_summary_*.csv` | Resumos exportados da CLI |
| `reports/iptv_attempts_*.log` | Logs detalhados de execução da CLI |
| `reports/iptv_report_*.md` | Relatórios finais gerados pela CLI |

---

## 7. Como Reportar Vulnerabilidades

Caso identifique qualquer vulnerabilidade de segurança, comportamento de vazamento de credenciais ou falha de isolamento no projeto:

1. **Não abra uma issue pública** no GitHub.
2. Envie os detalhes técnicos da vulnerabilidade diretamente para a equipe de desenvolvimento através do canal de suporte oficial em [tv2all.com.br](https://tv2all.com.br).
3. Inclua passos reproduzíveis, versão do sistema operacional e trechos de código relevantes.
