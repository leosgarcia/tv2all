# Phase Next Runtime Fixes Report

Data: 2026-08-25

## 1. Resumo

Esta fase corrigiu lacunas reais de runtime no `apps/desktop-next`: EPG e Multiview deixaram de usar o comando Tauri inexistente `player_load`; backup passou a exportar/importar pelo fluxo desktop com diálogo nativo e caminho de arquivo; TV Ao Vivo ganhou desbloqueio parental por PIN; catálogo Xtream com autenticação pendente agora abre modal de reautenticação; e User-Agent ficou exposto em Configurações e aplicado ao libmpv.

## 2. Arquivos Alterados

- `src/api.ts`
- `src/playback.ts`
- `src/channelFilters.ts`
- `src/settingsValidation.ts`
- `src/components/LiveTvPage.tsx`
- `src/components/EpgPage.tsx`
- `src/components/MultiviewPage.tsx`
- `src/components/VodPage.tsx`
- `src/components/SettingsPage.tsx`
- `backend/tv2all_api.py`
- `src-tauri/src/lib.rs`
- `src-tauri/src/native_player.rs`
- `src-tauri/Cargo.toml`
- `src-tauri/capabilities/default.json`
- `package.json`, `package-lock.json`
- testes `*.test.ts`
- documentação viva e `CHANGELOG.md`

## 3. Decisões Técnicas

- Backup usa a opção desktop preferida: diálogo Tauri para escolher arquivo e backend FastAPI responsável por ler/gravar `{ path }`.
- O frontend usa `src/playback.ts` para centralizar `getPlaybackTarget` + `player_play`.
- HTTPS preserva hostname original para TLS/SNI. HTTP com DNS customizado pode usar IP resolvido e header `Host`.
- O cache de catálogo do frontend agora diferencia `parental_unlocked` para não reaproveitar lista bloqueada em estado desbloqueado.
- User-Agent é validado no frontend e backend, retornado por `/playback-target` e passado ao mpv no `player_play`.

## 4. Antes/Depois

- Antes: EPG/Multiview chamavam `player_load`, comando não registrado no Rust. Depois: ambos usam `player_play`.
- Antes: exportação de backup chamava endpoint sem corpo e tentava baixar `{ ok: true }`. Depois: usuário escolhe destino e o backend grava o arquivo.
- Antes: importação existia na API client, mas não na UI. Depois: Configurações possui botão de importação com feedback.
- Antes: conteúdo adulto era filtrado no backend, mas a TV Ao Vivo não tinha fluxo claro. Depois: botão de desbloqueio, modal de PIN, desbloqueio por sessão e bloqueio manual.
- Antes: fonte Xtream sem senha salva podia falhar sem recuperação completa na UI. Depois: modal de reautenticação e recarga do catálogo.

## 5. Testes Executados

- `npm run build` em `apps/desktop-next`: passou.
- `npm run test:frontend` em `apps/desktop-next`: 4 arquivos, 9 testes passaram.
- `cargo check` em `apps/desktop-next/src-tauri`: passou.
- `python -m pytest -v`: 161 passed, 3 warnings.

## 6. Pendências Remanescentes

- Validação visual/runtime manual de EPG, Multiview, parental e reautenticação Xtream ainda precisa ser feita no app desktop real com fonte que exercite cada caso.
- Multiview segue com limitação técnica documentada: não há múltiplas child windows libmpv validadas; o foco de áudio usa o player nativo único.
- A aplicação de User-Agent cobre o player libmpv via `player_play`. Outras chamadas de catálogo/capas seguem dependentes dos módulos Python existentes.

## 7. Segurança

Nenhuma senha, token, URL sensível completa, cookie ou header de autorização foi adicionado a logs, toasts, console ou relatório. O fluxo de backup continua usando o backend existente, que não exporta senha em texto plano.
