import React, { useState, useEffect, useRef, useMemo } from "react";
import { invoke } from "@tauri-apps/api/core";
import { listen } from "@tauri-apps/api/event";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { Channel, PlaybackTarget } from "../types";
import {
  AuthRequiredError,
  fetchCatalog,
  fetchFavorites,
  fetchSettings,
  reauthenticateProfile,
  toggleFavorite,
  fetchShortEpg,
  verifyParentalPin,
} from "../api";
import { ChannelLogo } from "./ChannelLogo";
import { useNativePlayerViewport } from "../hooks/useNativePlayerViewport";
import { playResolvedStream, safePlaybackErrorMessage } from "../playback";
import { categoryKey, computeCategories, filterChannels } from "../channelFilters";
import {
  Play,
  Pause,
  Square,
  SkipBack,
  SkipForward,
  Volume2,
  VolumeX,
  Maximize,
  Star,
  Search,
  Zap,
  Radio,
  Clock,
  RefreshCw,
  SlidersHorizontal,
  AlertTriangle,
  ShieldAlert,
  Lock,
  Unlock,
  Loader2,
  Activity,
  X,
  Tv,
  MessageSquare,
  Languages,
  Minimize2,
} from "lucide-react";

type PlayerStatusType =
  | "idle"
  | "creating"
  | "loading"
  | "loaded"
  | "playing"
  | "paused"
  | "stopped"
  | "ended"
  | "error"
  | "destroyed";

interface PlayerDiagnostics {
  dllFound: boolean;
  dllPath: string;
  hasHandle: boolean;
  initCode: number;
  lastLoadCode?: number;
  hwnd?: number;
  parentHwnd: number;
  hwndRect?: [number, number, number, number];
  state: string;
  lastEvent: string;
  lastError?: string;
  sanitizedPath?: string;
  mediaTitle?: string;
  coreIdle?: boolean;
  pausedForCache?: boolean;
  videoParams?: string;
  audioParams?: string;
  timePos?: number;
  duration?: number;
}

import { useProfile } from "../ProfileContext";

interface LiveTvPageProps {
  onNavigateSettings?: () => void;
}

export function LiveTvPage({ onNavigateSettings }: LiveTvPageProps) {
  const { activeProfileId, activeProfile, profiles, loading: loadingProfile } = useProfile();
  const [channels, setChannels] = useState<Channel[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [favorites, setFavorites] = useState<Set<string>>(new Set());

  const [currentChannel, setCurrentChannel] = useState<Channel | null>(null);
  const [playerState, setPlayerState] = useState<PlayerStatusType>("idle");
  const [playerErrorMessage, setPlayerErrorMessage] = useState<string | null>(null);
  const [epgNow, setEpgNow] = useState<string>("Programação ao vivo");
  const [epgDesc, setEpgDesc] = useState<string>("");
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [volume, setVolume] = useState<number>(86);
  const [zappingMs, setZappingMs] = useState<number | null>(null);
  const [zappingBuffer, setZappingBuffer] = useState<string>("");
  const [osdVisible, setOsdVisible] = useState<boolean>(true);
  const [loadingCatalog, setLoadingCatalog] = useState<boolean>(false);
  const [catalogStale, setCatalogStale] = useState<{ stale: boolean; error?: string }>({ stale: false });
  const [parentalUnlocked, setParentalUnlocked] = useState<boolean>(false);
  const [hasParentalPin, setHasParentalPin] = useState<boolean>(false);
  const [showParentalModal, setShowParentalModal] = useState<boolean>(false);
  const [parentalPin, setParentalPin] = useState<string>("");
  const [parentalError, setParentalError] = useState<string | null>(null);
  const [reauthOpen, setReauthOpen] = useState<boolean>(false);
  const [reauthPassword, setReauthPassword] = useState<string>("");
  const [reauthRemember, setReauthRemember] = useState<boolean>(false);
  const [reauthError, setReauthError] = useState<string | null>(null);
  const [pendingCatalogForce, setPendingCatalogForce] = useState<boolean>(false);

  // Modo Tela Cheia Real
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);

  // Controles estendidos do Player
  const [aspectRatio, setAspectRatio] = useState<string>("Auto");
  const [audioTrack, setAudioTrack] = useState<string>("Áudio");
  const [subtitleTrack, setSubtitleTrack] = useState<string>("SUB");
  const [osdFeedback, setOsdFeedback] = useState<string | null>(null);
  const feedbackTimerRef = useRef<any>(null);

  // Painel de diagnóstico
  const [showDiagnostics, setShowDiagnostics] = useState<boolean>(false);
  const [diagnosticsData, setDiagnosticsData] = useState<PlayerDiagnostics | null>(null);
  const [playbackTarget, setPlaybackTarget] = useState<PlaybackTarget | null>(null);

  const videoAnchorRef = useRef<HTMLDivElement>(null);
  const zappingTimerRef = useRef<any>(null);
  const osdTimerRef = useRef<any>(null);

  // 1. Escuta de eventos reais do libmpv via Tauri IPC
  useEffect(() => {
    let unlistenState: (() => void) | undefined;
    let unlistenFirstFrame: (() => void) | undefined;
    let unlistenLoaded: (() => void) | undefined;
    let unlistenPlaying: (() => void) | undefined;
    let unlistenError: (() => void) | undefined;

    async function setupListeners() {
      unlistenState = await listen<any>("player://state", (event) => {
        if (event.payload?.state) {
          setPlayerState(event.payload.state);
        }
      });

      unlistenLoaded = await listen<any>("player://loaded", () => {
        setPlayerState("loaded");
        setPlayerErrorMessage(null);
      });

      unlistenFirstFrame = await listen<any>("player://first-frame", (event) => {
        setPlayerState("playing");
        setPlayerErrorMessage(null);
        if (event.payload?.metrics?.firstFrameMs) {
          setZappingMs(event.payload.metrics.firstFrameMs);
        }
      });

      unlistenPlaying = await listen<any>("player://playing", (event) => {
        setPlayerState("playing");
        setPlayerErrorMessage(null);
        if (event.payload?.metrics?.zappingMs) {
          setZappingMs(event.payload.metrics.zappingMs);
        }
      });

      unlistenError = await listen<any>("player://error", (event) => {
        setPlayerState("error");
        setPlayerErrorMessage(event.payload?.message || "Falha na conexão do stream.");
      });
    }

    setupListeners();

    return () => {
      if (unlistenState) unlistenState();
      if (unlistenLoaded) unlistenLoaded();
      if (unlistenFirstFrame) unlistenFirstFrame();
      if (unlistenPlaying) unlistenPlaying();
      if (unlistenError) unlistenError();
    };
  }, []);

  // 2. Polling de diagnósticos quando o modal estiver visível
  useEffect(() => {
    if (!showDiagnostics) return;
    const interval = setInterval(async () => {
      try {
        const diag = await invoke<PlayerDiagnostics>("player_get_diagnostics");
        setDiagnosticsData(diag);
      } catch (err) {
        console.error("Erro ao buscar diagnósticos:", err);
      }
    }, 400);

    return () => clearInterval(interval);
  }, [showDiagnostics]);

  // 3. Inicializa player e favoritos
  useEffect(() => {
    async function init() {
      try {
        invoke("player_create").catch(() => {});
        const favs = await fetchFavorites();
        const settings = await fetchSettings();
        setFavorites(new Set(favs));
        setHasParentalPin(Boolean(settings.parental_pin_hash));
      } catch (err) {
        console.error("Erro ao inicializar favoritos:", err);
      }
    }
    init();

    return () => {
      invoke("player_stop").catch(() => {});
      invoke("player_destroy").catch(() => {});
    };
  }, []);

  // 4. Reage a mudanças do activeProfileId recarregando o catálogo
  useEffect(() => {
    if (activeProfileId) {
      setCurrentChannel(null);
      setSelectedCategory("all");
      setParentalUnlocked(false);
      loadChannelCatalog(activeProfileId, false, false);
    } else {
      setChannels([]);
      setCurrentChannel(null);
    }
  }, [activeProfileId]);


  // 4. Carrega catálogo da fonte
  async function loadChannelCatalog(profId: string, force = false, unlocked = parentalUnlocked) {
    if (!profId) return;
    setLoadingCatalog(true);
    setCatalogStale({ stale: false });
    try {
      const data = await fetchCatalog(profId, force, unlocked);
      setChannels(data.channels || []);
      if (data.stale) {
        setCatalogStale({ stale: true, error: data.error });
      }
    } catch (err) {
      if (err instanceof AuthRequiredError && activeProfile?.source_type === "xtream") {
        setPendingCatalogForce(force);
        setReauthOpen(true);
      } else {
        setCatalogStale({ stale: true, error: "Falha ao carregar catálogo" });
      }
    } finally {
      setLoadingCatalog(false);
    }
  }

  // 5. Categorias computadas em tempo real (com suporte a categorias compostas "A;B" ou "A/B")
  const computedCategories = useMemo(() => {
    return computeCategories(channels);
  }, [channels]);

  const favoriteCount = useMemo(() => {
    return channels.filter((ch) => favorites.has(ch.streamUrl || ch.url || "")).length;
  }, [channels, favorites]);

  // 6. Filtro combinado de canais por categoria e busca
  const filteredChannels = useMemo(() => {
    return filterChannels(channels, selectedCategory, searchQuery, favorites);
  }, [channels, selectedCategory, searchQuery, favorites]);



  useNativePlayerViewport({
    active: Boolean(currentChannel),
    anchorRef: videoAnchorRef,
    fullscreen: isFullscreen,
    fullscreenInsets: isFullscreen && osdVisible ? { bottom: 128 } : undefined,
    extraDeps: [osdVisible],
  });

  // 8. Reprodução de canal
  async function playChannel(ch: Channel) {
    const playUrl = ch.streamUrl || ch.url || "";
    if (!playUrl) return;

    setCurrentChannel(ch);
    setPlayerState("loading");
    setPlayerErrorMessage(null);
    setZappingMs(null);
    setEpgNow("Sincronizando guia...");
    setEpgDesc("");
    triggerOsd();

    try {
      const target = await playResolvedStream({
        channelId: ch.name || ch.id,
        url: playUrl,
      });
      setPlaybackTarget(target);

      if (activeProfileId && ch.epg_id) {
        fetchShortEpg(activeProfileId, ch.epg_id).then((progs) => {
          if (progs && progs.length > 0) {
            setEpgNow(progs[0].title);
            setEpgDesc(progs[0].description || "Sem sinopse disponível.");
          } else {
            setEpgNow("Programação ao vivo");
          }
        });
      } else {
        setEpgNow("Programação ao vivo");
      }

    } catch (err: any) {
      setPlayerState("error");
      setPlayerErrorMessage(safePlaybackErrorMessage("Falha ao iniciar reprodução."));
    }
  }

  async function handleUnlockParental(e: React.FormEvent) {
    e.preventDefault();
    if (!hasParentalPin) {
      setParentalError("Configure um PIN em Configurações > Segurança antes de desbloquear.");
      return;
    }
    try {
      const result = await verifyParentalPin(parentalPin);
      if (!result.ok) {
        setParentalError("PIN incorreto.");
        return;
      }
      setParentalUnlocked(true);
      setShowParentalModal(false);
      setParentalPin("");
      setParentalError(null);
      if (activeProfileId) {
        await loadChannelCatalog(activeProfileId, false, true);
      }
    } catch {
      setParentalError("Não foi possível validar o PIN.");
    }
  }

  async function handleRelockParental() {
    setParentalUnlocked(false);
    setSelectedCategory("all");
    if (activeProfileId) {
      await loadChannelCatalog(activeProfileId, false, false);
    }
  }

  async function handleSubmitReauth(e: React.FormEvent) {
    e.preventDefault();
    if (!activeProfileId || !reauthPassword.trim()) return;
    try {
      setReauthError(null);
      await reauthenticateProfile(activeProfileId, reauthPassword, reauthRemember);
      setReauthPassword("");
      setReauthOpen(false);
      await loadChannelCatalog(activeProfileId, pendingCatalogForce, parentalUnlocked);
    } catch {
      setReauthError("Senha inválida ou fonte indisponível.");
    }
  }

  async function handleToggleFavorite(channel: Channel) {
    const targetUrl = channel.streamUrl || channel.url || "";
    if (!targetUrl) return;

    try {
      const res = await toggleFavorite(targetUrl);
      setFavorites((prev) => {
        const next = new Set(prev);
        if (res.favorite) {
          next.add(targetUrl);
        } else {
          next.delete(targetUrl);
        }
        return next;
      });
    } catch (err) {
      console.error("Erro ao favoritar canal:", err);
    }
  }

  function handleStop() {
    invoke("player_stop").catch(console.error);
    setPlayerState("stopped");
    setCurrentChannel(null);
    setZappingMs(null);
  }

  function showFeedback(msg: string) {
    setOsdFeedback(msg);
    if (feedbackTimerRef.current) clearTimeout(feedbackTimerRef.current);
    feedbackTimerRef.current = setTimeout(() => setOsdFeedback(null), 2500);
    triggerOsd();
  }

  function handleTogglePause() {
    const next = playerState !== "paused";
    invoke("player_set_pause", { paused: next }).catch(console.error);
    setPlayerState(next ? "paused" : "playing");
    showFeedback(next ? "Pausado" : "Reproduzindo");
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
    if (isMuted && clamped > 0) {
      setIsMuted(false);
      invoke("player_set_mute", { muted: false }).catch(console.error);
    }
    invoke("player_set_volume", { volume: clamped }).catch(console.error);
    showFeedback(`Volume: ${clamped}%`);
  }

  async function handleCycleAspectRatio() {
    try {
      const newRatio = await invoke<string>("player_cycle_aspect_ratio");
      setAspectRatio(newRatio || "Auto");
      showFeedback(`Proporção: ${newRatio || "Auto"}`);
    } catch (err) {
      console.error("Erro ao alterar proporção:", err);
    }
  }

  async function handleCycleAudio() {
    try {
      const track = await invoke<string>("player_cycle_audio");
      setAudioTrack(track || "Áudio");
      showFeedback(`Faixa de Áudio: ${track}`);
    } catch (err) {
      console.error("Erro ao alternar áudio:", err);
    }
  }

  async function handleCycleSubtitles() {
    try {
      const sub = await invoke<string>("player_cycle_subtitle");
      setSubtitleTrack(sub || "SUB");
      showFeedback(`Legenda: ${sub}`);
    } catch (err) {
      console.error("Erro ao alternar legenda:", err);
    }
  }

  function handleNextChannel() {
    if (!currentChannel || filteredChannels.length === 0) return;
    const currIdx = filteredChannels.findIndex(
      (c) => (c.streamUrl || c.url) === (currentChannel.streamUrl || currentChannel.url)
    );
    const nextIdx = (currIdx + 1) % filteredChannels.length;
    playChannel(filteredChannels[nextIdx]);
  }

  function handlePrevChannel() {
    if (!currentChannel || filteredChannels.length === 0) return;
    const currIdx = filteredChannels.findIndex(
      (c) => (c.streamUrl || c.url) === (currentChannel.streamUrl || currentChannel.url)
    );
    const prevIdx = (currIdx - 1 + filteredChannels.length) % filteredChannels.length;
    playChannel(filteredChannels[prevIdx]);
  }

  async function enterFullscreen() {
    try {
      const win = getCurrentWindow();
      await win.setFullscreen(true);
      setIsFullscreen(true);
      showFeedback("Tela Cheia (Pressione ESC ou clique em Sair)");
      triggerOsd();
    } catch (err) {
      console.error("Erro ao entrar em tela cheia:", err);
    }
  }

  async function exitFullscreen() {
    try {
      const win = getCurrentWindow();
      await win.setFullscreen(false);
      setIsFullscreen(false);
      showFeedback("Modo Janela");
      triggerOsd();
    } catch (err) {
      console.error("Erro ao sair de tela cheia:", err);
    }
  }

  async function handleToggleFullscreen() {
    if (isFullscreen) {
      await exitFullscreen();
    } else {
      await enterFullscreen();
    }
  }

  function triggerOsd() {
    setOsdVisible(true);
    if (osdTimerRef.current) clearTimeout(osdTimerRef.current);
    osdTimerRef.current = setTimeout(() => setOsdVisible(false), 4000);
  }

  useEffect(() => {
    if (!isFullscreen || !currentChannel) return;

    let lastCursor: { x: number; y: number } | null = null;
    const interval = window.setInterval(async () => {
      try {
        const pos = await invoke<{ x: number; y: number }>("cursor_position");
        if (lastCursor && (pos.x !== lastCursor.x || pos.y !== lastCursor.y)) {
          triggerOsd();
        }
        lastCursor = pos;
      } catch {
        // O fallback de mousemove do React continua ativo se o comando nativo falhar.
      }
    }, 250);

    triggerOsd();
    return () => window.clearInterval(interval);
  }, [isFullscreen, currentChannel]);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if (e.target instanceof HTMLInputElement) return;

      if (e.key === "Escape") {
        if (isFullscreen) {
          e.preventDefault();
          exitFullscreen();
        }
        return;
      }

      if (e.key === "d" || e.key === "D") {
        setShowDiagnostics((prev) => !prev);
        return;
      }

      if (/^[0-9]$/.test(e.key)) {
        const nextBuf = zappingBuffer + e.key;
        setZappingBuffer(nextBuf);
        triggerOsd();

        if (zappingTimerRef.current) clearTimeout(zappingTimerRef.current);
        zappingTimerRef.current = setTimeout(() => {
          const num = parseInt(nextBuf, 10);
          const targetIndex = num - 1;
          if (targetIndex >= 0 && targetIndex < filteredChannels.length) {
            playChannel(filteredChannels[targetIndex]);
          }
          setZappingBuffer("");
        }, 1200);
        return;
      }

      if (e.code === "Space") {
        e.preventDefault();
        handleTogglePause();
      } else if (e.key === "m" || e.key === "M") {
        handleToggleMute();
      } else if (e.key === "s" || e.key === "S") {
        handleStop();
      } else if (e.key === "a" || e.key === "A") {
        handleCycleAspectRatio();
      } else if (e.key === "+" || e.key === "=") {
        handleVolumeChange(volume + 5);
      } else if (e.key === "-" || e.key === "_") {
        handleVolumeChange(volume - 5);
      } else if (e.key === "PageDown" || e.key === "ArrowDown") {
        e.preventDefault();
        handleNextChannel();
      } else if (e.key === "PageUp" || e.key === "ArrowUp") {
        e.preventDefault();
        handlePrevChannel();
      } else if (e.key === "F11" || e.key === "f" || e.key === "F") {
        handleToggleFullscreen();
      } else if (e.key === "F5") {
        if (currentChannel) {
          e.preventDefault();
          handleToggleFavorite(currentChannel);
        }
      }
    }

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [filteredChannels, currentChannel, playerState, isMuted, volume, zappingBuffer, aspectRatio, isFullscreen]);

  const isPlayerActive = playerState === "playing" || playerState === "paused" || playerState === "loaded" || playerState === "loading";

  {/* ======================= MODO TELA CHEIA (FULLSCREEN REAL) ======================= */}
  if (isFullscreen) {
    return (
      <div
        className="fixed inset-0 z-50 w-screen h-screen bg-black select-none overflow-hidden"
        onMouseMove={triggerOsd}
      >
        {/* 1. Âncora de Vídeo 100% Fullscreen Real (0 a 1080px sem margens) */}
        <div
          ref={videoAnchorRef}
          id="native-video-anchor"
          onDoubleClick={exitFullscreen}
          className="absolute inset-0 w-full h-full bg-black cursor-pointer overflow-hidden"
        >
          {/* Feedback Toast Centralizado */}
          {osdFeedback && (
            <div className="absolute top-8 left-1/2 -translate-x-1/2 px-5 py-2.5 bg-[#080d18]/90 backdrop-blur-md border border-[#0ea5e9]/50 text-[#38bdf8] text-sm font-semibold rounded-2xl shadow-2xl z-30 flex items-center gap-2 animate-fade-in font-sans">
              <Activity className="w-4 h-4 text-[#0ea5e9]" />
              <span>{osdFeedback}</span>
            </div>
          )}

          {/* Zapping Numérico */}
          {zappingBuffer && (
            <div className="absolute top-8 left-8 px-5 py-2.5 bg-[#0ea5e9] text-white text-3xl font-bold rounded-xl shadow-2xl animate-bounce z-30 font-mono">
              Canal: {zappingBuffer}
            </div>
          )}
        </div>

        {/* 2. Botão Flutuante de Saída Rápida de Tela Cheia no Topo Direito (some após inatividade) */}
        {osdVisible && (
          <div className="absolute top-6 right-6 z-40 flex items-center gap-2 animate-fade-in pointer-events-auto">
            <button
              onClick={(e) => {
                e.stopPropagation();
                exitFullscreen();
              }}
              className="flex items-center gap-2 px-4 py-2 rounded-2xl bg-[#080d18]/95 hover:bg-[#0ea5e9] border border-[#273343] hover:border-[#38bdf8] text-[#cbd5e1] hover:text-white text-xs font-bold shadow-2xl backdrop-blur-xl transition-all cursor-pointer"
              title="Sair de Tela Cheia (ESC / F)"
            >
              <Minimize2 className="w-4 h-4 text-[#0ea5e9]" />
              <span>Sair de Tela Cheia (ESC)</span>
            </button>
          </div>
        )}

        {/* 3. Barra Inferior OSD Flutuante (some após 4s de inatividade do mouse) */}
        {osdVisible && (
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-40 max-w-5xl w-[92%] bg-[#080d18]/95 backdrop-blur-xl border border-[#273343] p-3 px-4 rounded-3xl select-none flex flex-col xl:flex-row xl:items-center xl:justify-between gap-3 xl:gap-5 shadow-2xl animate-fade-in transition-all pointer-events-auto">
            {/* Info do Canal e EPG */}
            <div className="min-w-0 w-full xl:flex-1">
              <div className="flex items-center gap-2 mb-0.5 flex-wrap">
                <span
                  className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                    playerState === "playing"
                      ? "bg-[#0ea5e9] text-white"
                      : playerState === "paused"
                      ? "bg-[#f59e0b] text-black"
                      : "bg-[#273343] text-[#8798ae]"
                  }`}
                >
                  {playerState === "playing" ? "AO VIVO (HW+)" : playerState === "paused" ? "PAUSADO" : "CONECTANDO..."}
                </span>
                {zappingMs !== null && playerState === "playing" && (
                  <span className="flex items-center gap-1 text-[11px] text-[#38bdf8] font-mono">
                    <Zap className="w-3 h-3 text-[#38bdf8]" />
                    {zappingMs} ms
                  </span>
                )}
                <span className="text-[11px] text-[#8798ae] font-mono">Tela: {aspectRatio}</span>
              </div>
              <h2 className="text-base font-bold text-white truncate">{currentChannel?.name}</h2>
              <div className="flex items-center gap-2 text-xs text-[#cbd5e1]">
                <Clock className="w-3.5 h-3.5 text-[#38bdf8] flex-shrink-0" />
                <span className="font-semibold truncate">{epgNow}</span>
              </div>
            </div>

            {/* Controles de Mídia */}
            <div className="w-full xl:w-auto flex items-center justify-center xl:justify-end gap-1.5 bg-[#0b101d] border border-[#273343] p-2 px-3 rounded-2xl shadow-xl flex-wrap">
              {/* Canal Anterior */}
              <button
                onClick={handlePrevChannel}
                disabled={!currentChannel}
                className="p-2 rounded-xl hover:bg-[#1a2333] text-[#cbd5e1] hover:text-white transition-colors disabled:opacity-30 flex-shrink-0"
                title="Canal Anterior (PageUp)"
              >
                <SkipBack className="w-4 h-4" />
              </button>

              {/* Play / Pause */}
              <button
                onClick={handleTogglePause}
                disabled={playerState !== "playing" && playerState !== "paused"}
                className={`p-2.5 rounded-xl border transition-all flex-shrink-0 ${
                  playerState === "paused"
                    ? "bg-amber-500/25 border-amber-500/60 text-amber-400 ring-2 ring-amber-500/30 animate-pulse"
                    : "bg-[#0ea5e9]/25 border-[#0ea5e9]/60 text-[#38bdf8] ring-2 ring-[#0ea5e9]/30"
                }`}
                title={playerState === "paused" ? "Continuar (Espaço)" : "Pausar (Espaço)"}
              >
                {playerState === "paused" ? (
                  <Play className="w-4 h-4 fill-[#f59e0b]" />
                ) : (
                  <Pause className="w-4 h-4 fill-[#38bdf8]" />
                )}
              </button>

              {/* Stop */}
              <button
                onClick={handleStop}
                className="p-2 rounded-xl hover:bg-[#ef4444]/25 hover:border-[#ef4444]/50 text-[#ef4444] transition-colors flex-shrink-0"
                title="Parar Reprodução (S)"
              >
                <Square className="w-4 h-4 fill-[#ef4444]" />
              </button>

              {/* Próximo Canal */}
              <button
                onClick={handleNextChannel}
                disabled={!currentChannel}
                className="p-2 rounded-xl hover:bg-[#1a2333] text-[#cbd5e1] hover:text-white transition-colors disabled:opacity-30 flex-shrink-0"
                title="Próximo Canal (PageDown)"
              >
                <SkipForward className="w-4 h-4" />
              </button>

              <div className="h-5 w-px bg-[#273343] mx-1" />

              {/* Mute */}
              <button
                onClick={handleToggleMute}
                className={`p-2 rounded-xl border transition-all flex-shrink-0 ${
                  isMuted
                    ? "bg-red-500/25 border-red-500/60 text-red-400 ring-2 ring-red-500/30"
                    : "hover:bg-[#1a2333] border-transparent text-[#cbd5e1] hover:text-white"
                }`}
                title={isMuted ? "Desativar Mudo (M)" : "Ativar Mudo (M)"}
              >
                {isMuted ? <VolumeX className="w-4 h-4 text-[#ef4444]" /> : <Volume2 className="w-4 h-4 text-white" />}
              </button>

              <div className="flex items-center gap-1.5 flex-shrink-0">
                <input
                  type="range"
                  min="0"
                  max="100"
                  value={isMuted ? 0 : volume}
                  onChange={(e) => handleVolumeChange(parseInt(e.target.value, 10))}
                  className="w-16 xl:w-20 accent-[#0ea5e9] cursor-pointer h-1.5 bg-[#1f293d] rounded-lg"
                />
                <span className="text-[10px] font-mono font-bold text-[#8798ae] w-8 text-right">
                  {isMuted ? "0%" : `${volume}%`}
                </span>
              </div>

              <div className="h-5 w-px bg-[#273343] mx-1" />

              {/* Proporção de Tela */}
              <button
                onClick={handleCycleAspectRatio}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-[#0ea5e9]/15 border border-[#0ea5e9]/50 text-xs font-semibold text-[#38bdf8] hover:bg-[#0ea5e9]/25 transition-all flex-shrink-0"
                title="Alternar Proporção (A)"
              >
                <Tv className="w-3.5 h-3.5 text-[#0ea5e9]" />
                <span className="text-[11px] font-mono">{aspectRatio}</span>
              </button>

              {/* Áudio */}
              <button
                onClick={handleCycleAudio}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl bg-[#0ea5e9]/15 border border-[#0ea5e9]/50 text-xs font-semibold text-[#38bdf8] hover:bg-[#0ea5e9]/25 transition-all flex-shrink-0"
                title="Alternar Áudio"
              >
                <Languages className="w-3.5 h-3.5 text-[#0ea5e9]" />
                <span className="text-[11px]">ÁUDIO</span>
              </button>

              {/* Legendas */}
              <button
                onClick={handleCycleSubtitles}
                className={`flex items-center gap-1 px-2.5 py-1.5 rounded-xl border text-xs font-semibold transition-all flex-shrink-0 ${
                  subtitleTrack !== "SUB" && subtitleTrack !== "Desativada"
                    ? "bg-[#10b981]/25 border-[#10b981]/60 text-[#10b981] ring-2 ring-[#10b981]/30"
                    : "border-[#273343] text-[#cbd5e1] hover:text-[#38bdf8]"
                }`}
                title="Alternar Legendas"
              >
                <MessageSquare className="w-3.5 h-3.5 text-[#0ea5e9]" />
                <span className="text-[11px]">SUB</span>
              </button>
            </div>
          </div>
        )}
      </div>
    );
  }

  // Estado vazio quando nenhuma fonte está cadastrada
  if (!loadingProfile && (!activeProfileId || profiles.length === 0)) {
    return (
      <div className="flex-1 flex flex-col items-center justify-center bg-[#0f172a] text-[#ebf4ff] p-8 select-none">
        <div className="max-w-md w-full bg-[#111827] border border-[#273343] rounded-2xl p-8 text-center space-y-4 shadow-2xl">
          <div className="w-16 h-16 rounded-full bg-[#0ea5e9]/10 border border-[#0ea5e9]/30 flex items-center justify-center mx-auto text-[#0ea5e9]">
            <Tv className="w-8 h-8" />
          </div>
          <h2 className="text-lg font-bold text-[#ebf4ff]">Nenhuma Fonte Conectada</h2>
          <p className="text-xs text-[#8798ae] leading-relaxed">
            Para assistir à TV Ao Vivo, cadastre sua lista M3U, Xtream Codes ou Stalker Portal nas configurações.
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
    <div className="flex-1 flex flex-col bg-[#0f172a] text-[#ebf4ff] overflow-hidden select-none relative" onMouseMove={triggerOsd}>
      {/* Banner de aviso quando catálogo estiver em fallback offline */}
      {catalogStale.stale && (
        <div className="bg-amber-950/80 border-b border-amber-500/40 px-3 py-1 text-[11px] text-amber-200 flex items-center justify-between gap-2 z-20 flex-shrink-0">
          <span className="flex items-center gap-1.5 truncate">
            <AlertTriangle className="w-3.5 h-3.5 text-amber-400 flex-shrink-0" />
            <strong>Lista em modo offline</strong> — servidor indisponível ({catalogStale.error?.slice(0, 80)}).
            Exibindo canais do último cache salvo.
          </span>
          <button
            onClick={() => activeProfileId && loadChannelCatalog(activeProfileId, true, parentalUnlocked)}
            className="flex-shrink-0 px-2 py-0.5 rounded bg-amber-700/50 hover:bg-amber-600/60 text-amber-200 transition-colors"
          >
            Tentar novamente
          </button>
        </div>
      )}

      <div className="flex-1 flex min-w-0 overflow-hidden">
        {/* Coluna 1: Categorias Reais */}
        <div className="w-56 min-w-[200px] bg-[#080d18] border-r border-[#273343] flex flex-col p-2 select-none flex-shrink-0">
          <div className="flex items-center justify-between px-2 py-2 text-xs font-bold text-[#8798ae] uppercase tracking-wider">
            <span className="flex items-center gap-1.5">
              <SlidersHorizontal className="w-3.5 h-3.5 text-[#0ea5e9]" />
              Categorias
            </span>
          <button
            onClick={() => activeProfileId && loadChannelCatalog(activeProfileId, true, parentalUnlocked)}
              className="p-1 rounded hover:bg-[#111827] text-[#8798ae] hover:text-[#38bdf8] transition-colors"
              title="Atualizar lista da fonte"
              aria-label="Atualizar categorias e canais"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loadingCatalog ? "animate-spin text-[#0ea5e9]" : ""}`} />
            </button>

          </div>

          <div className="flex-1 overflow-y-auto space-y-0.5 pr-1">
            <button
              onClick={() => setSelectedCategory("all")}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                selectedCategory === "all"
                  ? "bg-[#0ea5e9]/15 text-[#38bdf8] font-bold border border-[#0ea5e9]/40 shadow-sm"
                  : "text-[#8798ae] hover:bg-[#111827] hover:text-[#ebf4ff] border border-transparent"
              }`}
            >
              <span className="truncate pr-2">Todos os Canais</span>
              <span className="text-[10px] px-1.5 py-0.5 bg-[#111827] rounded-md text-[#8798ae] font-mono flex-shrink-0">
                {channels.length}
              </span>
            </button>

            <button
              onClick={() => setSelectedCategory("favorites")}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                selectedCategory === "favorites"
                  ? "bg-[#f59e0b]/15 text-[#f59e0b] font-bold border border-[#f59e0b]/40 shadow-sm"
                  : "text-[#8798ae] hover:bg-[#111827] hover:text-[#ebf4ff] border border-transparent"
              }`}
            >
              <span className="flex items-center gap-1.5 truncate pr-2">
                <Star className="w-3.5 h-3.5 fill-[#f59e0b] text-[#f59e0b]" />
                Favoritos
              </span>
              <span className="text-[10px] px-1.5 py-0.5 bg-[#111827] rounded-md text-[#8798ae] font-mono flex-shrink-0">
                {favorites.size}
              </span>
            </button>

            <button
              onClick={parentalUnlocked ? handleRelockParental : () => setShowParentalModal(true)}
              className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                parentalUnlocked
                  ? "bg-[#10b981]/15 text-[#58d38e] border border-[#10b981]/35"
                  : "text-[#8798ae] hover:bg-[#111827] hover:text-[#ebf4ff] border border-transparent"
              }`}
            >
              <span className="flex items-center gap-1.5 truncate pr-2">
                {parentalUnlocked ? <Unlock className="w-3.5 h-3.5" /> : <Lock className="w-3.5 h-3.5" />}
                {parentalUnlocked ? "Bloquear adulto" : "Desbloquear +18"}
              </span>
            </button>

            <div className="h-px bg-[#273343] my-1" />

            {computedCategories.map((cat: { name: string; count: number }) => {
              const catId = categoryKey(cat.name);
              const isSelected = selectedCategory === catId;
              return (
                <button
                  key={catId}
                  onClick={() => setSelectedCategory(catId)}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-lg text-xs font-medium transition-all ${
                    isSelected
                      ? "bg-[#0ea5e9]/15 text-[#38bdf8] font-bold border border-[#0ea5e9]/40 shadow-sm"
                      : "text-[#8798ae] hover:bg-[#111827] hover:text-[#ebf4ff] border border-transparent"
                  }`}
                >
                  <span className="truncate pr-2">{cat.name}</span>
                  <span className="text-[10px] px-1.5 py-0.5 bg-[#111827] rounded-md text-[#8798ae] font-mono flex-shrink-0">
                    {cat.count}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Coluna 2: Lista de Canais */}
        <div className="w-80 min-w-[260px] bg-[#0b101d] border-r border-[#273343] flex flex-col p-2 select-none flex-shrink-0">
          <div className="relative mb-2">
            <Search className="w-3.5 h-3.5 absolute left-3 top-2.5 text-[#8798ae]" />
            <input
              type="text"
              placeholder="Buscar canal por nome..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-[#111827] border border-[#273343] rounded-lg pl-8 pr-3 py-1.5 text-xs text-[#ebf4ff] placeholder-[#8798ae] focus:outline-none focus:border-[#0ea5e9] transition-colors"
            />
          </div>

          <div className="flex-1 overflow-y-auto space-y-1 pr-1">
            {filteredChannels.map((ch, idx) => {
              const chUrl = ch.streamUrl || ch.url || "";
              const isCur =
                currentChannel &&
                (currentChannel.streamUrl || currentChannel.url) === chUrl;
              const isFav = favorites.has(chUrl);

              return (
                <div
                  key={chUrl || `${ch.id || ch.name}-${idx}`}
                  onClick={() => playChannel(ch)}
                  className={`group flex items-center justify-between p-2 rounded-xl cursor-pointer transition-all ${
                    isCur
                      ? "bg-[#0ea5e9] text-white shadow-md shadow-[#0ea5e9]/20"
                      : "bg-[#111827]/70 hover:bg-[#111827] text-[#ebf4ff] border border-transparent hover:border-[#273343]"
                  }`}
                >
                  <div className="flex items-center gap-2.5 truncate flex-1 pr-2">
                    <ChannelLogo
                      logoUrl={ch.logoUrl || ch.logo}
                      channelName={ch.name}
                      size="md"
                    />

                    <div className="truncate flex-1">
                      <div className="text-xs font-semibold truncate leading-snug">
                        {ch.name}
                      </div>
                      <div
                        className={`text-[10px] truncate ${
                          isCur ? "text-white/80" : "text-[#8798ae]"
                        }`}
                      >
                        {ch.group || "Sem categoria"}
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleToggleFavorite(ch);
                    }}
                    className={`p-1.5 rounded-lg transition-colors ${
                      isFav
                        ? "text-[#f59e0b]"
                        : "text-[#8798ae] hover:text-[#f59e0b] opacity-40 group-hover:opacity-100"
                    }`}
                    title={isFav ? "Remover dos favoritos (F5)" : "Adicionar aos favoritos (F5)"}
                    aria-label={isFav ? "Remover favorito" : "Favoritar"}
                  >
                    <Star className={`w-3.5 h-3.5 ${isFav ? "fill-[#f59e0b]" : ""}`} />
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        {/* Coluna 3: Player Area */}
        <div className="flex-1 min-w-0 flex flex-col relative bg-black overflow-hidden">
          {/* Botão Discreto de Diagnóstico */}
          <button
            onClick={() => setShowDiagnostics((prev) => !prev)}
            className={`absolute top-4 right-4 z-40 p-2 rounded-xl backdrop-blur border transition-all text-xs font-semibold flex items-center gap-1.5 ${
              showDiagnostics
                ? "bg-[#0ea5e9] text-white border-[#38bdf8] shadow-lg shadow-[#0ea5e9]/30"
                : "bg-[#080d18]/80 text-[#8798ae] hover:text-white border-[#273343] hover:border-[#0ea5e9]"
            }`}
            title="Abrir/Fechar Diagnóstico do Player (Atalho: D)"
          >
            <Activity className="w-3.5 h-3.5" />
            <span>Diag</span>
          </button>

          {showParentalModal && (
            <div className="absolute inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
              <form
                onSubmit={handleUnlockParental}
                className="w-full max-w-sm bg-[#080d18] border border-[#273343] rounded-2xl p-5 shadow-2xl space-y-4"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-bold text-white">
                    <Lock className="w-4 h-4 text-[#0ea5e9]" />
                    Desbloquear conteúdo adulto
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setShowParentalModal(false);
                      setParentalPin("");
                      setParentalError(null);
                    }}
                    className="p-1 rounded-lg text-[#8798ae] hover:bg-[#111827] hover:text-white"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
                <p className="text-xs text-[#8798ae]">
                  O desbloqueio vale apenas durante esta sessão. Use o botão de bloqueio para ocultar novamente.
                </p>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={12}
                  value={parentalPin}
                  onChange={(e) => {
                    setParentalPin(e.target.value);
                    setParentalError(null);
                  }}
                  placeholder="PIN"
                  className="w-full bg-[#111827] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] tracking-widest text-center focus:outline-none focus:border-[#0ea5e9]"
                />
                {parentalError && <div className="text-xs text-[#fca5a5]">{parentalError}</div>}
                <button
                  type="submit"
                  className="w-full bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-semibold py-2.5 rounded-lg transition-colors"
                >
                  Desbloquear nesta sessão
                </button>
              </form>
            </div>
          )}

          {reauthOpen && (
            <div className="absolute inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
              <form
                onSubmit={handleSubmitReauth}
                className="w-full max-w-sm bg-[#080d18] border border-[#273343] rounded-2xl p-5 shadow-2xl space-y-4"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-sm font-bold text-white">
                    <ShieldAlert className="w-4 h-4 text-[#0ea5e9]" />
                    Reautenticar fonte Xtream
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      setReauthOpen(false);
                      setReauthPassword("");
                      setReauthError(null);
                    }}
                    className="p-1 rounded-lg text-[#8798ae] hover:bg-[#111827] hover:text-white"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
                <p className="text-xs text-[#8798ae]">
                  Informe novamente a senha da fonte ativa para recarregar o catálogo.
                </p>
                <input
                  type="password"
                  value={reauthPassword}
                  onChange={(e) => {
                    setReauthPassword(e.target.value);
                    setReauthError(null);
                  }}
                  placeholder="Senha"
                  className="w-full bg-[#111827] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                />
                <label className="flex items-center gap-2 text-xs text-[#cbd5e1]">
                  <input
                    type="checkbox"
                    checked={reauthRemember}
                    onChange={(e) => setReauthRemember(e.target.checked)}
                    className="accent-[#0ea5e9]"
                  />
                  Lembrar senha neste dispositivo quando o cofre seguro estiver disponível
                </label>
                {reauthError && <div className="text-xs text-[#fca5a5]">{reauthError}</div>}
                <button
                  type="submit"
                  className="w-full bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-semibold py-2.5 rounded-lg transition-colors"
                >
                  Reautenticar e recarregar
                </button>
              </form>
            </div>
          )}

          {/* Modal Flutuante de Diagnóstico */}
          {showDiagnostics && (
            <div className="absolute top-14 right-4 z-40 w-96 max-h-[85%] bg-[#080d18]/95 backdrop-blur-md border border-[#273343] rounded-2xl p-4 shadow-2xl overflow-y-auto text-xs text-[#cbd5e1] font-mono">
              <div className="flex items-center justify-between pb-2 border-b border-[#273343] mb-3">
                <span className="font-bold text-[#38bdf8] flex items-center gap-1.5 font-sans">
                  <Activity className="w-4 h-4 text-[#0ea5e9]" />
                  Diagnóstico libmpv Nativo
                </span>
                <button
                  onClick={() => setShowDiagnostics(false)}
                  className="p-1 rounded hover:bg-[#111827] text-[#8798ae] hover:text-white"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="space-y-1.5">
                <div>
                  <span className="text-[#8798ae]">DLL Runtime:</span>{" "}
                  <span className={diagnosticsData?.dllFound ? "text-[#10b981]" : "text-[#ef4444]"}>
                    {diagnosticsData?.dllFound ? `OK (${diagnosticsData?.dllPath})` : "NÃO ENCONTRADA"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Mpv Handle:</span>{" "}
                  <span className={diagnosticsData?.hasHandle ? "text-[#10b981]" : "text-[#ef4444]"}>
                    {diagnosticsData?.hasHandle ? "Ativo" : "Nulo"} (init: {diagnosticsData?.initCode})
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">HWND Win32:</span>{" "}
                  <span className="text-white">
                    {diagnosticsData?.hwnd ? `0x${diagnosticsData.hwnd.toString(16)}` : "Nenhum"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Parent HWND:</span>{" "}
                  <span className="text-white">
                    0x{diagnosticsData?.parentHwnd ? diagnosticsData.parentHwnd.toString(16) : "0"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Geometria HWND:</span>{" "}
                  <span className="text-white">
                    {diagnosticsData?.hwndRect
                      ? `[x:${diagnosticsData.hwndRect[0]}, y:${diagnosticsData.hwndRect[1]}, w:${diagnosticsData.hwndRect[2]}, h:${diagnosticsData.hwndRect[3]}]`
                      : "—"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Estado Real:</span>{" "}
                  <span className="text-[#38bdf8] font-bold uppercase">{diagnosticsData?.state}</span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Último Evento:</span>{" "}
                  <span className="text-white">{diagnosticsData?.lastEvent}</span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Core Idle:</span>{" "}
                  <span className={diagnosticsData?.coreIdle ? "text-[#f59e0b]" : "text-[#10b981]"}>
                    {diagnosticsData?.coreIdle === true ? "yes (ocioso)" : diagnosticsData?.coreIdle === false ? "no (reproduzindo)" : "—"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Time-Pos:</span>{" "}
                  <span className="text-[#10b981] font-bold">
                    {diagnosticsData?.timePos !== undefined && diagnosticsData?.timePos !== null
                      ? `${diagnosticsData.timePos.toFixed(2)} s`
                      : "—"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Vídeo Params:</span>{" "}
                  <span className="text-[10px] break-all text-[#94a3b8]">
                    {diagnosticsData?.videoParams || "nenhum frame decodificado"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Áudio Params:</span>{" "}
                  <span className="text-[10px] break-all text-[#94a3b8]">
                    {diagnosticsData?.audioParams || "nenhum áudio decodificado"}
                  </span>
                </div>
                <div>
                  <span className="text-[#8798ae]">Path Sanitizado:</span>{" "}
                  <span className="text-[10px] break-all text-[#38bdf8]">
                    {diagnosticsData?.sanitizedPath || "—"}
                  </span>
                </div>

                {/* Seção Conectividade e DNS */}
                <div className="pt-2 mt-2 border-t border-[#273343] space-y-1">
                  <div className="text-[#38bdf8] font-bold font-sans text-[11px] pb-1">
                    Conectividade & DNS
                  </div>
                  <div>
                    <span className="text-[#8798ae]">Modo DNS:</span>{" "}
                    <span className="text-white uppercase font-bold">{playbackTarget?.dnsMode || "system"}</span>
                  </div>
                  <div>
                    <span className="text-[#8798ae]">Host Lógico:</span>{" "}
                    <span className="text-[#38bdf8]">{playbackTarget?.logicalHost || "—"}</span>
                  </div>
                  <div>
                    <span className="text-[#8798ae]">Esquema:</span>{" "}
                    <span className="text-white uppercase">{playbackTarget?.originalScheme || "—"}</span>
                  </div>
                  <div>
                    <span className="text-[#8798ae]">Resolução DNS:</span>{" "}
                    <span className={playbackTarget?.dnsResolved ? "text-[#10b981]" : "text-[#8798ae]"}>
                      {playbackTarget?.dnsResolved ? "Resolvido com sucesso" : "DNS do Sistema / Padrão"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#8798ae]">Família IP:</span>{" "}
                    <span className="text-white">{playbackTarget?.ipFamily || "—"}</span>
                  </div>
                  <div>
                    <span className="text-[#8798ae]">DNS Custom Aplicado:</span>{" "}
                    <span className={playbackTarget?.customDnsApplied ? "text-[#10b981] font-bold" : "text-[#8798ae]"}>
                      {playbackTarget?.customDnsApplied ? "SIM (Header Host Ativo)" : "NÃO"}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#8798ae]">IP Mascarado:</span>{" "}
                    <span className="text-[#94a3b8] font-mono">{playbackTarget?.resolvedIp || "—"}</span>
                  </div>
                  <div>
                    <span className="text-[#8798ae]">Decisão TLS/SNI:</span>{" "}
                    <span className="text-[10px] text-[#cbd5e1] block mt-0.5">{playbackTarget?.decisionMessage || "—"}</span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* 1. Superfície de Vídeo Nativa */}
          <div
            ref={videoAnchorRef}
            id="native-video-anchor"
            onDoubleClick={handleToggleFullscreen}
            className="flex-1 w-full relative bg-black min-h-[240px] cursor-pointer overflow-hidden"
          >
            {/* Idle */}
            {!isPlayerActive && playerState !== "error" && (
              <div className="absolute inset-0 flex flex-col items-center justify-center text-[#8798ae] select-none bg-[#090e1a]">
                <Radio className="w-16 h-16 text-[#273343] mb-3 animate-pulse" />
                <div className="text-base font-semibold text-[#ebf4ff]">Nenhum canal sintonizado</div>
                <div className="text-xs text-[#8798ae] mt-1">
                  Selecione um canal na lista para iniciar a reprodução em hardware nativo (libmpv).
                </div>
              </div>
            )}

            {/* Loading ou Loaded aguardando primeiro frame */}
            {(playerState === "loading" || playerState === "loaded") && (
              <div className="absolute inset-0 flex flex-col items-center justify-center text-[#ebf4ff] bg-[#090e1a]/85 backdrop-blur-sm z-10 select-none">
                <Loader2 className="w-12 h-12 text-[#0ea5e9] animate-spin mb-3" />
                <div className="text-sm font-bold tracking-wide">
                  {playerState === "loaded" ? "Bufferizando stream..." : "Sintonizando canal..."}
                </div>
                <div className="text-xs text-[#8798ae] mt-1">{currentChannel?.name}</div>
              </div>
            )}

            {/* Erro */}
            {playerState === "error" && (
              <div className="absolute inset-0 flex flex-col items-center justify-center text-[#ef4444] bg-[#090e1a] z-10 select-none p-6 text-center">
                <AlertTriangle className="w-14 h-14 text-[#ef4444] mb-3 animate-bounce" />
                <div className="text-base font-bold text-white">Falha na Reprodução do Canal</div>
                <p className="text-xs text-[#94a3b8] mt-1 max-w-md">
                  {playerErrorMessage || "O servidor de streaming não respondeu ou o host não pôde ser resolvido por DNS."}
                </p>
                <button
                  onClick={() => currentChannel && playChannel(currentChannel)}
                  className="mt-4 px-4 py-2 bg-[#0ea5e9] hover:bg-[#38bdf8] text-white text-xs font-semibold rounded-lg transition-colors shadow-lg shadow-[#0ea5e9]/20"
                >
                  Tentar Novamente
                </button>
              </div>
            )}

            {/* Feedback Toast Centralizado */}
            {osdFeedback && (
              <div className="absolute top-6 left-1/2 -translate-x-1/2 px-4 py-2 bg-[#080d18]/90 backdrop-blur-md border border-[#0ea5e9]/50 text-[#38bdf8] text-sm font-semibold rounded-2xl shadow-2xl z-30 flex items-center gap-2 animate-fade-in font-sans">
                <Activity className="w-4 h-4 text-[#0ea5e9]" />
                <span>{osdFeedback}</span>
              </div>
            )}

            {/* Zapping Numérico */}
            {zappingBuffer && (
              <div className="absolute top-6 right-6 px-4 py-2 bg-[#0ea5e9] text-white text-2xl font-bold rounded-lg shadow-2xl animate-bounce z-30 font-mono">
                Canal: {zappingBuffer}
              </div>
            )}
          </div>

          {/* 2. Barra Inferior de Controles & EPG */}
          <div className="bg-[#080d18] border-t border-[#273343] p-2.5 px-3 select-none z-20 flex-shrink-0">
            <div className="flex items-center justify-between gap-2 2xl:gap-4 flex-wrap">
              {/* Informações do Canal e EPG */}
              <div className="min-w-0 flex-1 basis-[260px]">
                <div className="flex items-center gap-2 flex-wrap mb-1">
                  <span
                    className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider ${
                      playerState === "playing"
                        ? "bg-[#0ea5e9] text-white"
                        : playerState === "paused"
                        ? "bg-[#f59e0b] text-black"
                        : "bg-[#273343] text-[#8798ae]"
                    }`}
                  >
                    {playerState === "playing"
                      ? "AO VIVO (HW+)"
                      : playerState === "paused"
                      ? "PAUSADO"
                      : currentChannel
                      ? "SINTONIZANDO..."
                      : "STANDBY"}
                  </span>
                  {zappingMs !== null && playerState === "playing" && (
                    <span className="flex items-center gap-1 text-[11px] text-[#38bdf8] font-mono">
                      <Zap className="w-3 h-3 text-[#38bdf8]" />
                      Zapping: {zappingMs} ms
                    </span>
                  )}
                  <span className="text-[11px] text-[#8798ae] font-mono">
                    Tela: {aspectRatio}
                  </span>
                </div>
                <h2 className="text-base font-bold text-white leading-snug truncate">
                  {currentChannel ? currentChannel.name : "Nenhum canal sintonizado"}
                </h2>
                <div className="flex items-center gap-2 text-xs text-[#cbd5e1] mt-0.5">
                  <Clock className="w-3.5 h-3.5 text-[#38bdf8] flex-shrink-0" />
                  <span className="font-semibold truncate">{epgNow}</span>
                </div>
                {epgDesc && (
                  <p className="text-xs text-[#94a3b8] mt-0.5 max-w-xl line-clamp-1">{epgDesc}</p>
                )}
              </div>

              {/* Controles de Mídia OSD */}
              <div className="w-full 2xl:w-auto max-w-full flex items-center justify-end gap-1 bg-[#0b101d] border border-[#273343] p-1.5 px-2 rounded-2xl shadow-xl flex-wrap">
                {/* Canal Anterior */}
                <button
                  onClick={handlePrevChannel}
                  disabled={!currentChannel}
                  className="p-2 rounded-xl hover:bg-[#1a2333] text-[#cbd5e1] hover:text-white transition-colors disabled:opacity-30 flex-shrink-0"
                  title="Canal Anterior (PageUp / Seta Cima)"
                  aria-label="Canal Anterior"
                >
                  <SkipBack className="w-4 h-4" />
                </button>

                {/* Play / Pause */}
                <button
                  onClick={handleTogglePause}
                  disabled={playerState !== "playing" && playerState !== "paused"}
                  className={`p-2.5 rounded-xl border transition-all disabled:opacity-30 flex-shrink-0 ${
                    playerState === "paused"
                      ? "bg-amber-500/25 border-amber-500/60 text-amber-400 ring-2 ring-amber-500/30 animate-pulse"
                      : "bg-[#0ea5e9]/25 border-[#0ea5e9]/60 text-[#38bdf8] ring-2 ring-[#0ea5e9]/30"
                  }`}
                  title={playerState === "paused" ? "Continuar (Espaço)" : "Pausar (Espaço)"}
                  aria-label={playerState === "paused" ? "Continuar" : "Pausar"}
                >
                  {playerState === "paused" ? (
                    <Play className="w-4 h-4 fill-[#f59e0b]" />
                  ) : (
                    <Pause className="w-4 h-4 fill-[#38bdf8]" />
                  )}
                </button>

                {/* Stop */}
                <button
                  onClick={handleStop}
                  disabled={!currentChannel}
                  className="p-2 rounded-xl hover:bg-[#ef4444]/25 hover:border-[#ef4444]/50 text-[#ef4444] transition-colors disabled:opacity-30 border border-transparent flex-shrink-0"
                  title="Parar Reprodução (S)"
                  aria-label="Parar"
                >
                  <Square className="w-4 h-4 fill-[#ef4444]" />
                </button>

                {/* Próximo Canal */}
                <button
                  onClick={handleNextChannel}
                  disabled={!currentChannel}
                  className="p-2 rounded-xl hover:bg-[#1a2333] text-[#cbd5e1] hover:text-white transition-colors disabled:opacity-30 flex-shrink-0"
                  title="Próximo Canal (PageDown / Seta Baixo)"
                  aria-label="Próximo Canal"
                >
                  <SkipForward className="w-4 h-4" />
                </button>

                <div className="h-5 w-px bg-[#273343] mx-1" />

                {/* Volume + Mute */}
                <button
                  onClick={handleToggleMute}
                  className={`p-2 rounded-xl border transition-all flex-shrink-0 ${
                    isMuted
                      ? "bg-red-500/25 border-red-500/60 text-red-400 ring-2 ring-red-500/30"
                      : "hover:bg-[#1a2333] border-transparent text-[#cbd5e1] hover:text-white"
                  }`}
                  title={isMuted ? "Desativar Mudo (M)" : "Ativar Mudo (M)"}
                  aria-label="Alternar Mudo"
                >
                  {isMuted ? (
                    <VolumeX className="w-4 h-4 text-[#ef4444]" />
                  ) : (
                    <Volume2 className="w-4 h-4 text-white" />
                  )}
                </button>

                <div className="flex items-center gap-1.5 flex-shrink-0">
                  <input
                    type="range"
                    min="0"
                    max="100"
                    value={isMuted ? 0 : volume}
                    onChange={(e) => handleVolumeChange(parseInt(e.target.value, 10))}
                    className="w-14 2xl:w-16 accent-[#0ea5e9] cursor-pointer h-1.5 bg-[#1f293d] rounded-lg"
                    aria-label="Volume"
                  />
                  <span className="text-[10px] font-mono font-bold text-[#8798ae] w-7 text-right select-none">
                    {isMuted ? "0%" : `${volume}%`}
                  </span>
                </div>

                <div className="h-5 w-px bg-[#273343] mx-1" />

                {/* Proporção de Tela (Aspect Ratio) */}
                <button
                  onClick={handleCycleAspectRatio}
                  className="flex items-center gap-1 px-2 py-1.5 2xl:px-2.5 rounded-xl bg-[#0ea5e9]/15 border border-[#0ea5e9]/50 hover:bg-[#0ea5e9]/25 text-xs font-semibold text-[#38bdf8] transition-all flex-shrink-0"
                  title="Alternar Proporção de Tela (Atalho: A)"
                  aria-label="Proporção de Tela"
                >
                  <Tv className="w-3.5 h-3.5 text-[#0ea5e9]" />
                  <span className="text-[11px] font-mono">{aspectRatio}</span>
                </button>

                {/* Trilhas de Áudio */}
                <button
                  onClick={handleCycleAudio}
                  className="flex items-center gap-1 px-2 py-1.5 2xl:px-2.5 rounded-xl bg-[#0ea5e9]/15 border border-[#0ea5e9]/50 hover:bg-[#0ea5e9]/25 text-xs font-semibold text-[#38bdf8] transition-all flex-shrink-0"
                  title="Alternar Faixa de Áudio"
                  aria-label="Trilha de Áudio"
                >
                  <Languages className="w-3.5 h-3.5 text-[#0ea5e9]" />
                  <span className="text-[11px]">ÁUDIO</span>
                </button>

                {/* Legendas */}
                <button
                  onClick={handleCycleSubtitles}
                  className={`flex items-center gap-1 px-2 py-1.5 2xl:px-2.5 rounded-xl border text-xs font-semibold transition-all flex-shrink-0 ${
                    subtitleTrack !== "SUB" && subtitleTrack !== "Desativada"
                      ? "bg-[#10b981]/25 border-[#10b981]/60 text-[#10b981] ring-2 ring-[#10b981]/30"
                      : "border-[#273343] text-[#cbd5e1] hover:text-[#38bdf8]"
                  }`}
                  title="Alternar Legendas"
                  aria-label="Legendas"
                >
                  <MessageSquare className="w-3.5 h-3.5 text-[#0ea5e9]" />
                  <span className="text-[11px]">SUB</span>
                </button>

                <div className="h-5 w-px bg-[#273343] mx-1" />

                {/* Fullscreen */}
                <button
                  onClick={handleToggleFullscreen}
                  className="p-2 rounded-xl hover:bg-[#1a2333] border border-transparent text-[#cbd5e1] hover:text-white transition-colors flex-shrink-0"
                  title="Tela Cheia (F11 / F / Duplo Clique)"
                  aria-label="Tela Cheia"
                >
                  <Maximize className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
