# Sistema de Design TV2All Next

## Princípios

- Interface de produto, não landing page.
- Densidade controlada para uso repetido em TV ao vivo.
- Motion curto e funcional: transições de contexto, foco, hover, loading e seleção.
- Ícones por Lucide ou SVG próprio; sem emoji na UI nova.
- Estrutura inspirada no Plex Desktop: sidebar fixa, biblioteca em grades/faixas, player com overlay translúcido.
- Identidade TV2All em azul, sem copiar a paleta laranja do Plex.

## Tokens base

| Token | Valor | Uso |
|---|---:|---|
| `canvas` | `rgb(15 23 42)` | Fundo global, referência `#0f172a` |
| `surface` | `rgb(8 13 24)` | Sidebar, barras, navegação |
| `panel` | `rgb(17 24 39)` | Controles e áreas secundárias |
| `line` | `rgb(39 51 67)` | Bordas |
| `text` | `rgb(235 244 255)` | Texto principal |
| `muted` | `rgb(135 152 174)` | Metadados e labels |
| `accent` | `rgb(14 165 233)` | Azul primário TV2All |
| `accentHover` | `rgb(56 189 248)` | Hover/ativo |
| `accentDeep` | `rgb(3 105 161)` | Pressed/seleção forte |
| `focus` | `rgb(125 211 252)` | Foco e controle remoto |
| `danger` | `rgb(255 85 105)` | Erro/destrutivo |
| `success` | `rgb(88 211 142)` | Estado pronto/sucesso |

## Tipografia

- Família: Inter Variable ou fallback `Segoe UI Variable`.
- Títulos de painel: 18-24 px, peso 600.
- Labels: 11-12 px, uppercase apenas para seções curtas.
- Corpo e listas: 13-14 px, line-height 1.4-1.55.

## Componentes iniciais

- `WindowButton`: controle frameless com hover/focus.
- Botões primários: fundo `accent`, texto escuro, raio 8 px.
- Botões secundários: `panel`, borda `line`, hover com borda `accent`.
- Sliders: accent consistente.
- Cards: apenas para itens repetidos, modais e ferramentas enquadradas.
- `AppShell`: sidebar fixa à esquerda + titlebar frameless + conteúdo.
- `PosterTile`: capa com hover scale, overlay inferior e metadados.
- `PlayerOverlay`: controles sobre vídeo com fundo preto translúcido e auto-hide.
- `SectionRail`: faixa horizontal rolável por categoria, sem inventar histórico inexistente.

## Motion

- Page switch: 120-180 ms.
- Hover/focus: 100-140 ms.
- Loading skeletons: shimmer sutil e escuro, sem gradientes decorativos dominantes.
