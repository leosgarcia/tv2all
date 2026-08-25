# TV2All Local Data API

Serviço local para a versão Tauri. Ele expõe dados e metadados, nunca vídeo.

## Rodar

```powershell
cd C:\projetos\iptv\apps\desktop-next
python -m pip install -r backend/requirements.txt
python -m uvicorn tv2all_api:app --app-dir backend --host 127.0.0.1 --port 8765
```

Endpoints principais:

- `GET /health`
- `GET /profiles`
- `POST /profiles`
- `DELETE /profiles/{profile_id}`
- `POST /profiles/{profile_id}/reauth`
- `GET /settings`
- `PUT/PATCH /settings`
- `POST /parental/pin`
- `POST /parental/verify`
- `GET /favorites`
- `POST /favorites/toggle`
- `GET /catalog/{profile_id}`
- `GET /logo`
- `GET /logo/data`
- `GET /epg/{profile_id}/current/{stream_id}`
- `GET /series/{profile_id}/{series_id}`
- `POST /catchup/url`
- `POST /epg/{profile_id}/sync`
- `POST /backup/export`
- `POST /backup/import`
- `POST /dns/test`
- `POST /playback-target`
- `WS /events`

OpenAPI: `http://127.0.0.1:8765/docs`
