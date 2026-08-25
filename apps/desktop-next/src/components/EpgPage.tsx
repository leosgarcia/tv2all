import React, { useState, useEffect, useMemo, useRef } from "react";
import { invoke } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import {
  Calendar,
  Clock,
  Search,
  Play,
  Pause,
  Square,
  Volume2,
  VolumeX,
  Maximize,
  RefreshCw,
  Tv,
  Radio,
  Loader2,
  AlertTriangle,
  ArrowLeft,
  Activity,
  History,
  CheckCircle2,
  Sparkles,
} from "lucide-react";
import {
  fetchCatalog,
  fetchShortEpg,
  buildCatchupUrl,
  syncEpg,
} from "../api";
import { Channel, EpgProgram } from "../types";
import { ChannelLogo } from "./ChannelLogo";
import { playResolvedStream, safePlaybackErrorMessage } from "../playback";

import { useProfile } from "../ProfileContext";

interface EpgPageProps {
  onNavigateSettings?: () => void;
}

export function EpgPage({ onNavigateSettings }: EpgPageProps) {
  const { activeProfile, activeProfileId, profiles } = useProfile();
  const [channels, setChannels] = useState<Channel[]>([]);
  const [selectedChannel, setSelectedChannel] = useState<Channel | null>(null);
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [selectedGroup, setSelectedGroup] = useState<string>("all");

  // Dados de EPG do canal selecionado
  const [epgPrograms, setEpgPrograms] = useState<EpgProgram[]>([]);
  const [loadingEpg, setLoadingEpg] = useState<boolean>(false);
  const [syncingXmltv, setSyncingXmltv] = useState<boolean>(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  // Player de Replay/Catch-up
  const [playingStream, setPlayingStream] = useState<{
    title: string;
    subtitle: string;
    url: string;
    isCatchup: boolean;
  } | null>(null);
  const [playerState, setPlayerState] = useState<string>("idle");
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [volume, setVolume] = useState<number>(86);
  const [aspectRatio, setAspectRatio] = useState<string>("Auto");
  const [osdFeedback, setOsdFeedback] = useState<string | null>(null);

  const videoAnchorRef = useRef<HTMLDivElement>(null);
  const feedbackTimerRef = useRef<any>(null);
  const lastRectRef = useRef<{ x: number; y: number; w: number; h: number } | null>(null);

  // Reage à mudança do perfil ativo carregando canais do catálogo
  useEffect(() => {
    async function loadCatalog() {
      if (activeProfile) {
        try {
          const res = await fetchCatalog(activeProfile.profile_id);
          setChannels(res.channels || []);
          if (res.channels && res.channels.length > 0) {
            setSelectedChannel(res.channels[0]);
          } else {
            setSelectedChannel(null);
          }
        } catch (err) {
          console.error("Erro ao carregar catálogo para EPG:", err);
        }
      } else {
        setChannels([]);
        setSelectedChannel(null);
      }
    }
    loadCatalog();
  }, [activeProfileId]);


  // Ao mudar de canal selecionado, busca o EPG
  useEffect(() => {
    if (!selectedChannel || !activeProfile) return;

    async function loadEpg() {
      setLoadingEpg(true);
      try {
        const streamId = selectedChannel?.stream_id || selectedChannel?.id || "";
        const progs = await fetchShortEpg(activeProfile!.profile_id, streamId);
        setEpgPrograms(progs);
      } catch (err) {
        console.error("Erro ao buscar EPG do canal:", err);
        setEpgPrograms([]);
      } finally {
        setLoadingEpg(false);
      }
    }

    loadEpg();
  }, [selectedChannel, activeProfileId]);

  // Grupos únicos de canais
  const categories = useMemo(() => {
    const set = new Set<string>();
    channels.forEach((c) => {
      if (c.group) set.add(c.group);
    });
    return ["all", ...Array.from(set).sort((a, b) => a.localeCompare(b, "pt-BR"))];
  }, [channels]);

  // Canais filtrados
  const filteredChannels = useMemo(() => {
    return channels.filter((c) => {
      const matchesSearch =
        !searchQuery.trim() || c.name.toLowerCase().includes(searchQuery.toLowerCase().trim());
      const matchesGroup = selectedGroup === "all" || c.group === selectedGroup;
      return matchesSearch && matchesGroup;
    });
  }, [channels, searchQuery, selectedGroup]);

  // Sincroniza XMLTV completo sob demanda
  async function handleSyncXmltv() {
    if (!activeProfile) return;
    setSyncingXmltv(true);
    setSyncMessage(null);
    try {
      const res = await syncEpg(activeProfile.profile_id);
      setSyncMessage(`EPG atualizado com sucesso (${res.programs} programas em ${res.channels} canais)`);
      setTimeout(() => setSyncMessage(null), 4000);
      // Recarrega o EPG do canal atual
      if (selectedChannel) {
        const streamId = selectedChannel.stream_id || selectedChannel.id;
        const progs = await fetchShortEpg(activeProfile.profile_id, streamId);
        setEpgPrograms(progs);
      }
    } catch (err: any) {
      setSyncMessage(`Erro na sincronização: ${err?.message || "Falha de rede"}`);
      setTimeout(() => setSyncMessage(null), 4000);
    } finally {
      setSyncingXmltv(false);
    }
  }


  // Reproduz programa ao vivo
  async function handlePlayLive(channel: Channel) {
    if (!channel.streamUrl && !channel.url) return;
    try {
      showFeedback(`Sintonizando ${channel.name} Ao Vivo...`);
      const target = await playResolvedStream({
        channelId: channel.name || channel.id,
        url: channel.streamUrl || channel.url!,
      });
      setPlayingStream({
        title: channel.name,
        subtitle: "Transmissão Ao Vivo",
        url: target.playbackUrl,
        isCatchup: false,
      });
      setPlayerState("playing");
    } catch (err) {
      showFeedback(safePlaybackErrorMessage("Falha ao sintonizar canal."));
    }
  }

  // Reproduz programa via Catch-up (Replay)
  async function handlePlayCatchup(channel: Channel, program: EpgProgram) {
    if (!channel.streamUrl && !channel.url) return;
    try {
      showFeedback(`Gerando URL de Replay para ${program.title}...`);
      const catchupUrl = await buildCatchupUrl(
        channel.streamUrl || channel.url!,
        program.start,
        7200
      );
      const target = await playResolvedStream({
        channelId: `${channel.name || channel.id}:catchup`,
        url: catchupUrl,
      });
      setPlayingStream({
        title: channel.name,
        subtitle: `Replay: ${program.title} (${program.start.slice(11, 16)} - ${program.stop.slice(11, 16)})`,
        url: target.playbackUrl,
        isCatchup: true,
      });
      setPlayerState("playing");
    } catch (err: any) {
      showFeedback(`Catch-up indisponível: ${err?.message || "Servidor não suporta timeshift"}`);
    }
  }

  // Sincroniza geometria do HWND com o vídeo nativo quando em reprodução
  useEffect(() => {
    if (!playingStream) return;

    function updateVideoRect() {
      if (!videoAnchorRef.current) return;
      const rect = videoAnchorRef.current.getBoundingClientRect();
      const scale = window.devicePixelRatio || 1;
      const x = Math.round(rect.x * scale);
      const y = Math.round(rect.y * scale);
      const width = Math.round(rect.width * scale);
      const height = Math.round(rect.height * scale);

      if (
        !lastRectRef.current ||
        lastRectRef.current.x !== x ||
        lastRectRef.current.y !== y ||
        lastRectRef.current.w !== width ||
        lastRectRef.current.h !== height
      ) {
        lastRectRef.current = { x, y, w: width, h: height };
        invoke("player_set_video_rect", { x, y, width, height }).catch(() => {});
      }
    }

    updateVideoRect();
    const interval = setInterval(updateVideoRect, 100);
    window.addEventListener("resize", updateVideoRect);
    return () => {
      clearInterval(interval);
      window.removeEventListener("resize", updateVideoRect);
    };
  }, [playingStream]);

  function showFeedback(msg: string) {
    setOsdFeedback(msg);
    if (feedbackTimerRef.current) clearTimeout(feedbackTimerRef.current);
    feedbackTimerRef.current = setTimeout(() => setOsdFeedback(null), 3000);
  }

  function handleTogglePause() {
    const next = playerState !== "paused";
    invoke("player_set_pause", { paused: next }).catch(console.error);
    setPlayerState(next ? "paused" : "playing");
    showFeedback(next ? "Pausado" : "Reproduzindo");
  }

  function handleStop() {
    invoke("player_stop").catch(console.error);
    setPlayerState("stopped");
    setPlayingStream(null);
  }

  function handleToggleMute() {
    const next = !isMuted;
    invoke("player_set_mute", { muted: next }).catch(console.error);
    setIsMuted(next);
    showFeedback(next ? "Mudo Ativado" : `Volume: ${volume}%`);
  }

  function handleVolumeChange(val: number) {
    const clamped = Math.max(0, Math.min(100, val));
    setVolume(clamped);
    if (isMuted && clamped > 0) setIsMuted(false);
    invoke("player_set_volume", { volume: clamped }).catch(console.error);
    showFeedback(`Volume: ${clamped}%`);
  }

  async function handleToggleFullscreen() {
    const win = getCurrentWindow();
    const isFull = await win.isFullscreen();
    await win.setFullscreen(!isFull);
  }

  const now = new Date();

  // Estado vazio se não houver fonte
  if (!activeProfileId || profiles.length === 0) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center bg-[#0f172a] text-[#ebf4ff] p-8 select-none">
        <div className="max-w-md w-full bg-[#111827] border border-[#273343] rounded-2xl p-8 text-center space-y-4 shadow-2xl">
          <div className="w-16 h-16 rounded-full bg-[#0ea5e9]/10 border border-[#0ea5e9]/30 flex items-center justify-center mx-auto text-[#0ea5e9]">
            <Calendar className="w-8 h-8" />
          </div>
          <h2 className="text-lg font-bold text-[#ebf4ff]">Nenhuma Fonte Conectada</h2>
          <p className="text-xs text-[#8798ae] leading-relaxed">
            Para visualizar a Grade de Programação (EPG) e reproduzir Replay/Catch-up, cadastre e selecione sua lista nas configurações.
          </p>
          <button
            onClick={onNavigateSettings}
            className="w-full py-2.5 px-4 bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-semibold rounded-xl text-xs transition-colors shadow-lg shadow-[#0ea5e9]/20"
          >
            Ir para Configurações de Fontes
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 flex flex-col bg-[#0b101d] text-[#ebf4ff] overflow-hidden select-none">
      {/* SE O PLAYER DE CATCHUP / EPG ESTIVER ATIVO */}
      {playingStream ? (
        <div className="flex-1 flex flex-col bg-black relative overflow-hidden">
          {/* Top Bar do Player */}
          <div className="bg-[#080d18] border-b border-[#273343] p-3 px-5 flex items-center justify-between z-20">
            <div className="flex items-center gap-3">
              <button
                onClick={handleStop}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#111827] hover:bg-[#1a2333] border border-[#273343] hover:border-[#0ea5e9] text-xs font-semibold text-[#cbd5e1] hover:text-white transition-all"
              >
                <ArrowLeft className="w-4 h-4 text-[#0ea5e9]" />
                <span>Voltar à Grade EPG</span>
              </button>
              <div>
                <h2 className="text-sm font-bold text-white">{playingStream.title}</h2>
                <p className="text-xs text-[#38bdf8] font-medium">{playingStream.subtitle}</p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span
                className={`px-2.5 py-0.5 rounded-lg text-[10px] font-bold uppercase tracking-wider ${
                  playingStream.isCatchup ? "bg-[#f59e0b] text-black" : "bg-[#0ea5e9] text-white"
                }`}
              >
                {playingStream.isCatchup ? "Catch-up Replay" : "Transmissão Ao Vivo"}
              </span>
            </div>
          </div>

          {/* Âncora de Vídeo Nativa */}
          <div
            ref={videoAnchorRef}
            id="native-epg-anchor"
            onDoubleClick={handleToggleFullscreen}
            className="flex-1 w-full relative bg-black min-h-[300px] cursor-pointer overflow-hidden"
          >
            {osdFeedback && (
              <div className="absolute top-6 left-1/2 -translate-x-1/2 px-4 py-2 bg-[#080d18]/90 backdrop-blur-md border border-[#0ea5e9]/50 text-[#38bdf8] text-sm font-semibold rounded-2xl shadow-2xl z-30 flex items-center gap-2 animate-fade-in font-sans">
                <Activity className="w-4 h-4 text-[#0ea5e9]" />
                <span>{osdFeedback}</span>
              </div>
            )}
          </div>

          {/* Barra de Controles Inferior */}
          <div className="bg-[#080d18] border-t border-[#273343] p-3 px-5 flex items-center justify-between gap-4 z-20 flex-shrink-0">
            <div className="flex items-center gap-2">
              <button
                onClick={handleTogglePause}
                className="p-2.5 rounded-xl bg-[#0ea5e9]/20 hover:bg-[#0ea5e9]/35 border border-[#0ea5e9]/40 text-[#38bdf8] transition-all"
                title={playerState === "paused" ? "Continuar" : "Pausar"}
              >
                {playerState === "paused" ? (
                  <Play className="w-4 h-4 fill-[#38bdf8]" />
                ) : (
                  <Pause className="w-4 h-4 fill-[#38bdf8]" />
                )}
              </button>

              <button
                onClick={handleStop}
                className="p-2 rounded-xl hover:bg-[#ef4444]/20 text-[#ef4444] transition-colors"
                title="Parar Reprodução"
              >
                <Square className="w-4 h-4 fill-[#ef4444]" />
              </button>
            </div>

            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2 bg-[#111827] px-3 py-1.5 rounded-xl border border-[#273343]">
                <button
                  onClick={handleToggleMute}
                  className="text-[#cbd5e1] hover:text-white transition-colors"
                >
                  {isMuted ? (
                    <VolumeX className="w-4 h-4 text-[#ef4444]" />
                  ) : (
                    <Volume2 className="w-4 h-4 text-white" />
                  )}
                </button>
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={isMuted ? 0 : volume}
                  onChange={(e) => handleVolumeChange(parseInt(e.target.value, 10))}
                  className="w-20 accent-[#0ea5e9] cursor-pointer h-1.5 bg-[#1f293d] rounded-lg"
                />
                <span className="text-[11px] font-mono font-bold text-[#8798ae] w-8 text-right">
                  {isMuted ? "0%" : `${volume}%`}
                </span>
              </div>

              <button
                onClick={handleToggleFullscreen}
                className="p-2 rounded-xl hover:bg-[#1a2333] text-[#cbd5e1] hover:text-white transition-colors"
                title="Tela Cheia"
              >
                <Maximize className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      ) : (
        /* GRADE EPG PRINCIPAL */
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Header Superior da Grade */}
          <div className="bg-[#080d18] border-b border-[#273343] p-4 px-6 flex items-center justify-between flex-wrap gap-4 flex-shrink-0">
            <div>
              <h1 className="text-xl font-bold flex items-center gap-2 text-white">
                <Calendar className="w-5 h-5 text-[#0ea5e9]" />
                Grade de Programação (EPG) & Catch-up Replay
              </h1>
              <p className="text-xs text-[#8798ae]">
                Consulte horários da grade em tempo real e reproduza programas anteriores suportados (Timeshift).
              </p>
            </div>

            <div className="flex items-center gap-3">
              {syncMessage && (
                <span className="text-xs font-semibold text-[#10b981] flex items-center gap-1 animate-fade-in">
                  <CheckCircle2 className="w-4 h-4 text-[#10b981]" />
                  {syncMessage}
                </span>
              )}

              <button
                onClick={handleSyncXmltv}
                disabled={syncingXmltv}
                className="flex items-center gap-2 px-4 py-2 rounded-xl bg-[#0ea5e9]/20 hover:bg-[#0ea5e9]/35 border border-[#0ea5e9]/40 text-[#38bdf8] text-xs font-bold transition-all disabled:opacity-50"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${syncingXmltv ? "animate-spin" : ""}`} />
                <span>{syncingXmltv ? "Sincronizando XMLTV..." : "Sincronizar EPG XMLTV"}</span>
              </button>
            </div>
          </div>

          {/* Corpo: Coluna de Canais | Programação Timeline */}
          <div className="flex-1 flex overflow-hidden">
            {/* Coluna 1: Lista de Canais */}
            <div className="w-80 bg-[#080d18] border-r border-[#273343] flex flex-col p-3 overflow-hidden flex-shrink-0">
              {/* Filtro de Categoria */}
              <div className="mb-2">
                <select
                  value={selectedGroup}
                  onChange={(e) => setSelectedGroup(e.target.value)}
                  className="w-full bg-[#111827] border border-[#273343] rounded-xl px-3 py-1.5 text-xs text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                >
                  <option value="all">Todas as Categorias ({channels.length})</option>
                  {categories.filter((c) => c !== "all").map((cat) => (
                    <option key={cat} value={cat}>
                      {cat}
                    </option>
                  ))}
                </select>
              </div>

              {/* Busca por Nome */}
              <div className="relative mb-3">
                <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-[#8798ae]" />
                <input
                  type="text"
                  placeholder="Filtrar canal..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  className="w-full bg-[#111827] border border-[#273343] rounded-xl pl-9 pr-3 py-1.5 text-xs text-[#ebf4ff] placeholder-[#8798ae] focus:outline-none focus:border-[#0ea5e9]"
                />
              </div>

              {/* Lista de Canais com Scroll */}
              <div className="flex-1 overflow-y-auto space-y-1 pr-1">
                {filteredChannels.map((ch, idx) => {
                  const isSel = selectedChannel?.id === ch.id || selectedChannel?.url === ch.url;
                  return (
                    <div
                      key={ch.id || idx}
                      onClick={() => setSelectedChannel(ch)}
                      className={`flex items-center gap-2.5 p-2 rounded-xl cursor-pointer transition-all ${
                        isSel
                          ? "bg-[#0ea5e9] text-white shadow-md shadow-[#0ea5e9]/20"
                          : "bg-[#111827]/70 hover:bg-[#111827] text-[#cbd5e1] border border-transparent hover:border-[#273343]"
                      }`}
                    >
                      <ChannelLogo logoUrl={ch.logoUrl || ch.logo} channelName={ch.name} size="sm" />
                      <div className="truncate flex-1">
                        <div className="text-xs font-bold truncate leading-tight">{ch.name}</div>
                        <div
                          className={`text-[10px] truncate ${
                            isSel ? "text-white/80" : "text-[#8798ae]"
                          }`}
                        >
                          {ch.group || "Sem categoria"}
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Coluna 2: Programação Detalhada do Canal Selecionado */}
            <div className="flex-1 flex flex-col p-6 overflow-y-auto bg-[#0f172a]">
              {selectedChannel ? (
                <div>
                  {/* Cabeçalho do Canal Selecionado */}
                  <div className="bg-[#080d18] border border-[#273343] rounded-2xl p-5 mb-6 flex items-center justify-between gap-4 flex-wrap shadow-xl">
                    <div className="flex items-center gap-4">
                      <ChannelLogo
                        logoUrl={selectedChannel.logoUrl || selectedChannel.logo}
                        channelName={selectedChannel.name}
                        size="lg"
                      />
                      <div>
                        <div className="flex items-center gap-2 mb-1">
                          <span className="px-2.5 py-0.5 rounded-lg bg-[#0ea5e9]/20 text-[#38bdf8] border border-[#0ea5e9]/40 text-[10px] font-bold uppercase">
                            {selectedChannel.group || "TV Ao Vivo"}
                          </span>
                        </div>
                        <h2 className="text-xl font-bold text-white leading-snug">
                          {selectedChannel.name}
                        </h2>
                      </div>
                    </div>

                    <button
                      onClick={() => handlePlayLive(selectedChannel)}
                      className="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-bold text-xs shadow-lg shadow-[#0ea5e9]/25 transition-all hover:scale-[1.02]"
                    >
                      <Play className="w-4 h-4 fill-white" />
                      <span>Sintonizar Canal Ao Vivo</span>
                    </button>
                  </div>

                  {/* Lista de Programas do Guia (Timeline) */}
                  <div className="space-y-3">
                    <div className="text-xs font-bold text-[#38bdf8] uppercase tracking-wider flex items-center gap-2">
                      <Clock className="w-4 h-4 text-[#0ea5e9]" />
                      <span>Linha do Tempo de Programas</span>
                    </div>

                    {loadingEpg ? (
                      <div className="flex flex-col items-center justify-center py-20 text-[#8798ae]">
                        <Loader2 className="w-8 h-8 text-[#0ea5e9] animate-spin mb-3" />
                        <span className="text-xs font-semibold text-white">Carregando guia do canal...</span>
                      </div>
                    ) : epgPrograms.length === 0 ? (
                      <div className="bg-[#080d18] border border-[#273343] rounded-2xl p-8 text-center text-[#8798ae]">
                        <Calendar className="w-12 h-12 text-[#273343] mx-auto mb-3" />
                        <div className="text-sm font-bold text-white">Nenhum programa listado para hoje</div>
                        <p className="text-xs text-[#8798ae] mt-1">
                          Clique em "Sincronizar EPG XMLTV" no topo para baixar o guia completo da fonte.
                        </p>
                      </div>
                    ) : (
                      epgPrograms.map((prog, idx) => {
                        const startDate = new Date(prog.start);
                        const stopDate = new Date(prog.stop);
                        const isLiveNow = now >= startDate && now <= stopDate;
                        const isPast = now > stopDate;

                        const startTimeStr = !isNaN(startDate.getTime())
                          ? startDate.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })
                          : prog.start.slice(11, 16);
                        const stopTimeStr = !isNaN(stopDate.getTime())
                          ? stopDate.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })
                          : prog.stop.slice(11, 16);

                        return (
                          <div
                            key={idx}
                            className={`p-4 rounded-2xl border transition-all flex items-start justify-between gap-4 ${
                              isLiveNow
                                ? "bg-[#0ea5e9]/10 border-[#0ea5e9] shadow-lg shadow-[#0ea5e9]/10"
                                : isPast
                                ? "bg-[#080d18] border-[#273343] hover:border-[#38bdf8]/50"
                                : "bg-[#080d18]/60 border-[#273343]/60 opacity-80"
                            }`}
                          >
                            <div className="min-w-0 flex-1">
                              <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                                <span
                                  className={`px-2.5 py-0.5 rounded-lg text-[10px] font-bold uppercase font-mono ${
                                    isLiveNow
                                      ? "bg-[#0ea5e9] text-white animate-pulse"
                                      : isPast
                                      ? "bg-[#1f293d] text-[#8798ae]"
                                      : "bg-[#111827] text-[#64748b]"
                                  }`}
                                >
                                  {isLiveNow ? "AO VIVO AGORA" : isPast ? "ENCERRADO" : "EM BREVE"}
                                </span>

                                <span className="text-xs font-mono font-bold text-[#38bdf8]">
                                  {startTimeStr} — {stopTimeStr}
                                </span>
                              </div>

                              <h3 className="text-sm font-bold text-white leading-snug">
                                {prog.title}
                              </h3>

                              {prog.description && (
                                <p className="text-xs text-[#94a3b8] mt-1 leading-relaxed">
                                  {prog.description}
                                </p>
                              )}
                            </div>

                            <div className="flex-shrink-0 pt-1">
                              {isLiveNow ? (
                                <button
                                  onClick={() => handlePlayLive(selectedChannel)}
                                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#0ea5e9] hover:bg-[#38bdf8] text-white text-xs font-bold transition-all shadow-md shadow-[#0ea5e9]/20"
                                >
                                  <Play className="w-3.5 h-3.5 fill-white" />
                                  <span>Assistir</span>
                                </button>
                              ) : isPast ? (
                                <button
                                  onClick={() => handlePlayCatchup(selectedChannel, prog)}
                                  className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#111827] hover:bg-[#1a2333] border border-[#273343] hover:border-[#0ea5e9] text-[#cbd5e1] hover:text-[#38bdf8] text-xs font-semibold transition-all"
                                  title="Assistir Replay deste programa (Catch-up / Timeshift)"
                                >
                                  <History className="w-3.5 h-3.5 text-[#f59e0b]" />
                                  <span>Replay</span>
                                </button>
                              ) : null}
                            </div>
                          </div>
                        );
                      })
                    )}
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center h-full text-[#8798ae]">
                  <Tv className="w-12 h-12 text-[#273343] mb-3" />
                  <div className="text-sm font-semibold text-white">Selecione um canal</div>
                  <div className="text-xs text-[#8798ae] mt-1">
                    Escolha um canal na barra lateral para visualizar o guia de programação e opções de replay.
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
