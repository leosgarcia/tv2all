import React, { useState, useEffect, useRef } from "react";
import { invoke } from "@tauri-apps/api/core";
import {
  Grid2X2,
  Columns2,
  Volume2,
  VolumeX,
  Play,
  Square,
  Search,
  Tv,
  X,
  Radio,
  Loader2,
  Sparkles,
} from "lucide-react";
import { fetchProfiles, fetchCatalog } from "../api";
import { getPlaybackTarget } from "../api";
import { Channel, SourceProfile } from "../types";
import { ChannelLogo } from "./ChannelLogo";

interface SlotState {
  id: number;
  channel: Channel | null;
  isPlaying: boolean;
  isMuted: boolean;
}

export function MultiviewPage() {
  const [gridMode, setGridMode] = useState<2 | 4>(4);
  const [profiles, setProfiles] = useState<SourceProfile[]>([]);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [activeAudioSlot, setActiveAudioSlot] = useState<number>(0);
  const [activePickerSlot, setActivePickerSlot] = useState<number | null>(null);
  const [pickerSearch, setPickerSearch] = useState<string>("");

  const [slots, setSlots] = useState<SlotState[]>([
    { id: 0, channel: null, isPlaying: false, isMuted: false },
    { id: 1, channel: null, isPlaying: false, isMuted: true },
    { id: 2, channel: null, isPlaying: false, isMuted: true },
    { id: 3, channel: null, isPlaying: false, isMuted: true },
  ]);

  const slotRefs = [
    useRef<HTMLDivElement>(null),
    useRef<HTMLDivElement>(null),
    useRef<HTMLDivElement>(null),
    useRef<HTMLDivElement>(null),
  ];

  useEffect(() => {
    if (activeAudioSlot >= gridMode) {
      setActiveAudioSlot(0);
    }
  }, [activeAudioSlot, gridMode]);

  useEffect(() => {
    return () => {
      invoke("multiview_player_stop_all").catch(() => {});
    };
  }, []);

  useEffect(() => {
    if (activePickerSlot !== null) {
      activeSlots.forEach((slot) => {
        if (slot.channel && slot.isPlaying) {
          invoke("multiview_player_set_rect", { slotId: slot.id, x: -10000, y: -10000, width: 1, height: 1 }).catch(() => {});
        }
      });
      return;
    }
    activeSlots.forEach((slot) => {
      if (slot.channel && slot.isPlaying) {
        syncSlotVideoRect(slot.id).catch(() => {});
      }
    });
  }, [activePickerSlot, gridMode, slots]);

  // Carrega lista de canais
  useEffect(() => {
    async function init() {
      try {
        const profs = await fetchProfiles();
        setProfiles(profs);
        const active = profs.find((p) => p.enabled) || profs[0] || null;
        if (active) {
          const res = await fetchCatalog(active.profile_id);
          setChannels(res.channels || []);
        }
      } catch (err) {
        console.error("Erro ao carregar canais para Multiview:", err);
      }
    }
    init();
  }, []);

  function waitForPlayerLayout() {
    return new Promise<void>((resolve) => {
      requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
    });
  }

  function getSlotRect(slotId: number): { x: number; y: number; width: number; height: number } | null {
    const anchor = slotRefs[slotId]?.current;
    if (!anchor) return null;
    const rect = anchor.getBoundingClientRect();
    const x = Math.round(rect.left);
    const y = Math.round(rect.top);
    const width = Math.round(rect.width);
    const height = Math.round(rect.height);
    if (width <= 0 || height <= 0) return null;
    return { x, y, width, height };
  }

  async function syncSlotVideoRect(slotId: number) {
    await waitForPlayerLayout();
    const rect = getSlotRect(slotId);
    if (!rect) return;
    await invoke("multiview_player_set_rect", { slotId, ...rect }).catch(() => {});
  }

  async function playSlot(slotId: number, channel: Channel, muted: boolean) {
    const url = channel.streamUrl || channel.url;
    if (!url) return;
    await waitForPlayerLayout();
    const rect = getSlotRect(slotId);
    if (!rect) return;
    const target = await getPlaybackTarget(url);
    await invoke("multiview_player_play", {
      slotId,
      channelId: channel.name || channel.id,
      url: target.playbackUrl,
      httpHost: target.customDnsApplied ? target.logicalHost : undefined,
      userAgent: target.userAgent || undefined,
      muted,
      ...rect,
    });
  }

  // Seleciona canal para um slot
  async function handleAssignChannel(slotId: number, channel: Channel) {
    setActivePickerSlot(null);
    setPickerSearch("");
    setActiveAudioSlot(slotId);

    setSlots((prev) =>
      prev.map((s) => (s.id === slotId ? { ...s, channel, isPlaying: true, isMuted: false } : { ...s, isMuted: true }))
    );

    try {
      await playSlot(slotId, channel, false);
      await invoke("multiview_player_set_audio_focus", { slotId }).catch(() => {});
    } catch (err) {
      console.error("Erro ao carregar canal no slot de Multiview");
    }
  }

  // Define foco de áudio em um slot
  function handleSetAudioFocus(slotId: number) {
    setActiveAudioSlot(slotId);
    setSlots((prev) =>
      prev.map((s) => ({
        ...s,
        isMuted: s.id !== slotId,
      }))
    );
    invoke("multiview_player_set_audio_focus", { slotId }).catch(() => {});
  }

  // Ejeta/Para um slot
  function handleClearSlot(slotId: number) {
    setSlots((prev) =>
      prev.map((s) => (s.id === slotId ? { ...s, channel: null, isPlaying: false } : s))
    );
    if (slotId === activeAudioSlot) {
      invoke("multiview_player_stop_slot", { slotId }).catch(() => {});
    } else {
      invoke("multiview_player_stop_slot", { slotId }).catch(() => {});
    }
  }

  const activeSlots = slots.slice(0, gridMode);

  const filteredPickerChannels = channels.filter(
    (c) => !pickerSearch.trim() || c.name.toLowerCase().includes(pickerSearch.toLowerCase().trim())
  );

  return (
    <div className="flex-1 flex flex-col bg-[#0b101d] text-[#ebf4ff] overflow-hidden select-none p-5">
      {/* Top Header com Seletor de Modo */}
      <div className="flex items-center justify-between pb-4 mb-4 border-b border-[#273343] flex-wrap gap-4">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2 text-white">
            <Grid2X2 className="w-5 h-5 text-[#0ea5e9]" />
            Modo Mosaico Multiview (Multi-Telas)
          </h1>
          <p className="text-xs text-[#8798ae]">
            Acompanhe múltiplos jogos e eventos esportivos simultaneamente com isolamento de áudio.
          </p>
        </div>

        {/* Seletor de Layout 2 Telas / 4 Telas */}
        <div className="flex items-center gap-2 bg-[#080d18] border border-[#273343] p-1.5 rounded-2xl">
          <button
            onClick={() => setGridMode(2)}
            className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all ${
              gridMode === 2
                ? "bg-[#0ea5e9] text-white shadow-md shadow-[#0ea5e9]/20"
                : "text-[#cbd5e1] hover:text-white"
            }`}
          >
            <Columns2 className="w-4 h-4" />
            <span>2 Telas (1x2)</span>
          </button>

          <button
            onClick={() => setGridMode(4)}
            className={`flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all ${
              gridMode === 4
                ? "bg-[#0ea5e9] text-white shadow-md shadow-[#0ea5e9]/20"
                : "text-[#cbd5e1] hover:text-white"
            }`}
          >
            <Grid2X2 className="w-4 h-4" />
            <span>4 Telas (2x2 Quad)</span>
          </button>
        </div>
      </div>

      {/* Grade de Telas (Grid Layout) */}
      <div
        className={`flex-1 grid gap-4 overflow-hidden ${
          gridMode === 2 ? "grid-cols-1 md:grid-cols-2" : "grid-cols-1 md:grid-cols-2 grid-rows-2"
        }`}
      >
        {activeSlots.map((slot, idx) => {
          const isAudioActive = activeAudioSlot === slot.id;
          return (
            <div
              key={slot.id}
              className={`relative bg-[#080d18] rounded-2xl border flex flex-col overflow-hidden transition-all shadow-xl ${
                isAudioActive
                  ? "border-[#0ea5e9] ring-2 ring-[#0ea5e9]/30"
                  : "border-[#273343] hover:border-[#38bdf8]/40"
              }`}
            >
              {/* Header do Slot */}
              <div className="bg-[#111827] border-b border-[#273343] p-2.5 px-4 flex items-center justify-between z-10 flex-shrink-0">
                <div className="flex items-center gap-2 truncate flex-1 pr-2">
                  <span className="w-5 h-5 rounded-lg bg-[#1f293d] text-[#38bdf8] font-bold text-[10px] flex items-center justify-center font-mono flex-shrink-0">
                    {slot.id + 1}
                  </span>
                  <span className="text-xs font-bold text-white truncate">
                    {slot.channel ? slot.channel.name : "Nenhum canal sintonizado"}
                  </span>
                </div>

                <div className="flex items-center gap-1.5 flex-shrink-0">
                  {/* Foco de Áudio */}
                  <button
                    onClick={() => handleSetAudioFocus(slot.id)}
                    className={`flex items-center gap-1 px-2.5 py-1 rounded-xl text-[11px] font-bold transition-all ${
                      isAudioActive
                        ? "bg-[#0ea5e9] text-white shadow-md shadow-[#0ea5e9]/20"
                        : "bg-[#1f293d] hover:bg-[#273343] text-[#cbd5e1]"
                    }`}
                    title={isAudioActive ? "Áudio Ativo" : "Ativar Áudio neste Slot"}
                  >
                    {isAudioActive ? (
                      <>
                        <Volume2 className="w-3.5 h-3.5 text-white animate-pulse" />
                        <span>Áudio ON</span>
                      </>
                    ) : (
                      <>
                        <VolumeX className="w-3.5 h-3.5 text-[#8798ae]" />
                        <span>Mudo</span>
                      </>
                    )}
                  </button>

                  {/* Sintonizar / Trocar Canal */}
                  <button
                    onClick={() => setActivePickerSlot(slot.id)}
                    className="px-2.5 py-1 rounded-xl bg-[#1f293d] hover:bg-[#0ea5e9] text-[#cbd5e1] hover:text-white text-[11px] font-semibold transition-all border border-[#273343]"
                  >
                    Trocar
                  </button>

                  {/* Limpar Slot */}
                  {slot.channel && (
                    <button
                      onClick={() => handleClearSlot(slot.id)}
                      className="p-1 rounded-lg hover:bg-[#ef4444]/20 text-[#8798ae] hover:text-[#ef4444] transition-colors"
                      title="Ejetar canal"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>

              {/* Área de Visualização do Vídeo */}
              <div
                ref={slotRefs[slot.id]}
                id={`multiview-slot-${slot.id}`}
                className="flex-1 w-full bg-black relative flex items-center justify-center overflow-hidden"
              >
                {slot.channel ? (
                  <div className="flex flex-col items-center justify-center text-center p-4">
                    <ChannelLogo
                      logoUrl={slot.channel.logoUrl || slot.channel.logo}
                      channelName={slot.channel.name}
                      size="lg"
                    />
                    <div className="text-sm font-bold text-white mt-3">{slot.channel.name}</div>
                    <div className="text-[11px] text-[#38bdf8] font-mono mt-1">
                      {isAudioActive ? "Transmissão com Áudio Ativo" : "Vídeo em Mudo"}
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col items-center justify-center text-[#8798ae] select-none p-4 text-center">
                    <Tv className="w-10 h-10 text-[#273343] mb-2 animate-pulse" />
                    <span className="text-xs font-semibold text-[#ebf4ff]">Slot Disponível</span>
                    <button
                      onClick={() => setActivePickerSlot(slot.id)}
                      className="mt-3 px-4 py-1.5 rounded-xl bg-[#0ea5e9]/20 hover:bg-[#0ea5e9] text-[#38bdf8] hover:text-white border border-[#0ea5e9]/40 text-xs font-bold transition-all shadow-lg shadow-[#0ea5e9]/10"
                    >
                      Sintonizar Canal
                    </button>
                  </div>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* MODAL DE SELEÇÃO RÁPIDA DE CANAL PARA O SLOT */}
      {activePickerSlot !== null && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="bg-[#080d18] border border-[#273343] rounded-3xl max-w-lg w-full max-h-[80vh] p-6 shadow-2xl relative animate-fade-in flex flex-col">
            <div className="flex items-center justify-between pb-3 border-b border-[#273343] mb-4">
              <div className="flex items-center gap-2">
                <Radio className="w-4 h-4 text-[#0ea5e9]" />
                <h3 className="text-sm font-bold text-white">
                  Sintonizar no Slot {activePickerSlot + 1}
                </h3>
              </div>
              <button
                onClick={() => {
                  setActivePickerSlot(null);
                  setPickerSearch("");
                }}
                className="p-1 rounded-lg hover:bg-[#111827] text-[#8798ae] hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Campo de Busca */}
            <div className="relative mb-3">
              <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-[#8798ae]" />
              <input
                type="text"
                placeholder="Buscar canal por nome..."
                value={pickerSearch}
                onChange={(e) => setPickerSearch(e.target.value)}
                autoFocus
                className="w-full bg-[#111827] border border-[#273343] rounded-xl pl-9 pr-3 py-2 text-xs text-[#ebf4ff] placeholder-[#8798ae] focus:outline-none focus:border-[#0ea5e9]"
              />
            </div>

            {/* Lista de Canais */}
            <div className="flex-1 overflow-y-auto space-y-1.5 pr-1">
              {filteredPickerChannels.slice(0, 100).map((ch, idx) => (
                <div
                  key={ch.id || idx}
                  onClick={() => handleAssignChannel(activePickerSlot, ch)}
                  className="flex items-center justify-between p-2.5 rounded-xl bg-[#111827]/70 hover:bg-[#0ea5e9] text-[#cbd5e1] hover:text-white border border-transparent hover:border-[#0ea5e9] cursor-pointer transition-all group"
                >
                  <div className="flex items-center gap-3 min-w-0 flex-1 pr-2">
                    <ChannelLogo logoUrl={ch.logoUrl || ch.logo} channelName={ch.name} size="sm" />
                    <div className="truncate">
                      <div className="text-xs font-bold truncate group-hover:text-white leading-tight">
                        {ch.name}
                      </div>
                      <div className="text-[10px] text-[#8798ae] group-hover:text-white/80 truncate">
                        {ch.group || "Sem categoria"}
                      </div>
                    </div>
                  </div>

                  <span className="text-[11px] font-semibold opacity-0 group-hover:opacity-100 transition-opacity">
                    Selecionar
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
