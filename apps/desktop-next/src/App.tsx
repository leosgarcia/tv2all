import React, { useState, useEffect } from "react";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { Titlebar } from "./components/Titlebar";
import { Sidebar } from "./components/Sidebar";
import { LiveTvPage } from "./components/LiveTvPage";
import { VodPage } from "./components/VodPage";
import { EpgPage } from "./components/EpgPage";
import { MultiviewPage } from "./components/MultiviewPage";
import { SettingsPage } from "./components/SettingsPage";

export default function App() {
  const [currentTab, setCurrentTab] = useState("live");
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    const win = getCurrentWindow();
    const updateFs = async () => {
      const isFull = await win.isFullscreen();
      setIsFullscreen(isFull);
    };
    updateFs();
    const unlisten = win.onResized(updateFs);
    return () => {
      unlisten.then((f) => f());
    };
  }, []);

  return (
    <div className="flex flex-col h-screen w-screen bg-[#0f172a] text-[#ebf4ff] overflow-hidden select-none">
      {/* Titlebar frameless (esconde em fullscreen) */}
      {!isFullscreen && <Titlebar />}

      {/* Main layout: Sidebar + Conteúdo */}
      <div className="flex flex-1 overflow-hidden">
        {!isFullscreen && <Sidebar currentTab={currentTab} onSelectTab={setCurrentTab} />}

        <main className="flex-1 flex flex-col overflow-hidden relative">
          {currentTab === "live" && <LiveTvPage />}
          {currentTab === "movies" && <VodPage type="movies" />}
          {currentTab === "series" && <VodPage type="series" />}
          {currentTab === "epg" && <EpgPage />}
          {currentTab === "multiview" && <MultiviewPage />}
          {currentTab === "settings" && <SettingsPage />}
        </main>
      </div>
    </div>
  );
}
