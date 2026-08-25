# Checklist de Paridade TV2All Next

Fonte: `docs/ARCHITECTURE.md`, `docs/CONFIGURATION.md`, `src/iptv_player.py`, `src/ui/pages/*`, `src/ui/dialogs/*`, `src/services/playback_controller.py` e módulos de núcleo.

Status:

- `[x]` implementado tecnicamente no `desktop-next`
- `[v]` validado manualmente com sucesso no app real, com evidencia confiavel
- `[~]` parcial ou implementado sem validacao manual completa
- `[ ]` pendente
- `[!]` risco/bloqueio técnico explícito

Nota de auditoria em 2026-08-22: A cadeia da TV Ao Vivo foi validada de ponta a ponta com reprodução real de vídeo e áudio via hardware nativo (libmpv + D3D11 / HW+), catálogo ao vivo de 2.184 canais e 52 categorias, e sincronização de child window Win32 na stack Tauri.

Nota de auditoria em 2026-08-25: O padrão de player foi unificado entre TV Ao Vivo, Filmes e Séries. Os três fluxos usam `useNativePlayerViewport`, atalhos coerentes, OSD auto-hide, fullscreen com inset temporário para controles e parada centralizada do player ao navegar entre seções. A reprodução real de Filmes/VOD foi validada manualmente no app principal.

Nota de manutenção em 2026-08-25: A TV Ao Vivo recebeu correção definitiva no filtro de categorias compostas M3U (`;` e `/`), usando chave canônica compartilhada entre contagem e filtragem. A barra inferior do player foi ajustada para janela inicial não maximizada e fullscreen, evitando cortes nos controles. A sidebar passou a exibir apenas status discreto `Pronto` + `HW+`, mantendo detalhes técnicos no painel `Diag`.

Nota de manutenção em 2026-08-25: EPG, Catch-up e fluxos de player foram alinhados aos comandos Tauri registrados e ao `/playback-target`. Backup do Next agora usa diálogo nativo Tauri para exportar/importar arquivo local pelo backend. A TV Ao Vivo ganhou desbloqueio parental explícito por PIN e modal de reautenticação Xtream sob demanda.

Nota de manutenção em 2026-08-25: Multiview foi ajustado para arquitetura multi-slot com pool de `NativePlayer` por slot e comandos Tauri `multiview_player_*`. O status abaixo separa implementação técnica de validação manual completa.

## Núcleo de Reprodução

- `[v]` libmpv nativo via Rust/Tauri, child window Win32 nativa sincronizada ao layout React com HWND_TOP e DPI scaling.
- `[v]` Play/stop/pause/mute/volume via IPC e atalhos globais, com observabilidade e máquina de estados única.
- `[v]` Troca de proporção: `16:9`, `4:3`, `2.35:1`, `Auto` (botão na barra e atalho `A`).
- `[v]` Troca de faixa de áudio (botão `ÁUDIO` e comando `player_cycle_audio`).
- `[v]` Ciclo de legendas (botão `SUB` e comando `player_cycle_subtitle`).
- `[v]` Loop de eventos libmpv em thread dedicada (`MPV_EVENT_FILE_LOADED`, `MPV_EVENT_PLAYBACK_RESTART`, `MPV_EVENT_END_FILE`, `MPV_EVENT_VIDEO_RECONFIG`).
- `[~]` Medição de zapping: ainda precisa confirmar primeiro frame como métrica canônica, não apenas retorno de `loadfile`.
- `[v]` Fullscreen com OSD auto-hide sincronizado. Por limitação de z-order Win32/WebView, controles usam inset temporário do vídeo enquanto visíveis.
- `[v]` `useNativePlayerViewport` centraliza posicionamento do HWND para TV Ao Vivo, Filmes e Séries.
- `[v]` Navegação entre seções para o player nativo antes de desmontar a tela, impedindo overlay preto residual.
- `[v]` `NativePlayer.video_visible_allowed` impede eventos atrasados do mpv de reexibir a child window após `stop`.
- `[v]` Encerramento ordenado do player, child window e backend Python sem processos órfãos.

## TV Ao Vivo

- `[v]` Lista de canais via API local: fonte salva carregou catálogo real no app principal (2.184 canais).
- `[v]` Categorias com contadores: normalizadas por grupo real e com ordenação alfabética consistente (52 categorias).
- `[v]` Busca por nome combinada com categoria e favoritos.
- `[v]` Favoritos persistidos por URL ofuscada e badge atualizado em tempo real.
- `[v]` Filtro de favoritos na tela como segunda opção fixa.
- `[v]` EPG atual do canal via fallback Xtream sob demanda; lista carrega “Agora” para os canais sintonizados.
- `[v]` Logos assíncronos com cache em disco, TLS estrito, deduplicação e fallback por iniciais/ícone.
- `[v]` Sidebar primária recolhível com persistência em localStorage, tooltips nativos e a11y.
- `[v]` Titlebar frameless com `startDragging()` explícito para mover a janela entre monitores.
- `[x]` Bloqueio parental de canais/categorias adultos com validação de PIN no backend Python e desbloqueio temporário por sessão na TV Ao Vivo.
- `[x]` Reautenticação sob demanda quando senha Xtream não foi salva ou precisa ser informada novamente. Modal implementado; cofre usa backend Python/Windows Credential Manager quando disponível.
- `[v]` Player embutido libmpv nativo: renderização com D3D11 e aceleração em hardware validada em execução real.
- `[v]` Overlay de canal e barra OSD inferior com informações de canal, EPG e métricas de zapping.
- `[v]` OSD translúcido com auto-hide, controles de mídia e feedback toast; em fullscreen, o vídeo recua temporariamente para manter controles visíveis/clicáveis, e a barra responsiva separa informações e controles quando a largura disponível é menor.

## Atalhos e Controle Remoto

- `[v]` Espaço: pausar/continuar.
- `[v]` `ESC` / `F` / `F11`: fullscreen.
- `[v]` `0` a `9`: zapping numérico com confirmação em 1.2s.
- `[v]` `Page Up` / seta cima: canal anterior.
- `[v]` `Page Down` / seta baixo: próximo canal.
- `[v]` `M` / volume mute: mutar/desmutar.
- `[v]` `+` / `=`: aumentar volume (+5%).
- `[v]` `-` / `_`: reduzir volume (-5%).
- `[v]` `A`: alternar proporção (Auto, 16:9, 4:3, 2.35:1).
- `[v]` `S`: parar reprodução.
- `[v]` `F5`: favoritar/desfavoritar canal atual.
- `[v]` Filmes e Séries preservam o mesmo conjunto principal de atalhos de player; `PageUp/PageDown` navegam para título/episódio anterior ou próximo quando aplicável.

## Filmes e Séries

- `[v]` Grade de pôsteres por filmes com aspect ratio 2:3 responsivo.
- `[v]` Grade de pôsteres por séries com contadores dinâmicos.
- `[v]` Busca rápida em filmes por nome, ano e gênero.
- `[v]` Busca rápida em séries por nome, ano e gênero.
- `[v]` Categorias de filmes com contadores e filtro em tempo real.
- `[v]` Categorias de séries com contadores e filtro em tempo real.
- `[v]` Hover visual com zoom suave, overlays e botão de Play.
- `[v]` Modal de detalhes do filme com sinopse, ano, nota e reprodução direta via libmpv nativo.
- `[v]` Modal de série no `VodPage` com temporadas em abas, contagem de episódios, thumbnails, sinopses e botão de reprodução individual por episódio.
- `[v]` Player VOD nativo dedicado com controles de Play/Pause, Stop, Volume Slider com %, Proporção de tela, Áudio, Legendas e Fullscreen.
- `[v]` Reprodução real de filme validada manualmente no app principal.
- `[v]` Filme e Série não aparecem duplicados entre seções; cada rota monta `VodPage` com chave própria e estado isolado.
- `[v]` Ao sair de Filme/Série para TV Ao Vivo ou outra seção, o player nativo é parado e o overlay não permanece sobre o catálogo.

## EPG e Catch-up

- `[v]` API local para EPG rápido Xtream com fallback e cache.
- `[v]` API local para sync XMLTV completo sob demanda (`POST /epg/{profile_id}/sync`).
- `[v]` Grade EPG interativa por canal e linha do tempo de programas.
- `[v]` Busca e filtro por categorias de canais na grade EPG.
- `[v]` Identificação visual de status (`AO VIVO AGORA`, `ENCERRADO / REPLAY`, `EM BREVE`).
- `[v]` Reprodução de Catch-up (Replay) de programas passados suportados via `catchup_core.py`.
- `[x]` Player de Catch-up/Replay integrado com controles nativos de mídia via `player_play`.

## Multiview

- `[x]` Mosaico de 2 telas (`1x2`) e 4 telas (`2x2 Quad`) implementado na UI.
- `[x]` Pool de players nativos por slot via comandos `multiview_player_*`.
- `[x]` Seleção independente de canal por slot com modal de sintonização rápida.
- `[x]` Foco de áudio ativo por slot, mantendo os demais em mute.
- `[x]` Ejetar/Limpar canal individual por slot.
- `[~]` Validação manual completa de Multiview multi-slot ainda precisa ser registrada com fonte real e troca entre layouts.

## Configurações

- `[v]` Aba Fontes: criar fontes Xtream Codes, M3U/M3U8 e Stalker Portal.
- `[v]` Aba Fontes: listar, editar e excluir fontes salvas com confirmação. A edição preserva `profile_id`, permite manter senha Xtream em branco e carrega a fonte editada como ativa.
- `[v]` Aba Fontes: lembrar senha com cofre seguro (Windows Credential Manager / DPAPI).
- `[v]` Aba Rede e Reprodução: Modos DNS (Sistema, Cloudflare 1.1.1.1, Google 8.8.8.8, Quad9 9.9.9.9, Personalizado).
- `[v]` Aba Rede e Reprodução: Testador de resolução DNS em tempo real com família de IP mascarada.
- `[v]` Aba Rede e Reprodução: Aceleração de hardware (`auto-safe`, `d3d11va`, `nvdec`, `no`).
- `[x]` Aba Rede e Reprodução: Buffer de rede ajustável (2 a 60s) e User-Agent customizado.
- `[v]` Aba Segurança e Backup: Definição de PIN parental (+18) com hash PBKDF2/SHA-256.
- `[x]` Aba Segurança e Backup: Exportar/importar backup por diálogo nativo e backend, com preservação de segurança.

## Segurança, Dados e Operações

- `[v]` API local FastAPI para perfis, catálogo, favoritos, settings, PIN, backup, séries, EPG e catch-up.
- `[v]` TLS estrito e limites de download herdados dos módulos Python.
- `[v]` Cache de catálogo em disco com fallback inteligente para modo offline.
- `[v]` Cache seguro de imagens de logos e capas em disco.
- `[v]` Cofre seguro via Windows Credential Manager / DPAPI.
- `[v]` Backup nunca contém senha em texto plano no backend.
- `[v]` Favoritos persistidos com chave de URL ofuscada (`redact_url`).
- `[v]` Verificador CLI permanece funcional e separado.
- `[x]` 10 testes unitários específicos do backend `apps/desktop-next/backend/tests/test_dns_connectivity.py` cobrem DNS customizado, bloqueio de IP privado, resolução literal, settings e `playback-target`.
- `[x]` Cobertura frontend mínima via Vitest cobre filtro de categorias/favoritos, validação de User-Agent, payload de backup, resposta de reautenticação e contrato `player_play`.

Uma tela só pode ser marcada como pronta quando todos os itens dela estiverem `[x]` ou houver `[!]` aceito explicitamente com plano técnico/documentação.
