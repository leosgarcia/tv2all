import React, { useState } from "react";
import { useTranslation } from "react-i18next";
import {
  Tv,
  Film,
  Clapperboard,
  Calendar,
  Grid2X2,
  Settings,
  PanelLeftClose,
  PanelLeftOpen,
} from "lucide-react";

interface SidebarProps {
  currentTab: string;
  onSelectTab: (tab: string) => void;
  collapsed?: boolean;
  onToggleCollapse?: () => void;
}

export function Sidebar({
  currentTab,
  onSelectTab,
  collapsed: externalCollapsed,
  onToggleCollapse: externalOnToggleCollapse,
}: SidebarProps) {
  const { t } = useTranslation();
  const [internalCollapsed, setInternalCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem("tv2all_sidebar_collapsed") === "true";
    } catch {
      return false;
    }
  });

  const isCollapsed = externalCollapsed !== undefined ? externalCollapsed : internalCollapsed;

  const handleToggle = () => {
    if (externalOnToggleCollapse) {
      externalOnToggleCollapse();
    } else {
      const next = !internalCollapsed;
      setInternalCollapsed(next);
      try {
        localStorage.setItem("tv2all_sidebar_collapsed", String(next));
      } catch {
        // Ignora falhas de storage
      }
    }
  };

  const navItems = [
    { id: "live", label: t("sidebar.liveTv"), icon: Tv },
    { id: "movies", label: t("sidebar.movies"), icon: Film },
    { id: "series", label: t("sidebar.series"), icon: Clapperboard },
    { id: "epg", label: t("sidebar.epg"), icon: Calendar },
    { id: "multiview", label: t("sidebar.multiview"), icon: Grid2X2 },
    { id: "settings", label: t("sidebar.settings"), icon: Settings },
  ];

  return (
    <aside
      style={{
        width: isCollapsed ? "var(--primary-sidebar-collapsed-width)" : "var(--primary-sidebar-width)",
      }}
      className="bg-[#080d18] border-r border-[#273343] flex flex-col justify-between p-2 select-none z-40 transition-[width] duration-150 ease-in-out flex-shrink-0"
    >
      <div className="space-y-1">
        {/* Cabeçalho com botão de recolhimento */}
        <div className="flex items-center justify-between px-2 py-2 mb-1">
          {!isCollapsed && (
            <span className="text-[11px] font-bold text-[#8798ae] uppercase tracking-wider">
              Navegação
            </span>
          )}
          <button
            onClick={handleToggle}
            aria-label={isCollapsed ? "Expandir menu lateral" : "Recolher menu lateral"}
            aria-expanded={!isCollapsed}
            title={isCollapsed ? "Expandir menu lateral" : "Recolher menu lateral"}
            className={`p-1.5 rounded-lg text-[#8798ae] hover:text-[#ebf4ff] hover:bg-[#111827] transition-colors focus:outline-none focus:ring-1 focus:ring-[#0ea5e9] ${
              isCollapsed ? "mx-auto" : ""
            }`}
          >
            {isCollapsed ? (
              <PanelLeftOpen className="w-4 h-4 text-[#38bdf8]" />
            ) : (
              <PanelLeftClose className="w-4 h-4" />
            )}
          </button>
        </div>

        {/* Itens de Navegação */}
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = currentTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => onSelectTab(item.id)}
              title={isCollapsed ? item.label : undefined}
              aria-label={item.label}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-xs font-medium transition-all focus:outline-none focus:ring-1 focus:ring-[#0ea5e9] ${
                isCollapsed ? "justify-center px-0" : ""
              } ${
                isActive
                  ? "bg-[#0ea5e9] text-white shadow-lg shadow-[#0ea5e9]/20 font-bold"
                  : "text-[#8798ae] hover:bg-[#111827] hover:text-[#ebf4ff]"
              }`}
            >
              <Icon className={`w-4 h-4 flex-shrink-0 ${isActive ? "text-white" : "text-[#8798ae]"}`} />
              {!isCollapsed && <span className="truncate">{item.label}</span>}
            </button>
          );
        })}
      </div>

      {/* Footer / Status do player */}
      <div
        className={`transition-all ${
          isCollapsed
            ? "flex items-center justify-center"
            : "flex items-center justify-between rounded-lg border border-[#273343] bg-[#111827] px-2.5 py-2"
        }`}
        title="Player pronto. Detalhes de libmpv e decodificação ficam em Diag."
      >
        {isCollapsed ? (
          <span className="w-2.5 h-2.5 rounded-full bg-[#58d38e]" />
        ) : (
          <>
            <span className="flex items-center gap-1.5 text-[11px] font-semibold text-[#58d38e]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#58d38e]" />
              Pronto
            </span>
            <span className="rounded-md bg-[#0ea5e9]/15 px-1.5 py-0.5 text-[10px] font-bold text-[#38bdf8] border border-[#0ea5e9]/30">
              HW+
            </span>
          </>
        )}
      </div>
    </aside>
  );
}
