# TV2All Local Data API

Serviço local para a versão Tauri. Ele expõe dados e metadados, nunca vídeo.

## Rodar

```powershell
cd desktop-next
python -m pip install -r backend/requirements.txt
python -m uvicorn backend.tv2all_api:app --host 127.0.0.1 --port 8765
```

Endpoints principais:

- `GET /health`
- `GET /profiles`
- `POST /profiles`
- `GET /catalog/{profile_id}`
- `GET /epg/{profile_id}/current/{stream_id}`
- `POST /epg/{profile_id}/sync`
- `WS /events`

OpenAPI: `http://127.0.0.1:8765/docs`
