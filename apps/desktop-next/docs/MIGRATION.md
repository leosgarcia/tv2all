# Migração para desktop-next

## Motivação

O TV2All legado em `src/iptv_player.py` usa PySide6/Qt Widgets. A base funcional é ampla, mas a camada visual chegou a um teto claro: a UI ainda parece uma aplicação Qt tematizada, não um produto desktop moderno com acabamento comparável a players comerciais.

A migração para `desktop-next/` existe para reconstruir a apresentação em uma stack web desktop, com sidebar fixa, titlebar customizada, design system próprio, motion curto e componentes reutilizáveis. O objetivo não é trocar cores do Qt; é separar a experiência visual da camada de negócio e permitir evolução de interface com React, TypeScript, Tailwind CSS e Framer Motion.

## Decisão de Arquitetura

A decisão crítica foi manter o vídeo fora do `<video>` HTML5. O protótipo anterior confirmou que o WebView2/Chromium não é uma base confiável para os streams reais do projeto:

- `<video>` HTML5 nativo não cobre de forma adequada MPEG-TS e HLS direto no WebView.
- HLS via JavaScript introduz latência incompatível com TV ao vivo.
- Remux com FFmpeg aumenta o tempo de zapping e reduz suporte a recursos que o TV2All precisa preservar, como AC3/EAC3 e legendas DVB.

Por isso, a arquitetura nova mantém o motor de reprodução em libmpv. A diferença é a integração: o legado usa libmpv via `ctypes` em Python/Qt; o `desktop-next` usa libmpv no processo Tauri/Rust, com uma child window Win32 nativa posicionada na área reservada pela UI React.

Há dois fluxos separados:

- Dados: UI React chama a API HTTP local em `127.0.0.1:8765`; FastAPI reaproveita os módulos Python de núcleo para perfis, catálogo, EPG, favoritos, backup e credenciais.
- Vídeo: UI React chama comandos Tauri via `invoke`; Rust controla libmpv diretamente e passa o `loadfile` para o player nativo.

## Cronologia Real

1. A migração começou por modernização visual: sair de Qt Widgets para uma shell Tauri com UI React.
2. A validação técnica descartou `<video>` e confirmou que libmpv nativo continuaria sendo obrigatório.
3. O POC documentado em `apps/desktop-next/docs/native-player-poc.md` definiu o modelo de overlay: child window Win32, `wid` do mpv e sincronização por `ResizeObserver`.
4. A primeira entrega de produto criou a base do app real: shell Tauri, design system, API FastAPI e tela TV Ao Vivo com categorias, busca, favoritos, lista de canais e comandos de player.
5. Em seguida foram implementados comportamentos ao redor da TV Ao Vivo, como watchdog simulado, zapping numérico, OSD, controle parental e reautenticação.
6. O ponto crítico descoberto depois foi que isso não provava reprodução real na aplicação principal. O POC tocava vídeo, mas o app de produto ainda tinha falhas na cadeia real: Configurações era placeholder, o WebView não acessava a API por CORS, o frontend não esperava o backend subir e o Rust procurava `libmpv-2.dll` em caminho incorreto no build empacotado.
7. Em 2026-08-22 essa cadeia foi corrigida até o ponto em que o app real carrega a fonte salva, lista canais e chama `player_play` no Rust ao clicar canal. A validação visual final com a fonte salva não exibiu imagem porque o mpv recebeu erro DNS do host do stream. Portanto, a reprodução real na tela principal ainda precisa ser validada com uma fonte/URL resolvível nesta máquina.
8. Em 2026-08-25 a reprodução real foi validada no app principal em TV Ao Vivo e em Filmes/VOD com fonte real. O fluxo de Filmes/Séries passou a montar primeiro a área de player e só depois chamar `player_play`, evitando travamento por geometria nativa ainda inexistente.
9. Na mesma rodada, o projeto estabeleceu o padrão atual de player: TV Ao Vivo, Filmes e Séries compartilham `useNativePlayerViewport`, atalhos, fullscreen e OSD. Como a child window do libmpv fica acima da WebView no Windows, o OSD fullscreen usa inset temporário no retângulo do vídeo enquanto está visível; ao recolher, o vídeo volta para tela inteira.
10. Também foi corrigido o ciclo de vida de navegação entre seções. Antes de trocar aba, o app para o player nativo e o Rust impede eventos atrasados do mpv de reexibirem o HWND. Isso eliminou a tela preta que ficava sobre Filmes/Séries/TV Ao Vivo após navegação.

## O Que Não Muda

Os módulos Python de núcleo continuam sendo a base de negócio e dados:

- `xtream_client.py`
- `stalker_client.py`
- `player_core.py`
- `epg_core.py`
- `catchup_core.py`
- `vod_core.py`
- `tmdb_client.py`
- `catalog_loader.py`
- `source_core.py`
- `source_store.py`
- `backup_manager.py`
- `custom_dns.py`
- `credential_store.py`
- `parental_manager.py`
- `url_security.py`
- `iptv_urls.py`
- `checker/`

Esses módulos são consumidos pelo backend local em `apps/desktop-next/backend/tv2all_api.py`; eles não foram reescritos em Rust.

## O Que Muda

- A camada `src/ui/` do legado será substituída por React/TypeScript.
- `src/iptv_player.py` deixa de ser a janela principal na nova versão; a janela principal passa a ser Tauri.
- A integração de player deixa de depender do `src/mpv_player.py` em Python/ctypes para a nova UI.
- A orquestração de reprodução necessária ao shell novo fica no lado Rust/Tauri, chamando libmpv via FFI nativa.

## Status Atual Real

Funciona hoje no `desktop-next/`, confirmado contra o código:

- Projeto Tauri + React + TypeScript + Tailwind configurado.
- Shell com sidebar, titlebar frameless e tela TV Ao Vivo.
- Backend local FastAPI em `127.0.0.1:8765`.
- CORS habilitado para o WebView/Tauri.
- API de perfis, catálogo, favoritos, settings, PIN, reautenticação, EPG rápido, séries, catch-up e backup.
- Formulário mínimo em Configurações para criar fonte M3U/Xtream/Stalker e carregar catálogo.
- Catálogo real carregado a partir de fonte Xtream salva.
- Lista de canais, categorias, busca, favoritos e EPG atual sob demanda para canais visíveis.
- Clique em canal chama `player_play` no Rust, que executa `mpv_command(loadfile, url)`.
- `runtime/libmpv-2.dll` é resolvido pelo caminho correto do repositório quando presente.
- Reprodução real validada no app principal para TV Ao Vivo e Filmes/VOD.
- Filmes e Séries usam player nativo dedicado, mas com a mesma base operacional da TV Ao Vivo: `useNativePlayerViewport`, atalhos, fullscreen, OSD auto-hide e comandos Tauri comuns.
- Trocas de seção executam parada centralizada do player nativo antes de desmontar/montar telas.
- `NativePlayer` bloqueia reexibição tardia do HWND depois de `player_stop`, evitando tela preta sobre outras seções.
- Titlebar frameless usa `startDragging()` explícito, permitindo mover a janela entre monitores.

Não está validado como concluído:

- Métrica real de zapping até primeiro frame. A medição atual mede retorno do comando `loadfile`, não evento de primeiro frame.
- Watchdog por eventos reais do libmpv. A política está portada, mas a fonte de detecção ainda é simplificada/simulável.
- Multiview com múltiplas instâncias libmpv sob WebView.
- Paridade completa de Grade EPG/Catch-up, Configurações avançadas e Multiview ainda depende de validação manual final.

## Padrão Atual de Implementação

Este é o padrão de projeto aceito para novas telas com player:

- Não criar lógica própria de fullscreen/resize por tela. Usar `useNativePlayerViewport`.
- Não depender de controles HTML sobrepostos diretamente à child window nativa do libmpv. Em fullscreen, se o OSD precisar ficar visível/clicável, usar inset temporário no retângulo do vídeo.
- Antes de trocar de seção, parar o player nativo e sair de fullscreen.
- Qualquer tela que monte player deve limpar `player_stop` no unmount.
- Atalhos e comandos visuais devem ser consistentes entre TV Ao Vivo, Filmes e Séries.
- Mudanças em `native_player.rs` precisam preservar a regra `video_visible_allowed`: eventos atrasados do mpv não podem reabrir o overlay depois de stop/navegação.

## Regra de Convivência

O app Qt legado continua sendo a versão estável/de produção até o `desktop-next` atingir paridade funcional completa e ser validado por uso real. Build passando, testes automatizados passando ou UI implementada não substituem validação manual com streams reais.
