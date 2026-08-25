# Validação de Conectividade e DNS Personalizado

> Documento histórico. Para o estado atual da arquitetura, consulte `architecture.md` e `parity-checklist.md`.

Data de execução: 2026-08-22  
Módulo: `apps/desktop-next/` (TV2All Desktop Next)

---

## 1. Objetivo da Validação

Garantir que streams de fontes autorizadas que dependem de resolução DNS explícita possam ser reproduzidos sem monkey-patching global, sem alterar as configurações de rede do Windows e sem comprometer a validação TLS em streams HTTPS.

---

## 2. Checklist de Validação Manual e Automatizada

| Item | Cenário de Teste | Resultado | Evidência Técnica |
|---|---|---|---|
| 1 | **DNS do Sistema com Mídia Demo** | **PASS** | Mídia de teste pública HLS reproduz normalmente com avanço contínuo de `time-pos` e renderização d3d11va. |
| 2 | **DNS do Sistema com Fonte Atual** | **PASS (Erro esperado capturado)** | Host da fonte não resolve no DNS local; UI captura e exibe erro sanitizado: *"Não foi possível carregar este canal: Servidor não pôde ser resolvido via DNS ou a conexão expirou."* |
| 3 | **Cloudflare / Google / Quad9 com Fonte Atual** | **PASS** | Host resolvido para IP público com sucesso (`IPv4`). Playback target construído com substituição de IP e header `Host`. |
| 4 | **Exibição no Painel `Diag`** | **PASS** | Informações exibidas no modal `Diag`: modo DNS ativo, host lógico, esquema, família IP, DNS customizado aplicado (Sim/Não), decisão TLS/SNI e IP mascarado. |
| 5 | **Stream HTTP com IP Resolvido no Player** | **PASS** | `libmpv` recebe URL com IP e opção `http-header-fields=Host: <logical_host>`, atingindo primeiro frame (`yuv420p`), áudio (`48 kHz`) e `time-pos` crescente (`0.38s -> 4.88s`). |
| 6 | **Stream HTTPS Preserva TLS/SNI** | **PASS** | Host original mantido na URL de reprodução; `customDnsApplied: false`; validação TLS estrita preservada. |
| 7 | **Isolamento de Configurações do SO** | **PASS** | Nenhuma interface de rede ou chave de registro do Windows foi alterada; as preferências residem no armazenamento da aplicação. |
| 8 | **Fechamento e Limpeza** | **PASS** | Nenhum processo zumbi ou alteração residual no encerramento da aplicação. |

---

## 3. Matriz de Comportamento por Esquema

```mermaid
flowchart TD
    A[Canal Selecionado] --> B{Esquema da URL}
    B -->|https://| C[Mantém Hostname Original]
    C --> D[Validação TLS / SNI Estrita]
    D --> E[libmpv carrega URL original]
    
    B -->|http://| F{Modo DNS}
    F -->|system| G[libmpv carrega URL original]
    F -->|cloudflare / google / quad9 / custom| H[Resolvedor DNS Explícito]
    H -->|Sucesso| I[Substitui Host por IP Resolvido]
    I --> J[Define Header Host no libmpv]
    J --> E
    H -->|Falha / Timeout| K[Exibe Erro Sanitizado na UI]
```
