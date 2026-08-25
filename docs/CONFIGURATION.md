# TV2All — Guia de Configuração e Operação

Este documento é a **fonte única de verdade** sobre todas as configurações, variáveis de ambiente, schemas de arquivos de dados locais, opções da tela de preferências da interface gráfica e parâmetros da linha de comando do verificador de conectividade.

---

## 1. Variáveis de Ambiente e Arquivos de Configuração

### 1.1. Arquivo `.env` (Raiz do Projeto)
Utilizado pelo verificador de conectividade CLI (`check_iptv_service.py`) quando executado com autenticação:

| Variável | Tipo | Descrição |
|---|---|---|
| `IPTV_USERNAME` | `str` | Usuário Xtream padrão para testes no endpoint `/get.php` |
| `IPTV_PASSWORD` | `str` | Senha Xtream padrão para testes no endpoint `/get.php` |

### 1.2. Arquivo `player_sources.json` (`%LOCALAPPDATA%\TV2All\player_sources.json`)
Armazena a persistência local da aplicação gráfica do player no perfil do usuário:

```json
{
  "profiles": [
    {
      "profile_id": "a3b4c5d6-e7f8-4a1b-9c2d-3e4f5a6b7c8d",
      "name": "Minha Assinatura Xtream",
      "source_type": "xtream",
      "source": "http://servidor.exemplo:8080",
      "username": "usuario_demo",
      "has_password": true,
      "remember_password": true,
      "epg_url": null,
      "enabled": true
    }
  ],
  "favorites": [
    "http://servidor.exemplo:8080/live/REDACTED/REDACTED/101.ts"
  ],
  "settings": {
    "parental_pin_hash": "a1b2c3d4...:e5f6g7h8...",
    "dns_mode": "cloudflare",
    "dns_servers": ["1.1.1.1", "1.0.0.1"],
    "disclaimer_accepted": true
  }
}
```

* **`profiles`**: Lista de perfis de fontes configurados (M3U, Xtream ou Stalker).
  - `profile_id`: UUID único e não sensível usado para vincular o perfil ao cofre nativo do Windows.
  - `remember_password`: Flag booleana indicando se o usuário optou por guardar a senha no *Windows Credential Manager* (`TV2All/Xtream/<profile_id>`).
* **`favorites`**: Conjunto de URLs de canais favoritados (com credenciais ofuscadas por segurança via `redact_url`).
* **`settings`**:
  - `parental_pin_hash`: Hash criptográfico PBKDF2-HMAC-SHA256 do PIN parental no formato `salt_hex:digest_hex`.
  - `dns_mode`: Modo de resolução de nomes (`cloudflare`, `google`, `quad9`, `custom`, `system`).
  - `dns_servers`: Lista de IPs de servidores DNS personalizados ativos.
  - `disclaimer_accepted`: Booleano indicando se o usuário já aceitou o Termo de Responsabilidade Legal.

### 1.3. Arquivo `iptv_hosts.list`
Lista de hosts e URLs de servidores IPTV a serem auditados pela CLI (uma entrada por linha). Linhas iniciadas com `#` são tratadas como comentários.

### 1.4. Arquivo `iptv_host_state.json` (`%LOCALAPPDATA%\TV2All\iptv_host_state.json`)
Mantém o histórico de falhas por data e o estado de quarentena de cada endpoint verificado pela CLI.

---

## 2. Interface de Configurações do Player Pro (PySide6)

A tela de Configurações do TV2All é organizada em três sub-abas temáticas:

### 2.1. Sub-aba 1: Fontes
* **Cadastro de Fonte / Playlist**:
  - `Nome da Fonte`: Rótulo identificador do perfil (ex: *Minha Assinatura Principal*).
  - `Tipo de Protocolo`: `M3U / M3U8 URL ou Arquivo`, `Xtream Codes API` ou `Stalker Portal / MAC`.
  - `URL / Servidor`: Endereço base do serviço.
  - `Usuário / MAC`: Identificador da conta ou MAC STB.
  - `Senha`: Senha da conta (campo com máscara de proteção).
  - `Lembrar senha neste dispositivo`: Checkbox para persistência segura no cofre nativo do Windows.
* **Fontes Salvas**: Tabela com ações para `Carregar`, `✏️ Editar` e `Excluir`.

### 2.2. Sub-aba 2: Rede e Reprodução
* **DNS Personalizado**:
  - `Servidor DNS`: Seletor de resolvedores explícitos:
    - `🚀 Cloudflare DNS` (`1.1.1.1` / `1.0.0.1` - Padrão).
    - `🌐 Google Public DNS` (`8.8.8.8` / `8.8.4.4`).
    - `🛡️ Quad9 DNS` (`9.9.9.9` / `149.112.112.112`).
    - `⚙️ DNS Personalizado`: Permite inserir IPs customizados separados por vírgula.
    - `💻 Padrão do Sistema Operacional`: Utiliza o DNS nativo do sistema.
  - `Botão "⚡ Aplicar DNS Agora"`: Salva e define os servidores ativos para consultas do player.
* **Streaming e Reprodução**:
  - `Aceleração de Hardware`: Opções do decodificador libmpv (`auto-safe`, `d3d11va`, `nvdec`, ou `no`).
  - `Buffer de Rede (Segundos)`: Tempo de pré-carregamento de cache (2 a 60 segundos, padrão 10s).
  - `User-Agent HTTP`: Cabeçalho de identificação repassado nas conexões de streaming e APIs.

### 2.3. Sub-aba 3: Segurança e Backup
* **Controle Parental**:
  - `PIN Parental`: Campo com máscara para cadastrar novo PIN de 4 dígitos (armazenado via hash PBKDF2).
* **Backup**:
  - `📤 Exportar Backup de Configurações`: Salva um snapshot estruturado em JSON com perfis, favoritos e settings (sem senhas).
  - `📥 Importar Backup`: Restaura as configurações a partir de um arquivo JSON (gera novos IDs e define `remember_password: false`).

---

## 3. Parâmetros e Flags da CLI do Verificador (`checker/check_iptv_service.py`)

Referência completa dos argumentos aceitos pelo verificador de conectividade (`checker/checker/cli.py`):

| Flag / Parâmetro | Tipo | Padrão | Descrição |
|---|---|---|---|
| `hosts` | Posicional | `[]` | Lista de hosts, domínios ou URLs informados diretamente na chamada |
| `--hosts-file` | `str` | `None` | Caminho para arquivo de texto com um host/URL por linha |
| `--username` | `str` | `None` | Nome de usuário Xtream para testes no `get.php` (usado com `--with-credentials`) |
| `--password` | `str` | `None` | Senha Xtream para testes no `get.php` (usado com `--with-credentials`) |
| `--with-credentials` | `flag` | `False` | Habilita o envio de credenciais (vindas de `.env` ou CLI) |
| `--no-credentials` | `flag` | `True` | Bloqueia o envio de credenciais (política padrão de auditoria anônima) |
| `--allow-insecure-http` | `flag` | `False` | Permite envio de credenciais sobre HTTP inseguro sem TLS |
| `--allow-private-addresses`| `flag` | `False` | Permite testes contra IPs locais/privados (proteção anti-SSRF) |
| `--service-port` | `int` | `8880` | Porta TCP do serviço principal `get.php` |
| `--portal-port` | `int` (repetível) | `[80, 443]` | Portas a serem testadas para o portal `/c/` |
| `--skip-portal` | `flag` | `False` | Pula testes do portal `/c/` para acelerar varredura de listas grandes |
| `--scheme` | `str` (repetível) | `['http', 'https']` | Esquemas a testar (`http` e/ou `https`) |
| `--playlist-path` | `str` | `"/get.php"` | Caminho do endpoint da playlist de canais |
| `--portal-path` | `str` | `"/c/"` | Caminho do endpoint do portal Stalker/Ministra |
| `--check-epg` | `flag` | `False` | Habilita verificação do endpoint `xmltv.php` |
| `--check-api` | `flag` | `False` | Habilita verificação do endpoint `player_api.php` |
| `--timeout` | `float` | `12.0` | Tempo limite em segundos por tentativa |
| `--retries` | `int` | `3` | Número de tentativas por teste |
| `--dns-server` | `str` (repetível) | `None` (DNS do SO) | IP do servidor DNS para resolução direta (pode ser repetido) |
| `--verbose` | `flag` | `False` | Exibe saída detalhada em tempo real para DNS, TCP e HTTP |
| `--json` | `flag` | `False` | Emite resultado estruturado em JSON para integração com pipelines |

---

## 4. Exemplos Práticos de Operação da CLI

```powershell
# 1. Auditoria rápida e anônima sem credenciais
python checker/check_iptv_service.py --hosts-file checker/data/iptv_hosts.list --no-credentials --skip-portal --timeout 3 --retries 1 --verbose

# 2. Verificação completa com HTTPS, EPG, API e DNS Cloudflare/Google
python checker/check_iptv_service.py --hosts-file checker/data/iptv_hosts.list --no-credentials --dns-server 1.1.1.1 --dns-server 8.8.8.8 --check-epg --check-api --verbose

# 3. Exportação estruturada em JSON para automação
python checker/check_iptv_service.py --hosts-file checker/data/iptv_hosts.list --no-credentials --json
```
