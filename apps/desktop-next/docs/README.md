# Documentacao do Desktop Next

Este e o indice canonico da documentacao do `apps/desktop-next`.

Quando houver divergencia, os documentos vivos abaixo prevalecem sobre relatorios historicos, relatorios de fase, POCs e checklists antigos. Relatorios de fase registram uma fotografia temporal; nao devem ser usados como fonte principal depois que o conteudo for consolidado nos docs vivos.

## Documentos Vivos

- `architecture.md`: contrato tecnico atual do app Tauri/Rust, React/TypeScript, FastAPI local e libmpv nativo.
- `MIGRATION.md`: historico da migracao Qt -> Tauri/React/libmpv e estado real de convivencia com o legado.
- `parity-checklist.md`: status de paridade contra o legado, separando implementacao tecnica de validacao manual.
- `design-system.md`: padroes visuais, componentes e comportamento de player.
- `LEGAL_DISCLAIMER.md`: termo de responsabilidade usado na aplicacao.

## Historico Arquivado

Relatorios historicos ficam em `archive/2026-08/`. Eles preservam evidencias e decisoes antigas, mas nao substituem os documentos vivos.

Arquivos arquivados nesta rodada:

- `archive/2026-08/native-player-poc.md`
- `archive/2026-08/native-player-validation-report.md`
- `archive/2026-08/live-tv-validation.md`
- `archive/2026-08/live-tv-runtime-diagnostics-report.md`
- `archive/2026-08/live-tv-categories-logos-sidebar-report.md`
- `archive/2026-08/live-tv-ui-validation.md`
- `archive/2026-08/dns-connectivity-implementation-report.md`
- `archive/2026-08/dns-connectivity-validation.md`
- `archive/2026-08/phase-next-runtime-fixes-report.md`

## Regra Para Novos Relatorios

Novos relatorios devem ser temporarios e objetivos. Depois que a informacao for aceita, consolide o estado atual nos documentos vivos e mova o relatorio para `archive/<ano-mes>/`.

Nao crie um novo relatorio para substituir `architecture.md`, `MIGRATION.md` ou `parity-checklist.md`.

## Escopo Dos Docs

- `docs/ARCHITECTURE.md` na raiz descreve o monorepo, o legado Qt, o checker e as fronteiras gerais.
- `apps/desktop-next/docs/architecture.md` descreve o contrato atual do app Tauri.
- `apps/desktop-next/README.md` e o ponto de entrada operacional do Desktop Next e deve apontar para este indice.
