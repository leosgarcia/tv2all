import React, { useState, useRef, useEffect } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { Minus, Square, X, Tv, ChevronDown, Check, Plus, Settings2 } from "lucide-react";
import { useProfile } from "../ProfileContext";

interface TitlebarProps {
  onNavigateSettings?: () => void;
}

export function Titlebar({ onNavigateSettings }: TitlebarProps) {
  const appWindow = getCurrentWindow();
  const { profiles, activeProfile, activeProfileId, setActiveProfile } = useProfile();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setDropdownOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  function handleTitlebarMouseDown(e: React.MouseEvent<HTMLDivElement>) {
    if (e.button !== 0) return;
    appWindow.startDragging().catch(console.error);
  }

  function handleTitlebarDoubleClick(e: React.MouseEvent<HTMLDivElement>) {
    if (e.button !== 0) return;
    appWindow.toggleMaximize().catch(console.error);
  }

  return (
    <div
      data-tauri-drag-region
      onMouseDown={handleTitlebarMouseDown}
      onDoubleClick={handleTitlebarDoubleClick}
      className="h-10 bg-[#080d18] border-b border-[#273343] flex items-center justify-between px-3 select-none z-50 text-[#8798ae]"
    >
      <div className="flex items-center gap-2">
        <div className="flex items-center gap-2 pointer-events-none">
          <Tv className="w-4 h-4 text-[#0ea5e9]" />
          <span className="text-xs font-semibold tracking-wide text-[#ebf4ff]">TV2All Player</span>
          <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#111827] text-[#38bdf8] border border-[#273343]">v0.1.0 Beta</span>
        </div>

        {/* Dropdown Seletor de Perfil Ativo */}
        <div className="relative ml-3" ref={dropdownRef} data-tauri-drag-region="false">
          <button
            onMouseDown={(e) => e.stopPropagation()}
            onDoubleClick={(e) => e.stopPropagation()}
            onClick={(e) => {
              e.stopPropagation();
              setDropdownOpen(!dropdownOpen);
            }}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-[#111827] hover:bg-[#1f293d] border border-[#273343] text-xs font-medium text-[#ebf4ff] hover:text-[#38bdf8] transition-colors"
            title="Selecionar Fonte Ativa"
          >
            <span className="max-w-[140px] truncate text-[11px]">
              {activeProfile ? activeProfile.name : "Nenhuma Fonte"}
            </span>
            <ChevronDown className="w-3 h-3 text-[#0ea5e9]" />
          </button>

          {dropdownOpen && (
            <div className="absolute left-0 mt-1 w-56 bg-[#080d18] border border-[#273343] rounded-xl shadow-2xl z-50 py-1.5 animate-fade-in">
              <div className="px-3 py-1.5 text-[10px] uppercase font-bold text-[#8798ae] tracking-wider border-b border-[#273343]">
                Fontes Cadastradas
              </div>
              <div className="max-h-48 overflow-y-auto py-1">
                {profiles.map((p) => {
                  const isSelected = p.profile_id === activeProfileId;
                  return (
                    <button
                      key={p.profile_id}
                      onClick={async () => {
                        setDropdownOpen(false);
                        if (p.profile_id !== activeProfileId) {
                          await setActiveProfile(p.profile_id);
                        }
                      }}
                      className={`w-full flex items-center justify-between px-3 py-2 text-xs transition-colors ${
                        isSelected
                          ? "bg-[#0ea5e9]/15 text-[#38bdf8] font-bold"
                          : "text-[#cbd5e1] hover:bg-[#111827] hover:text-white"
                      }`}
                    >
                      <div className="truncate text-left pr-2">
                        <div className="truncate">{p.name}</div>
                        <div className="text-[10px] text-[#8798ae] uppercase font-mono">{p.source_type}</div>
                      </div>
                      {isSelected && <Check className="w-3.5 h-3.5 text-[#10b981] flex-shrink-0" />}
                    </button>
                  );
                })}
                {profiles.length === 0 && (
                  <div className="px-3 py-2 text-xs text-[#8798ae] text-center">
                    Nenhuma fonte salva
                  </div>
                )}
              </div>
              <div className="border-t border-[#273343] pt-1 mt-1">
                <button
                  onClick={() => {
                    setDropdownOpen(false);
                    if (onNavigateSettings) onNavigateSettings();
                  }}
                  className="w-full flex items-center gap-2 px-3 py-1.5 text-xs text-[#8798ae] hover:text-[#38bdf8] hover:bg-[#111827] transition-colors"
                >
                  <Settings2 className="w-3.5 h-3.5 text-[#0ea5e9]" />
                  <span>Gerenciar Fontes...</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="flex items-center gap-1" data-tauri-drag-region="false">
        <button
          onMouseDown={(e) => e.stopPropagation()}
          onDoubleClick={(e) => e.stopPropagation()}
          onClick={(e) => {
            e.stopPropagation();
            appWindow.minimize().catch(console.error);
          }}
          className="w-7 h-7 flex items-center justify-center rounded hover:bg-[#1f293d] hover:text-[#ebf4ff] transition-colors"
          title="Minimizar"
          aria-label="Minimizar janela"
        >
          <Minus className="w-3.5 h-3.5" />
        </button>
        <button
          onMouseDown={(e) => e.stopPropagation()}
          onDoubleClick={(e) => e.stopPropagation()}
          onClick={(e) => {
            e.stopPropagation();
            appWindow.toggleMaximize().catch(console.error);
          }}
          className="w-7 h-7 flex items-center justify-center rounded hover:bg-[#1f293d] hover:text-[#ebf4ff] transition-colors"
          title="Maximizar"
          aria-label="Maximizar ou restaurar janela"
        >
          <Square className="w-3 h-3" />
        </button>
        <button
          onMouseDown={(e) => e.stopPropagation()}
          onDoubleClick={(e) => e.stopPropagation()}
          onClick={(e) => {
            e.stopPropagation();
            appWindow.close().catch(console.error);
          }}
          className="w-7 h-7 flex items-center justify-center rounded hover:bg-[#ef4444] hover:text-white transition-colors"
          title="Fechar"
          aria-label="Fechar aplicação"
        >
          <X className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
}
