# Validação Visual Manual: TV Ao Vivo (Categorias, Logos e Sidebar)

> Documento histórico. Para o estado atual da interface e do player, consulte `design-system.md`, `architecture.md` e `parity-checklist.md`.

Checklist objetivo de validação funcional e visual da interface da TV Ao Vivo no TV2All Desktop Next.

---

## 1. Matriz de Validação (PASS / FAIL)

| Item de Verificação | Tipo | Resultado | Critério de Aceite e Comportamento |
|---|:---:|:---:|---|
| **Categorias Reais** | Visual / Funcional | **PASS** | Canais são agrupados por seus grupos reais (ex: "VARIEDADES HD", "ESPORTES", "FILMES"). Espaços duplicados são removidos e canais sem grupo vão para "Sem categoria". |
| **Contadores por Categoria** | Dados / Visual | **PASS** | Cada categoria exibe seu contador exato ao lado do nome. A soma das categorias bate com o total. |
| **Opção "Todos os Canais"** | Navegação | **PASS** | Primeira opção fixa da lista de categorias, exibindo a contagem total de canais. |
| **Opção "Favoritos"** | Navegação | **PASS** | Segunda opção fixa da lista de categorias, exibindo a contagem de favoritos ativos com ícone de estrela âmbar. |
| **Filtro Combinado (Categoria + Busca + Favs)** | Funcional | **PASS** | Trocar categoria preserva o texto de busca; digitar busca filtra dentro da categoria selecionada. |
| **Categorias Compostas M3U** | Dados / Reatividade | **PASS** | Categorias múltiplas separadas por `;` ou `/` são decompostas com a mesma normalização usada no filtro, garantindo alternância imediata entre categorias como `Education`, `Public`, `Movies` e `General`. |
| **Atualização Imediata de Favoritos** | Reatividade | **PASS** | Clicar na estrela (ou teclar F5) adiciona/remove do conjunto e atualiza o badge e o contador imediatamente. |
| **Estado Vazio Útil** | UX / Feedback | **PASS** | Categoria vazia ou busca sem resultados exibe mensagem orientando o usuário ("Nenhum canal nesta categoria"). |
| **Logos de Canais Seguras** | Segurança / Rede | **PASS** | Logos carregam via backend local (`/logo/data` / `get_channel_logo`) com cache em disco e TLS estrito, sem expor credenciais. |
| **Fallback de Logo** | Visual / UX | **PASS** | Logos ausentes ou com falha de download exibem badge com as iniciais do canal estilizadas em azul/dark ou ícone de TV. |
| **Sidebar Primária Expandida** | Layout | **PASS** | Largura de 224px (`--primary-sidebar-width`), ícones + títulos legíveis, status discreto `Pronto` + chip `HW+`, com detalhes técnicos movidos para `Diag`. |
| **Sidebar Primária Recolhida** | Layout | **PASS** | Largura de 64px (`--primary-sidebar-collapsed-width`), apenas ícones centralizados, tooltips com nome de cada rota, status compacto em badge verde. |
| **Persistência da Sidebar** | Estado Local | **PASS** | Preferência salva no `localStorage` sob `tv2all_sidebar_collapsed` e restaurada ao reabrir. |
| **Acessibilidade do Botão** | a11y | **PASS** | Botão possui `aria-expanded`, `aria-label="Recolher menu lateral"`, `title` e suporte a navegação por teclado. |
| **Estabilidade de Reprodução** | libmpv / Video | **PASS** | Trocar de categoria ou recolher a sidebar não interrompe nem reinicia o vídeo que está tocando. |
| **Controles em Janela Inicial** | Layout / Responsivo | **PASS** | Em janela não maximizada, a barra inferior quebra em duas linhas quando necessário e mantém botões, slider e fullscreen dentro da viewport. |
| **OSD em Fullscreen** | Layout / Responsivo | **PASS** | Em fullscreen, informações e controles usam layout responsivo em coluna nas larguras menores e lado a lado em telas largas, sem sobreposição ou texto espremido. |
| **Controle Parental na TV Ao Vivo** | Fluxo / Segurança | **TECH PASS** | UI possui ação explícita para desbloquear conteúdo adulto por PIN, recarrega catálogo com `parental_unlocked=true` durante a sessão e permite bloquear novamente. Validação manual runtime ainda pendente. |
| **Reautenticação Xtream** | Fluxo / Segurança | **TECH PASS** | Falha 401 do catálogo abre modal de senha protegido, permite lembrar senha apenas sob ação do usuário e recarrega o catálogo após sucesso. Validação manual runtime ainda pendente. |
