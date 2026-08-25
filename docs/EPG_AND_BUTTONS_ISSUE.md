# Diagnóstico e Especificação Técnica: Sincronização de EPG e Feedback de Botões OSD no TV2All

## 1. Contexto do Projeto
- **Aplicação**: TV2All (Player IPTV Desktop em Python 3.11 + PySide6 / Qt6 + libmpv).
- **Ambiente**: Windows 11.
- **Tipos de Fontes Suportadas**:
  - Xtream Codes API (`http://host:port/player_api.php?username=...&password=...`)
  - Playlists M3U / M3U8 (`http://...` ou arquivo local)
  - Portais Stalker Middleware

---

## 2. Problema 1: Guia de Programação (EPG) não é exibido nos canais

### Comportamento Observado
Na interface gráfica, ao selecionar e reproduzir qualquer canal (ex: `"TV BAND SP FHD¹ (BAND)"`, `"TV SPORTV FHD¹ (SPORTV)"`, `"TV SBT RIO FHD¹ (SBT)"`), o card do Guia de Programação (EPG) permanece estático exibindo:
- **Título**: `Agora: Programação ao vivo`
- **Descrição**: `Guia EPG não sincronizado para este canal.`

Em aplicativos de TV (ex: TiviMate, Smarters Pro, XCIPTV, OTT Navigator), a mesma lista/servidor Xtream exibe a grade de programação em tempo real normalmente.

### Arquitetura Atual do EPG no TV2All
1. **Modelos de Dados**:
   - `Channel` (`src/player_core.py`): possui `name`, `url`, `group`, `logo`, `epg_id`, `tvg_name`.
   - `EpgChannel` e `EpgProgram` (`src/epg_core.py`): armazenam `channel_id`, `title`, `start`, `stop`, `description`.
   - `EpgStore` (`src/epg_core.py`): indexa programas por `channel_id` e faz resolução via `get_current_program(channel_or_id, when)`.
2. **Fontes de Dados de EPG**:
   - **Método Global (XMLTV)**: Download de `/xmltv.php?username=...&password=...` via `fetch_and_parse_epg` e parsing via `parse_xmltv`.
   - **Método Pontual Xtream Codes (API em tempo real)**: `XtreamClient.get_short_epg(stream_id)` e `XtreamClient.get_simple_data_table(stream_id)`.
3. **Fluxo de Disparo na UI (`src/iptv_player.py`)**:
   - Ao trocar de canal (`_on_channel_item_changed` ou `_play_stream`), chama `_update_quick_epg(channel)`.
   - Se o canal não tiver programas no `EpgStore`, tenta disparar assincronamente via `BackgroundTask` a consulta `get_short_epg` no Xtream.

### Hipóteses / Pontos a Investigar
1. **Extração do `stream_id`**:
   - A URL do canal Xtream tem o formato `http://server:port/live/user/pass/<stream_id>.ts`.
   - Verificar se `stream_id` está sendo extraído corretamente e se o servidor Xtream exige `stream_id` numérico ou string.
2. **Estrutura de Resposta da API Xtream**:
   - Algumas APIs Xtream retornam JSON com chaves `epg_listings`, outras retornam lista direta de objetos ou dicionário associativo indexado por ID de evento.
   - Verificar se o payload retornado pela API do servidor bate exatamente com o esperado em `parse_xtream_epg_response`.
3. **Fuso Horário e Comparação de Horas (`when`)**:
   - Verificar se `EpgProgram.start` e `EpgProgram.stop` estão em horário UTC ou local do sistema, e se a consulta `datetime.now()` casa com o intervalo dos programas retornados.
4. **Ciclo de Vida de Credenciais e Perfil Ativo**:
   - Verificar se `self.active_profile.password` está preenchido no momento da requisição remota quando o catálogo é carregado do cache em disco.

---

## 3. Problema 2: Estado e Feedback Visual dos Botões da Barra OSD

### Comportamento Observado
1. **Botão Mute (`self.btn_mute`)**:
   - Ao clicar para mutar, o áudio é silenciado pela `libmpv`, mas o botão não dá retorno visual claro de que está no estado "Mutado".
2. **Botão Pause / Play (`self.btn_pause`)**:
   - A transição visual entre os estados reproduzindo (`⏸`) e pausado (`▶`) precisa de indicação inequívoca de cor e ícone.
3. **Botão Favorito (`self.btn_fav_chan`)**:
   - Deve refletir imediatamente se o canal selecionado/reproduzindo pertence à lista de favoritos (`★` dourado ativo vs `☆` inativo).

### Arquivos Envolvidos
- `src/ui/pages/live_page.py`: Definição de layout, botões OSD (`osd_box`), `btn_mute`, `btn_pause`, `btn_fav_chan` e folhas de estilo CSS/QSS.
- `src/iptv_player.py`: Métodos de controle `_toggle_mute`, `_toggle_pause`, `_play_stream`, `_stop_playback`, `_toggle_current_favorite` e `_update_quick_epg`.
- `src/services/playback_controller.py`: Comunicação direta com a `libmpv` (`set_mute`, `set_volume`, `set_pause`, `play_channel`).
