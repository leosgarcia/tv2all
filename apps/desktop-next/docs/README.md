# Documentação do Desktop Next

Esta pasta mistura documentos vivos de arquitetura/produto e relatórios históricos de validação. Para evitar leitura incorreta, use esta ordem:

## Documentos Vivos

- `MIGRATION.md`: histórico e estado real da migração Qt -> Tauri/React/libmpv.
- `architecture.md`: arquitetura atual do frontend, backend local, player nativo e ciclo de vida do overlay.
- `design-system.md`: padrão visual, componentes e comportamento de player aprovado.
- `parity-checklist.md`: checklist de paridade funcional contra o app legado.
- `LEGAL_DISCLAIMER.md`: termo de responsabilidade usado na aba Disclaimer.

Esses arquivos devem ser mantidos atualizados a cada mudança relevante.

## Relatórios Históricos

Os arquivos abaixo registram validações ou entregas pontuais. Eles não substituem os documentos vivos quando houver divergência de status:

- `native-player-poc.md`
- `native-player-validation-report.md`
- `live-tv-validation.md`
- `live-tv-ui-validation.md`
- `live-tv-runtime-diagnostics-report.md`
- `live-tv-categories-logos-sidebar-report.md`
- `dns-connectivity-implementation-report.md`
- `dns-connectivity-validation.md`

## Auditoria de 2026-08-25

Auditoria realizada contra o código atual em `apps/desktop-next`:

- `App.tsx` centraliza a troca de seção e para o player nativo antes de navegar.
- `LiveTvPage.tsx` e `VodPage.tsx` usam `useNativePlayerViewport`.
- `native_player.rs` protege a visibilidade do HWND com `video_visible_allowed`.
- `Titlebar.tsx` usa `startDragging()` explícito para mover a janela frameless entre monitores.
- O backend local expõe API em `127.0.0.1:8765` e possui 10 testes específicos em `backend/tests/test_dns_connectivity.py`.
- A reprodução real em TV Ao Vivo e Filmes/VOD foi validada manualmente no app principal durante desenvolvimento local.

Qualquer novo documento deve indicar se é documentação viva ou relatório histórico.
