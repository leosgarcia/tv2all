import React from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { Minus, Square, X, Tv } from "lucide-react";

export function Titlebar() {
  const appWindow = getCurrentWindow();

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
      <div className="flex items-center gap-2 pointer-events-none">
        <Tv className="w-4 h-4 text-[#0ea5e9]" />
        <span className="text-xs font-semibold tracking-wide text-[#ebf4ff]">TV2All Desktop Next</span>
        <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#111827] text-[#38bdf8] border border-[#273343]">v2.4 PRO</span>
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
