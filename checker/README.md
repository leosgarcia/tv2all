# IPTV Diagnostic Checker (CLI)

Utilitário de linha de comando robusto e independente para validação de conectividade, resolução DNS, integridade TCP e conformidade de protocolos de servidores IPTV.

---

## 🚀 Como Executar

### 1. Pré-requisitos
- Python 3.11+
- Dependências instaladas (dnspython):

```bash
pip install -r requirements.txt
```

### 2. Comandos de Execução

#### Teste Rápido com Lista de Hosts:
A partir da raiz do repositório:
```bash
python checker/check_iptv_service.py --hosts-file checker/data/iptv_hosts.list
```

#### Teste de Host Específico com Formato JSON:
```bash
python checker/check_iptv_service.py http://servidor.exemplo:8080 --json
```

#### Teste com Verificação de EPG e API Xtream:
```bash
python checker/check_iptv_service.py --hosts-file checker/data/iptv_hosts.list --check-epg --check-api
```

---

## 🧪 Executar Testes Automatizados

A partir da raiz do repositório:
```bash
pytest checker/tests/ -v
```

---

## 📁 Estrutura de Pastas

```
checker/
├── checker/                     # Pacote modular do verificador (cli, network, report, state, models)
├── data/                        # Lista de hosts (iptv_hosts.list) e estado local
├── reports/                     # Diretório de saída dos relatórios (CSV, MD, LOG)
├── tests/                       # Testes automatizados do checker
├── check_iptv_service.py        # Ponto de entrada amigável
├── requirements.txt             # Dependências Python (dnspython)
└── README.md                    # Este documento
```
