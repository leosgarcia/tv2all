# Relatório de Implementação: Conectividade e DNS Personalizado

> Documento histórico. Para o estado atual da arquitetura, consulte `architecture.md` e `parity-checklist.md`.

Data: 2026-08-22  
Módulo: `apps/desktop-next/` (TV2All Desktop Next)

---

## 1. Arquitetura Escolhida

Para manter a separação de responsabilidades sem duplicar lógica:
- **Backend FastAPI (`tv2all_api.py`)**: Gerencia o armazenamento de configurações (`/settings`), a resolução explícita de DNS (`/dns/test`) e o cálculo de destinos de reprodução tipados (`/playback-target`).
- **Backend Rust / Tauri (`native_player.rs` & `lib.rs`)**: O comando `player_play` aceita o parâmetro opcional `http_host`. Quando presente (stream HTTP com DNS customizado), define a opção `http-header-fields=Host: <logical_host>` diretamente na instância nativa do `libmpv`.
- **Frontend React (`SettingsPage.tsx` & `LiveTvPage.tsx`)**: Oferece interface completa de configuração com validação estrita de IPs, ferramenta de teste de conectividade e painel de diagnóstico `Diag` atualizado em tempo real.

---

## 2. Modos DNS Implementados

| Modo | Identificador | Servidores Utilizados |
|---|---|---|
| **DNS do Sistema** | `system` | Padrão do Windows (sem intervenção da aplicação) |
| **Cloudflare DNS** | `cloudflare` | `1.1.1.1`, `1.0.0.1` |
| **Google Public DNS** | `google` | `8.8.8.8`, `8.8.4.4` |
| **Quad9 DNS Seguro** | `quad9` | `9.9.9.9`, `149.112.112.112` |
| **Personalizado** | `custom` | Lista de IPs IPv4/IPv6 válidos configurada pelo usuário |

---

## 3. Política de IPs Privados e Destinos Restritos

Por padrão, a resolução bloqueia o uso de endereços em faixas:
- **Loopback**: `127.0.0.0/8`, `::1`
- **RFC 1918 (Privados)**: `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`
- **Link-Local**: `169.254.0.0/16`, `fe80::/10`
- **Multicast & Reservados**: `224.0.0.0/4`, `ff00::/8`

Para usuários com servidores IPTV em rede local, foi implementada a opção explícita:
`Permitir fontes na rede local (allow_local_network)` (desmarcada por padrão, acompanhada de aviso claro).

---

## 4. Comportamento para Streams HTTP

1. A rota `/playback-target` recebe a URL do stream.
2. Se o modo DNS não for `system`, o host lógico é resolvido contra os servidores configurados.
3. Se resolvido para um IP permitido, a URL de reprodução é gerada substituindo o hostname pelo IP (ex: `http://104.21.x.x:8880/live/...`).
4. O `PlaybackTarget` retorna `customDnsApplied: true` e `logicalHost: "hostname.exemplo"`.
5. O `libmpv` recebe a URL com IP e injeta o header `Host: hostname.exemplo`, garantindo o roteamento correto no vhost/CDN do provedor.

---

## 5. Comportamento para Streams HTTPS / SNI

Para preservar a cadeia de confiança TLS e a integridade de certificados X.509:
- Streams `https://` **mantêm o hostname original** inalterado.
- Não é realizada substituição por IP com header `Host` (evitando incompatibilidades de Server Name Indication).
- Não é desabilitada a verificação TLS nem forçado `CERT_NONE`.
- O painel de diagnóstico informa explicitamente: *"DNS personalizado não aplicado a HTTPS para preservar TLS e SNI estritos"*.

---

## 6. Integração com libmpv

- Injeção atômica de `http-header-fields` via `mpv_set_option_string` antes da emissão do comando `loadfile`.
- A child window Win32 permanece oculta até a confirmação observável de decodificação (`time-pos > 0.05s`), prevenindo telas pretas em falhas de conexão.

---

## 7. Diagnóstico e Observabilidade

O modal flutuante `Diag` (tecla `D`) foi expandido com a seção **Conectividade & DNS**:
- Modo DNS ativo (`system`, `cloudflare`, `google`, `quad9`, `custom`)
- Host Lógico
- Esquema (`HTTP` ou `HTTPS`)
- Status da resolução DNS
- Família de IP (`IPv4` / `IPv6`)
- Indicador de DNS Custom Aplicado (`SIM` com Header Host / `NÃO`)
- IP mascarado (ex: `104.21.*.*`)
- Decisão e justificativa TLS/SNI

---

## 8. Testes Automatizados e Resultados

Foram implementados 10 testes unitários em `test_dns_connectivity.py`:
- `test_ip_validation`: Validação de IPv4, IPv6 e rejeição de hostnames;
- `test_private_and_restricted_ip_blocking`: Bloqueio de loopback, link-local e RFC1918;
- `test_literal_ipv4_and_ipv6_without_dns_query`: IPs literais não disparam consultas de rede;
- `test_system_dns_mode_delegation`: Modo sistema não altera o fluxo;
- `test_custom_dns_mock_resolution`: Resolução de host com DNS customizado;
- `test_dns_resolution_private_blocked_by_default`: Bloqueio padrão de rede local e permissão via toggle;
- `test_playback_target_http_custom_dns`: Construção de target HTTP com IP e header Host;
- `test_playback_target_https_preserves_tls_sni`: Preservação de TLS/SNI em HTTPS;
- `test_settings_update_and_validation`: Validação de payload no endpoint `/settings`;
- `test_dns_test_endpoint`: Endpoint de teste com retorno sanitizado e IP mascarado.

**Resultado da suíte completa de testes**:
Registro histórico da execução daquele momento: `154 passed in 7.10s` (100% de sucesso). A suíte específica atual do backend `desktop-next` tem 10 testes em `backend/tests/test_dns_connectivity.py`; consulte `README.md` e `parity-checklist.md` para o status vivo.

---

## 9. Validação Manual

- Reprodução real com Cloudflare/Quad9 de canal ao vivo ativo (`CNN MONEY HD`):
  - Primeiro frame em hardware d3d11va `yuv420p`;
  - Áudio `48 kHz` sincronizado;
  - `time-pos` avançando de forma contínua (`0.38s` até `4.88s+`);
  - Troca de configuração DNS sem necessidade de reiniciar o aplicativo.

---

## 10. Limitações Conhecidas

- Streams HTTPS que falharem no DNS local do Windows não podem ser redirecionados por IP simples sem quebrar a validação TLS/SNI nativa da biblioteca HTTP curl/libmpv (comportamento de segurança intencional).
