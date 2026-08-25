# TV2All Player Pro (Legacy Qt)

Aplicação desktop profissional de IPTV em **Python 3.11 / PySide6 (Qt6)** com decodificação de vídeo acelerada por hardware via motor embutido **libmpv** (ctypes).

---

## 🚀 Como Executar

### 1. Pré-requisitos
- Python 3.11+
- Dependências instaladas (PySide6):

```bash
pip install -r requirements.txt
```

### 2. Iniciar o Player

A partir da raiz do repositório:
```bash
python apps/legacy-qt/src/iptv_player.py
```

Ou a partir deste diretório (`apps/legacy-qt/`):
```bash
python src/iptv_player.py
```

---

## 🧪 Executar Testes Automatizados

A partir da raiz do repositório:
```bash
pytest apps/legacy-qt/tests/ -v
```

---

## 📁 Estrutura de Pastas

```
apps/legacy-qt/
├── src/                         # Código-fonte da aplicação Qt
│   ├── services/                # Playback controller e serviços
│   ├── ui/                      # Páginas, diálogos e widgets PySide6
│   ├── iptv_player.py           # Ponto de entrada da aplicação
│   └── ...                      # Módulos do núcleo (mpv, cache, dns, epg, etc.)
├── tests/                       # Suíte de testes unitários e de integração
├── data/                        # Assets estáticos (logo) e playlists de demonstração
├── requirements.txt             # Dependências Python (PySide6)
└── README.md                    # Este documento
```
