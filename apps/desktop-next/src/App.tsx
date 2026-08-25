import React, { useState, useEffect } from "react";
import { invoke } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { Titlebar } from "./components/Titlebar";
import { Sidebar } from "./components/Sidebar";
import { LiveTvPage } from "./components/LiveTvPage";
import { VodPage } from "./components/VodPage";
import { EpgPage } from "./components/EpgPage";
import { MultiviewPage } from "./components/MultiviewPage";
import { SettingsPage } from "./components/SettingsPage";
import { ProfileProvider } from "./ProfileContext";

function MainContent() {
  const [currentTab, setCurrentTab] = useState("live");
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [isSwitchingTab, setIsSwitchingTab] = useState(false);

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

  async function stopNativePlayback() {
    try {
      const win = getCurrentWindow();
      if (await win.isFullscreen()) {
        await win.setFullscreen(false);
      }
    } catch {
      // A troca de tela não deve ficar presa por falha de estado da janela.
    }

    try {
      await invoke("player_stop");
    } catch {
      // O player pode ainda não ter sido inicializado.
    }
  }

  async function handleSelectTab(tab: string) {
    if (tab === currentTab || isSwitchingTab) return;
    setIsSwitchingTab(true);
    await stopNativePlayback();
    setCurrentTab(tab);
    setIsSwitchingTab(false);
  }

  return (
    <div className="flex flex-col h-screen w-screen bg-[#0f172a] text-[#ebf4ff] overflow-hidden select-none">
      {/* Titlebar frameless (esconde em fullscreen) */}
      {!isFullscreen && <Titlebar onNavigateSettings={() => handleSelectTab("settings")} />}

      {/* Main layout: Sidebar + Conteúdo */}
      <div className="flex flex-1 overflow-hidden">
        {!isFullscreen && <Sidebar currentTab={currentTab} onSelectTab={handleSelectTab} />}

        <main className="flex-1 flex flex-col overflow-hidden relative">
          {currentTab === "live" && <LiveTvPage onNavigateSettings={() => handleSelectTab("settings")} />}
          {currentTab === "movies" && <VodPage key="movies" type="movies" onNavigateSettings={() => handleSelectTab("settings")} />}
          {currentTab === "series" && <VodPage key="series" type="series" onNavigateSettings={() => handleSelectTab("settings")} />}
          {currentTab === "epg" && <EpgPage onNavigateSettings={() => handleSelectTab("settings")} />}
          {currentTab === "multiview" && <MultiviewPage />}
          {currentTab === "settings" && <SettingsPage />}
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <ProfileProvider>
      <MainContent />
    </ProfileProvider>
  );
}

