import React, { useState, useEffect, useMemo, useRef } from "react";
import { invoke } from "@tauri-apps/api/core";
import { getCurrentWindow } from "@tauri-apps/api/window";
import {
  Film,
  Clapperboard,
  Search,
  Play,
  Pause,
  Square,
  Volume2,
  VolumeX,
  Maximize,
  Star,
  ChevronRight,
  Tv,
  MessageSquare,
  Languages,
  X,
  Loader2,
  AlertTriangle,
  Layers,
  Activity,
  ArrowLeft,
  Calendar,
} from "lucide-react";
import {
  fetchProfiles,
  fetchCatalog,
  fetchSeriesDetail,
  getPlaybackTarget,
} from "../api";
import {
  SourceProfile,
  VodItem,
  SeriesDetailData,
  SeriesEpisode,
} from "../types";

interface VodPageProps {
  type: "movies" | "series";
}

export function VodPage({ type: initialType }: VodPageProps) {
  const [activeTab, setActiveTab] = useState<"movies" | "series">(initialType);
  const [profiles, setProfiles] = useState<SourceProfile[]>([]);
  const [selectedProfile, setSelectedProfile] = useState<SourceProfile | null>(null);

  // Catálogo bruto
  const [movies, setMovies] = useState<VodItem[]>([]);
  const [series, setSeries] = useState<VodItem[]>([]);
  const [movieCategories, setMovieCategories] = useState<Record<string, string>>({});
  const [seriesCategories, setSeriesCategories] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Filtros e busca
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [searchQuery, setSearchQuery] = useState<string>("");

  // Modal de Detalhes da Série
  const [selectedSeries, setSelectedSeries] = useState<VodItem | null>(null);
  const [seriesDetail, setSeriesDetail] = useState<SeriesDetailData | null>(null);
  const [loadingSeriesDetail, setLoadingSeriesDetail] = useState<boolean>(false);
  const [selectedSeason, setSelectedSeason] = useState<string>("1");

  // Modal de Detalhes do Filme
  const [selectedMovie, setSelectedMovie] = useState<VodItem | null>(null);

  // Player de Vídeo VOD Ativo
  const [playingVod, setPlayingVod] = useState<{
    title: string;
    url: string;
    type: "movie" | "episode";
    episodeInfo?: string;
  } | null>(null);
  const [playerState, setPlayerState] = useState<string>("idle");
  const [isMuted, setIsMuted] = useState<boolean>(false);
  const [volume, setVolume] = useState<number>(86);
  const [aspectRatio, setAspectRatio] = useState<string>("Auto");
  const [audioTrack, setAudioTrack] = useState<string>("Áudio");
  const [subtitleTrack, setSubtitleTrack] = useState<string>("SUB");
  const [osdFeedback, setOsdFeedback] = useState<string | null>(null);

  const videoAnchorRef = useRef<HTMLDivElement>(null);
  const feedbackTimerRef = useRef<any>(null);
  const lastRectRef = useRef<{ x: number; y: number; w: number; h: number } | null>(null);

  // Sincroniza activeTab se a prop mudar
  useEffect(() => {
    setActiveTab(initialType);
    setSelectedCategory("all");
    setSearchQuery("");
  }, [initialType]);

  // Carrega lista de perfis
  useEffect(() => {
    async function init() {
      try {
        setLoading(true);
        const profs = await fetchProfiles();
        setProfiles(profs);
        const active = profs.find((p) => p.enabled) || profs[0] || null;
        setSelectedProfile(active);
        if (active) {
          await loadCatalog(active);
        } else {
          setLoading(false);
        }
      } catch (err: any) {
        setErrorMessage(err?.message || "Erro ao conectar com o backend");
        setLoading(false);
      }
    }
    init();
  }, []);

  async function loadCatalog(profile: SourceProfile) {
    try {
      setLoading(true);
      setErrorMessage(null);
      const res = await fetchCatalog(profile.profile_id);
      setMovies(res.movies || []);
      setSeries(res.series || []);

      // Extrai categorias
      const mCats: Record<string, string> = {};
      (res.movies || []).forEach((m) => {
        if (m.category_id && !mCats[m.category_id]) {
          mCats[m.category_id] = m.genre || `Categoria ${m.category_id}`;
        }
      });
      setMovieCategories(mCats);

      const sCats: Record<string, string> = {};
      (res.series || []).forEach((s) => {
        if (s.category_id && !sCats[s.category_id]) {
          sCats[s.category_id] = s.genre || `Categoria ${s.category_id}`;
        }
      });
      setSeriesCategories(sCats);
    } catch (err: any) {
      setErrorMessage(err?.message || "Falha ao carregar catálogo VOD");
    } finally {
      setLoading(false);
    }
  }

  // Lista atual conforme aba ativa
  const currentItems = activeTab === "movies" ? movies : series;

  // Categorias com contadores
  const categoriesList = useMemo(() => {
    const counts: Record<string, number> = {};
    currentItems.forEach((item) => {
      const catId = item.category_id || "uncategorized";
      counts[catId] = (counts[catId] || 0) + 1;
    });

    const list = Object.keys(counts).map((catId) => ({
      id: catId,
      name:
        catId === "uncategorized"
          ? "Sem categoria"
          : activeTab === "movies"
          ? movieCategories[catId] || `Categoria ${catId}`
          : seriesCategories[catId] || `Categoria ${catId}`,
      count: counts[catId],
    }));

    list.sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
    return [{ id: "all", name: "Todos os Títulos", count: currentItems.length }, ...list];
  }, [currentItems, activeTab, movieCategories, seriesCategories]);

  // Itens filtrados
  const filteredItems = useMemo(() => {
    return currentItems.filter((item) => {
      const title = item.name || item.title || "";
      const matchesSearch =
        !searchQuery.trim() ||
        title.toLowerCase().includes(searchQuery.toLowerCase().trim()) ||
        (item.genre && item.genre.toLowerCase().includes(searchQuery.toLowerCase().trim())) ||
        (item.year && item.year.includes(searchQuery.trim()));

      const matchesCat =
        selectedCategory === "all" ||
        (selectedCategory === "uncategorized" && !item.category_id) ||
        item.category_id === selectedCategory;

      return matchesSearch && matchesCat;
    });
  }, [currentItems, searchQuery, selectedCategory]);

  // Abre detalhes da série
  async function handleOpenSeries(item: VodItem) {
    setSelectedSeries(item);
    setSeriesDetail(null);
    setLoadingSeriesDetail(true);
    try {
      if (selectedProfile && (item.stream_id || item.id)) {
        const detail = await fetchSeriesDetail(selectedProfile.profile_id, item.stream_id || item.id!);
        setSeriesDetail(detail);
        const seasonKeys = Object.keys(detail.seasons || {});
        if (seasonKeys.length > 0) {
          setSelectedSeason(seasonKeys[0]);
        }
      }
    } catch (err) {
      console.error("Erro ao obter detalhes da série:", err);
    } finally {
      setLoadingSeriesDetail(false);
    }
  }

  // Reproduz Filme
  async function handlePlayMovie(item: VodItem) {
    if (!item.direct_source) return;
    try {
      showFeedback(`Iniciando ${item.name || item.title || "Filme"}...`);
      const target = await getPlaybackTarget(item.direct_source);
      await invoke("player_load", { url: target.playbackUrl });
      await invoke("player_play");
      setPlayingVod({
        title: item.name || item.title || "Filme",
        url: target.playbackUrl,
        type: "movie",
      });
      setPlayerState("playing");
      setSelectedMovie(null);
    } catch (err) {
      console.error("Falha ao reproduzir filme:", err);
    }
  }

  // Reproduz Episódio da Série
  async function handlePlayEpisode(ep: SeriesEpisode, seriesName: string) {
    if (!ep.direct_source) return;
    try {
      const epTitle = ep.title || ep.name || `Episódio ${ep.episode_num}`;
      showFeedback(`Iniciando S${ep.season_num || selectedSeason}E${ep.episode_num}: ${epTitle}...`);
      const target = await getPlaybackTarget(ep.direct_source);
      await invoke("player_load", { url: target.playbackUrl });
      await invoke("player_play");
      setPlayingVod({
        title: seriesName,
        url: target.playbackUrl,
        type: "episode",
        episodeInfo: `Temporada ${ep.season_num || selectedSeason} • Ep. ${ep.episode_num}: ${epTitle}`,
      });
      setPlayerState("playing");
      setSelectedSeries(null);
    } catch (err) {
      console.error("Falha ao reproduzir episódio:", err);
    }
  }

  // Sincroniza geometria do HWND com o vídeo nativo quando em reprodução VOD
  useEffect(() => {
    if (!playingVod) return;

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
        invoke("player_set_geometry", { x, y, width, height }).catch(() => {});
      }
    }

    updateVideoRect();
    const interval = setInterval(updateVideoRect, 100);
    window.addEventListener("resize", updateVideoRect);
    return () => {
      clearInterval(interval);
      window.removeEventListener("resize", updateVideoRect);
    };
  }, [playingVod]);

  function showFeedback(msg: string) {
    setOsdFeedback(msg);
    if (feedbackTimerRef.current) clearTimeout(feedbackTimerRef.current);
    feedbackTimerRef.current = setTimeout(() => setOsdFeedback(null), 2500);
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
    setPlayingVod(null);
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

  async function handleToggleFullscreen() {
    const win = getCurrentWindow();
    const isFull = await win.isFullscreen();
    await win.setFullscreen(!isFull);
  }

  return (
    <div className="flex-1 flex flex-col bg-[#0b101d] text-[#ebf4ff] overflow-hidden select-none">
      {/* SE O PLAYER VOD ESTIVER ATIVO: RENDERIZA INTERFACE DE REPRODUÇÃO DEDICADA */}
      {playingVod ? (
        <div className="flex-1 flex flex-col bg-black relative overflow-hidden">
          {/* Top Bar do Player VOD */}
          <div className="bg-[#080d18] border-b border-[#273343] p-3 px-5 flex items-center justify-between z-20">
            <div className="flex items-center gap-3">
              <button
                onClick={handleStop}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#111827] hover:bg-[#1a2333] border border-[#273343] hover:border-[#0ea5e9] text-xs font-semibold text-[#cbd5e1] hover:text-white transition-all"
              >
                <ArrowLeft className="w-4 h-4 text-[#0ea5e9]" />
                <span>Voltar ao Catálogo</span>
              </button>
              <div>
                <h2 className="text-sm font-bold text-white">{playingVod.title}</h2>
                {playingVod.episodeInfo && (
                  <p className="text-xs text-[#38bdf8] font-medium">{playingVod.episodeInfo}</p>
                )}
              </div>
            </div>

            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wider bg-[#0ea5e9] text-white">
                VOD HD
              </span>
            </div>
          </div>

          {/* Âncora de Vídeo Nativa para o HWND */}
          <div
            ref={videoAnchorRef}
            id="native-vod-anchor"
            onDoubleClick={handleToggleFullscreen}
            className="flex-1 w-full relative bg-black min-h-[300px] cursor-pointer overflow-hidden"
          >
            {/* Feedback Toast */}
            {osdFeedback && (
              <div className="absolute top-6 left-1/2 -translate-x-1/2 px-4 py-2 bg-[#080d18]/90 backdrop-blur-md border border-[#0ea5e9]/50 text-[#38bdf8] text-sm font-semibold rounded-2xl shadow-2xl z-30 flex items-center gap-2 animate-fade-in font-sans">
                <Activity className="w-4 h-4 text-[#0ea5e9]" />
                <span>{osdFeedback}</span>
              </div>
            )}
          </div>

          {/* Barra de Controles Inferior do VOD */}
          <div className="bg-[#080d18] border-t border-[#273343] p-3 px-5 flex items-center justify-between gap-4 z-20 flex-shrink-0">
            <div className="flex items-center gap-2">
              <button
                onClick={handleTogglePause}
                className="p-2.5 rounded-xl bg-[#0ea5e9]/20 hover:bg-[#0ea5e9]/35 border border-[#0ea5e9]/40 text-[#38bdf8] transition-all"
                title={playerState === "paused" ? "Continuar (Espaço)" : "Pausar (Espaço)"}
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

            {/* Controles de Áudio, Aspect Ratio e Volume */}
            <div className="flex items-center gap-3">
              {/* Mute e Slider de Volume */}
              <div className="flex items-center gap-2 bg-[#111827] px-3 py-1.5 rounded-xl border border-[#273343]">
                <button
                  onClick={handleToggleMute}
                  className="text-[#cbd5e1] hover:text-white transition-colors"
                  title="Alternar Mudo"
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

              {/* Proporção de Tela */}
              <button
                onClick={handleCycleAspectRatio}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl hover:bg-[#1a2333] border border-[#273343] hover:border-[#0ea5e9] text-xs font-semibold text-[#cbd5e1] hover:text-[#38bdf8] transition-all"
                title="Alternar Proporção"
              >
                <Tv className="w-3.5 h-3.5 text-[#0ea5e9]" />
                <span className="text-[11px] font-mono">{aspectRatio}</span>
              </button>

              {/* Trilha de Áudio */}
              <button
                onClick={handleCycleAudio}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl hover:bg-[#1a2333] border border-[#273343] hover:border-[#0ea5e9] text-xs font-semibold text-[#cbd5e1] hover:text-[#38bdf8] transition-all"
                title="Alternar Áudio"
              >
                <Languages className="w-3.5 h-3.5 text-[#0ea5e9]" />
                <span className="text-[11px]">ÁUDIO</span>
              </button>

              {/* Legendas */}
              <button
                onClick={handleCycleSubtitles}
                className="flex items-center gap-1 px-2.5 py-1.5 rounded-xl hover:bg-[#1a2333] border border-[#273343] hover:border-[#0ea5e9] text-xs font-semibold text-[#cbd5e1] hover:text-[#38bdf8] transition-all"
                title="Alternar Legendas"
              >
                <MessageSquare className="w-3.5 h-3.5 text-[#0ea5e9]" />
                <span className="text-[11px]">SUB</span>
              </button>

              {/* Tela Cheia */}
              <button
                onClick={handleToggleFullscreen}
                className="p-2 rounded-xl hover:bg-[#1a2333] text-[#cbd5e1] hover:text-white transition-colors"
                title="Tela Cheia (Duplo clique / F11)"
              >
                <Maximize className="w-4 h-4" />
              </button>
            </div>
          </div>
        </div>
      ) : (
        /* VISUALIZAÇÃO PRINCIPAL DO CATÁLOGO VOD */
        <div className="flex-1 flex flex-col overflow-hidden">
          {/* Header Superior: Abas Filmes / Séries + Busca */}
          <div className="bg-[#080d18] border-b border-[#273343] p-4 px-6 flex items-center justify-between flex-wrap gap-4 flex-shrink-0">
            <div className="flex items-center gap-3">
              <button
                onClick={() => {
                  setActiveTab("movies");
                  setSelectedCategory("all");
                }}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-all ${
                  activeTab === "movies"
                    ? "bg-[#0ea5e9] text-white shadow-lg shadow-[#0ea5e9]/25"
                    : "bg-[#111827] text-[#8798ae] hover:text-white border border-[#273343]"
                }`}
              >
                <Film className="w-4 h-4" />
                <span>Filmes (VOD)</span>
                <span className="text-[11px] px-1.5 py-0.2 bg-black/30 rounded-md font-mono">
                  {movies.length}
                </span>
              </button>

              <button
                onClick={() => {
                  setActiveTab("series");
                  setSelectedCategory("all");
                }}
                className={`flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-bold transition-all ${
                  activeTab === "series"
                    ? "bg-[#0ea5e9] text-white shadow-lg shadow-[#0ea5e9]/25"
                    : "bg-[#111827] text-[#8798ae] hover:text-white border border-[#273343]"
                }`}
              >
                <Clapperboard className="w-4 h-4" />
                <span>Séries & Temporadas</span>
                <span className="text-[11px] px-1.5 py-0.2 bg-black/30 rounded-md font-mono">
                  {series.length}
                </span>
              </button>
            </div>

            {/* Campo de Busca */}
            <div className="relative w-80">
              <Search className="w-4 h-4 absolute left-3.5 top-3 text-[#8798ae]" />
              <input
                type="text"
                placeholder={`Buscar em ${activeTab === "movies" ? "filmes" : "séries"} por título, ano ou gênero...`}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className="w-full bg-[#111827] border border-[#273343] rounded-xl pl-10 pr-8 py-2 text-xs text-[#ebf4ff] placeholder-[#8798ae] focus:outline-none focus:border-[#0ea5e9] transition-colors shadow-inner"
              />
              {searchQuery && (
                <button
                  onClick={() => setSearchQuery("")}
                  className="absolute right-3 top-2.5 text-[#8798ae] hover:text-white"
                >
                  <X className="w-3.5 h-3.5" />
                </button>
              )}
            </div>
          </div>

          {/* Conteúdo Principal: Splitter Categorias | Grade de Pôsteres */}
          <div className="flex-1 flex overflow-hidden">
            {/* Coluna Lateral: Categorias */}
            <div className="w-64 bg-[#080d18] border-r border-[#273343] flex flex-col p-3 overflow-y-auto flex-shrink-0 space-y-1">
              <div className="text-[11px] font-bold text-[#38bdf8] uppercase tracking-wider px-2 py-1 flex items-center gap-1.5">
                <Layers className="w-3.5 h-3.5 text-[#0ea5e9]" />
                <span>Categorias de {activeTab === "movies" ? "Filmes" : "Séries"}</span>
              </div>

              {categoriesList.map((cat) => {
                const isSelected = selectedCategory === cat.id;
                return (
                  <button
                    key={cat.id}
                    onClick={() => setSelectedCategory(cat.id)}
                    className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-semibold transition-all text-left ${
                      isSelected
                        ? "bg-[#0ea5e9] text-white shadow-md shadow-[#0ea5e9]/20"
                        : "text-[#cbd5e1] hover:bg-[#111827] hover:text-white border border-transparent hover:border-[#273343]"
                    }`}
                  >
                    <span className="truncate pr-2">{cat.name}</span>
                    <span
                      className={`text-[10px] px-1.5 py-0.5 rounded-md font-mono flex-shrink-0 ${
                        isSelected ? "bg-black/30 text-white" : "bg-[#111827] text-[#8798ae]"
                      }`}
                    >
                      {cat.count}
                    </span>
                  </button>
                );
              })}
            </div>

            {/* Coluna Central: Grade de Pôsteres */}
            <div className="flex-1 overflow-y-auto p-6 bg-[#0f172a]">
              {loading ? (
                <div className="flex flex-col items-center justify-center h-full text-[#8798ae]">
                  <Loader2 className="w-10 h-10 text-[#0ea5e9] animate-spin mb-3" />
                  <div className="text-sm font-semibold text-white">Carregando catálogo VOD...</div>
                </div>
              ) : errorMessage ? (
                <div className="flex flex-col items-center justify-center h-full text-[#ef4444] p-6 text-center">
                  <AlertTriangle className="w-12 h-12 mb-3" />
                  <div className="text-base font-bold text-white">Erro ao carregar catálogo</div>
                  <p className="text-xs text-[#94a3b8] mt-1 max-w-md">{errorMessage}</p>
                </div>
              ) : filteredItems.length === 0 ? (
                <div className="flex flex-col items-center justify-center h-full text-[#8798ae]">
                  <Film className="w-12 h-12 text-[#273343] mb-3" />
                  <div className="text-sm font-semibold text-[#ebf4ff]">Nenhum título encontrado</div>
                  <div className="text-xs text-[#8798ae] mt-1">
                    Tente buscar por outro termo ou selecione outra categoria.
                  </div>
                </div>
              ) : (
                <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-5">
                  {filteredItems.map((item, idx) => {
                    const poster = item.poster_url || item.poster;
                    const ratingNum = typeof item.rating === "number" ? item.rating : parseFloat(item.rating || "0");

                    return (
                      <div
                        key={item.id || item.stream_id || idx}
                        onClick={() => {
                          if (activeTab === "movies") {
                            setSelectedMovie(item);
                          } else {
                            handleOpenSeries(item);
                          }
                        }}
                        className="group relative bg-[#111827] rounded-2xl overflow-hidden border border-[#273343] hover:border-[#0ea5e9] transition-all duration-300 hover:shadow-xl hover:shadow-[#0ea5e9]/15 hover:-translate-y-1.5 cursor-pointer flex flex-col"
                      >
                        {/* Imagem do Pôster com Aspect Ratio 2:3 */}
                        <div className="aspect-[2/3] w-full bg-[#080d18] relative overflow-hidden">
                          {poster ? (
                            <img
                              src={poster}
                              alt={item.name || item.title}
                              loading="lazy"
                              className="w-full h-full object-cover transition-transform duration-500 group-hover:scale-105"
                              onError={(e) => {
                                (e.target as HTMLElement).style.display = "none";
                              }}
                            />
                          ) : (
                            <div className="w-full h-full flex flex-col items-center justify-center p-3 text-center text-[#8798ae]">
                              {activeTab === "movies" ? (
                                <Film className="w-10 h-10 text-[#273343] mb-2" />
                              ) : (
                                <Clapperboard className="w-10 h-10 text-[#273343] mb-2" />
                              )}
                              <span className="text-[11px] line-clamp-2">{item.name || item.title}</span>
                            </div>
                          )}

                          {/* Gradiente Escuro na Base */}
                          <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-transparent to-black/30 opacity-60 group-hover:opacity-80 transition-opacity" />

                          {/* Badge de Nota */}
                          {ratingNum > 0 && (
                            <div className="absolute top-2.5 right-2.5 px-2 py-0.5 rounded-lg bg-black/70 backdrop-blur-md border border-[#f59e0b]/40 text-[#f59e0b] text-[10px] font-bold flex items-center gap-1 shadow-lg">
                              <Star className="w-2.5 h-2.5 fill-[#f59e0b]" />
                              <span>{ratingNum.toFixed(1)}</span>
                            </div>
                          )}

                          {/* Tag de Tipo */}
                          <div className="absolute top-2.5 left-2.5 px-2 py-0.5 rounded-lg bg-[#0ea5e9]/80 backdrop-blur-md text-white text-[9px] font-bold uppercase tracking-wider shadow-lg">
                            {activeTab === "movies" ? "Filme" : "Série"}
                          </div>

                          {/* Botão de Play no Hover */}
                          <div className="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity duration-300">
                            <div className="w-12 h-12 rounded-2xl bg-[#0ea5e9] text-white flex items-center justify-center shadow-2xl shadow-[#0ea5e9]/50 transform scale-75 group-hover:scale-100 transition-transform">
                              <Play className="w-6 h-6 fill-white ml-0.5" />
                            </div>
                          </div>
                        </div>

                        {/* Metadados do Card */}
                        <div className="p-3 flex-1 flex flex-col justify-between">
                          <h3 className="text-xs font-bold text-white group-hover:text-[#38bdf8] transition-colors line-clamp-2 leading-snug">
                            {item.name || item.title}
                          </h3>
                          <div className="flex items-center justify-between text-[10px] text-[#8798ae] mt-2 font-medium">
                            <span>{item.release_date ? item.release_date.slice(0, 4) : item.year || "—"}</span>
                            <span className="text-[#38bdf8] flex items-center gap-0.5">
                              {activeTab === "movies" ? "Assistir" : "Episódios"}
                              <ChevronRight className="w-3 h-3" />
                            </span>
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* MODAL DE DETALHES DO FILME */}
      {selectedMovie && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
          <div className="bg-[#080d18] border border-[#273343] rounded-3xl max-w-2xl w-full p-6 shadow-2xl relative animate-fade-in flex flex-col md:flex-row gap-6">
            <button
              onClick={() => setSelectedMovie(null)}
              className="absolute top-4 right-4 p-2 rounded-xl bg-[#111827] hover:bg-[#1a2333] text-[#8798ae] hover:text-white transition-colors"
            >
              <X className="w-4 h-4" />
            </button>

            {/* Poster Lateral */}
            <div className="w-48 aspect-[2/3] rounded-2xl overflow-hidden bg-[#111827] flex-shrink-0 border border-[#273343]">
              {selectedMovie.poster_url || selectedMovie.poster ? (
                <img
                  src={selectedMovie.poster_url || selectedMovie.poster}
                  alt={selectedMovie.name || selectedMovie.title}
                  className="w-full h-full object-cover"
                />
              ) : (
                <div className="w-full h-full flex items-center justify-center text-[#8798ae]">
                  <Film className="w-12 h-12" />
                </div>
              )}
            </div>

            {/* Informações do Filme */}
            <div className="flex-1 flex flex-col justify-between">
              <div>
                <div className="flex items-center gap-2 mb-2">
                  <span className="px-2.5 py-0.5 rounded-lg bg-[#0ea5e9]/20 text-[#38bdf8] border border-[#0ea5e9]/40 text-xs font-bold uppercase">
                    Filme VOD
                  </span>
                  {selectedMovie.release_date && (
                    <span className="text-xs text-[#8798ae] flex items-center gap-1 font-mono">
                      <Calendar className="w-3 h-3 text-[#38bdf8]" />
                      {selectedMovie.release_date.slice(0, 4)}
                    </span>
                  )}
                  {selectedMovie.rating && (
                    <span className="text-xs text-[#f59e0b] flex items-center gap-1 font-bold">
                      <Star className="w-3 h-3 fill-[#f59e0b]" />
                      {selectedMovie.rating}
                    </span>
                  )}
                </div>

                <h2 className="text-xl font-bold text-white mb-2 leading-snug">
                  {selectedMovie.name || selectedMovie.title}
                </h2>

                <p className="text-xs text-[#cbd5e1] leading-relaxed line-clamp-6 mb-4">
                  {selectedMovie.plot || "Sinopse não disponível para este filme no servidor de streaming."}
                </p>
              </div>

              <div className="flex items-center gap-3 pt-4 border-t border-[#273343]">
                <button
                  onClick={() => handlePlayMovie(selectedMovie)}
                  className="flex-1 flex items-center justify-center gap-2 py-3 rounded-2xl bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-bold text-sm shadow-xl shadow-[#0ea5e9]/30 transition-all hover:scale-[1.02]"
                >
                  <Play className="w-4 h-4 fill-white" />
                  <span>Assistir Agora</span>
                </button>

                <button
                  onClick={() => setSelectedMovie(null)}
                  className="px-4 py-3 rounded-2xl bg-[#111827] hover:bg-[#1a2333] border border-[#273343] text-xs font-semibold text-[#cbd5e1] hover:text-white transition-colors"
                >
                  Fechar
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* MODAL DE DETALHES DA SÉRIE (TEMPORADAS E EPISÓDIOS) */}
      {selectedSeries && (
        <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-md flex items-center justify-center p-4">
          <div className="bg-[#080d18] border border-[#273343] rounded-3xl max-w-4xl w-full max-h-[90vh] shadow-2xl relative animate-fade-in flex flex-col overflow-hidden">
            {/* Header da Série */}
            <div className="p-6 border-b border-[#273343] flex items-start justify-between gap-4 bg-gradient-to-b from-[#111827]/80 to-transparent">
              <div className="flex gap-4">
                <div className="w-24 aspect-[2/3] rounded-xl overflow-hidden bg-[#111827] flex-shrink-0 border border-[#273343]">
                  {selectedSeries.poster_url || selectedSeries.poster ? (
                    <img
                      src={selectedSeries.poster_url || selectedSeries.poster}
                      alt={selectedSeries.name || selectedSeries.title}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <div className="w-full h-full flex items-center justify-center text-[#8798ae]">
                      <Clapperboard className="w-8 h-8" />
                    </div>
                  )}
                </div>

                <div>
                  <div className="flex items-center gap-2 mb-1.5">
                    <span className="px-2.5 py-0.5 rounded-lg bg-[#0ea5e9]/20 text-[#38bdf8] border border-[#0ea5e9]/40 text-[10px] font-bold uppercase">
                      Série Completa
                    </span>
                    {seriesDetail?.info?.genre && (
                      <span className="text-xs text-[#8798ae]">{seriesDetail.info.genre}</span>
                    )}
                  </div>
                  <h2 className="text-xl font-bold text-white leading-snug">
                    {selectedSeries.name || selectedSeries.title}
                  </h2>
                  <p className="text-xs text-[#cbd5e1] mt-1 line-clamp-2 max-w-xl">
                    {seriesDetail?.info?.plot || selectedSeries.plot || "Sinopse indisponível."}
                  </p>
                </div>
              </div>

              <button
                onClick={() => setSelectedSeries(null)}
                className="p-2 rounded-xl bg-[#111827] hover:bg-[#1a2333] text-[#8798ae] hover:text-white transition-colors flex-shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {/* Conteúdo: Seletor de Temporadas e Lista de Episódios */}
            <div className="flex-1 flex flex-col p-6 overflow-hidden">
              {loadingSeriesDetail ? (
                <div className="flex flex-col items-center justify-center py-20 text-[#8798ae]">
                  <Loader2 className="w-8 h-8 text-[#0ea5e9] animate-spin mb-3" />
                  <span className="text-xs font-semibold text-white">Carregando episódios e temporadas...</span>
                </div>
              ) : seriesDetail?.seasons && Object.keys(seriesDetail.seasons).length > 0 ? (
                <div className="flex-1 flex flex-col overflow-hidden">
                  {/* Abas/Pills de Temporadas */}
                  <div className="flex items-center gap-2 pb-4 border-b border-[#273343] overflow-x-auto flex-shrink-0">
                    <span className="text-xs font-bold text-[#8798ae] mr-2">Temporada:</span>
                    {Object.keys(seriesDetail.seasons).map((sNum) => {
                      const isSel = selectedSeason === sNum;
                      const epCount = seriesDetail.seasons[sNum]?.length || 0;
                      return (
                        <button
                          key={sNum}
                          onClick={() => setSelectedSeason(sNum)}
                          className={`px-3.5 py-1.5 rounded-xl text-xs font-bold transition-all flex items-center gap-1.5 ${
                            isSel
                              ? "bg-[#0ea5e9] text-white shadow-lg shadow-[#0ea5e9]/25"
                              : "bg-[#111827] hover:bg-[#1a2333] text-[#cbd5e1] border border-[#273343]"
                          }`}
                        >
                          <span>Temporada {sNum}</span>
                          <span className="text-[10px] px-1 py-0.2 bg-black/30 rounded font-mono">
                            {epCount} eps
                          </span>
                        </button>
                      );
                    })}
                  </div>

                  {/* Lista de Episódios com Scroll */}
                  <div className="flex-1 overflow-y-auto py-4 space-y-2 pr-1">
                    {(seriesDetail.seasons[selectedSeason] || []).map((ep, idx) => {
                      const epTitle = ep.title || ep.name || `Episódio ${ep.episode_num}`;
                      return (
                        <div
                          key={ep.id || idx}
                          className="flex items-center justify-between p-3.5 rounded-2xl bg-[#111827]/70 hover:bg-[#111827] border border-[#273343] hover:border-[#0ea5e9] transition-all group"
                        >
                          <div className="flex items-center gap-3.5 min-w-0 flex-1 pr-4">
                            <span className="w-8 h-8 rounded-xl bg-[#1f293d] text-[#38bdf8] font-bold text-xs flex items-center justify-center font-mono flex-shrink-0">
                              {ep.episode_num}
                            </span>
                            <div className="min-w-0 flex-1">
                              <h4 className="text-xs font-bold text-white group-hover:text-[#38bdf8] transition-colors truncate">
                                {epTitle}
                              </h4>
                              {ep.plot && (
                                <p className="text-[11px] text-[#8798ae] truncate mt-0.5">{ep.plot}</p>
                              )}
                            </div>
                          </div>

                          <button
                            onClick={() =>
                              handlePlayEpisode(ep, selectedSeries.name || selectedSeries.title || "Série")
                            }
                            className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-[#0ea5e9]/20 group-hover:bg-[#0ea5e9] text-[#38bdf8] group-hover:text-white border border-[#0ea5e9]/40 text-xs font-semibold transition-all flex-shrink-0"
                          >
                            <Play className="w-3.5 h-3.5 fill-current" />
                            <span>Assistir</span>
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ) : (
                <div className="flex flex-col items-center justify-center py-20 text-[#8798ae]">
                  <Clapperboard className="w-10 h-10 text-[#273343] mb-2" />
                  <span className="text-xs">Nenhum episódio cadastrado para esta série no servidor.</span>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
