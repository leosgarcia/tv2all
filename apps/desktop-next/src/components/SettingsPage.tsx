import React, { useState, useEffect } from "react";
import { open, save } from "@tauri-apps/plugin-dialog";
import { useTranslation } from "react-i18next";
import { SourceProfile, AppSettings, DnsTestResult } from "../types";
import { useProfile } from "../ProfileContext";
import { DEFAULT_USER_AGENT, validateUserAgent } from "../settingsValidation";
import {
  fetchProfiles,
  createProfile,
  updateProfile,
  deleteProfile,
  fetchSettings,
  updateSettings,
  setParentalPin,
  exportBackup,
  importBackup,
  testDnsResolution,
} from "../api";
import { Server, Globe, Shield, Plus, Trash2, Save, Download, Upload, Check, ShieldAlert, Info, Languages, Play, CheckCircle, Pencil, X } from "lucide-react";

export function SettingsPage() {
  const { t, i18n } = useTranslation();
  const { activeProfileId, setActiveProfile, refreshProfiles } = useProfile();
  const [activeTab, setActiveTab] = useState<"sources" | "network" | "security" | "disclaimer" | "about">("sources");
  const [profiles, setProfiles] = useState<SourceProfile[]>([]);
  const [settings, setSettings] = useState<AppSettings>({});
  const [savedSuccess, setSavedSuccess] = useState<boolean>(false);
  const [settingsError, setSettingsError] = useState<string | null>(null);
  const [backupStatus, setBackupStatus] = useState<{ type: "success" | "error" | "info"; message: string } | null>(null);

  // DNS Test
  const [testHost, setTestHost] = useState("");
  const [isTestingDns, setIsTestingDns] = useState(false);
  const [testResult, setTestResult] = useState<DnsTestResult | null>(null);

  // Form Fonte
  const [sourceName, setSourceName] = useState("");
  const [sourceType, setSourceType] = useState<"xtream" | "m3u" | "stalker">("xtream");
  const [sourceUrl, setSourceUrl] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [rememberPassword, setRememberPassword] = useState(true);
  const [editingProfileId, setEditingProfileId] = useState<string | null>(null);

  // Form PIN
  const [newPin, setNewPin] = useState("");
  const [pinSuccess, setPinSuccess] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  async function loadData() {
    try {
      const profs = await fetchProfiles();
      setProfiles(profs);
      const sets = await fetchSettings();
      setSettings(sets);
    } catch (err) {
      console.error("Erro ao carregar configurações:", err);
    }
  }

  function clearSourceForm() {
    setSourceName("");
    setSourceUrl("");
    setUsername("");
    setPassword("");
    setRememberPassword(true);
    setEditingProfileId(null);
  }

  function beginEditProfile(profile: SourceProfile) {
    setEditingProfileId(profile.profile_id);
    setSourceName(profile.name);
    setSourceType(profile.source_type);
    setSourceUrl(profile.source);
    setUsername(profile.username || "");
    setPassword("");
    setRememberPassword(Boolean(profile.remember_password));
  }

  async function handleSaveProfile(e: React.FormEvent) {
    e.preventDefault();
    try {
      const payload = {
        name: sourceName,
        source_type: sourceType,
        source: sourceUrl,
        username: username || undefined,
        password: password || undefined,
        remember_password: rememberPassword,
      };
      if (editingProfileId) {
        await updateProfile(editingProfileId, payload);
        await setActiveProfile(editingProfileId);
      } else {
        const created = await createProfile(payload);
        await setActiveProfile(created.profile_id);
      }
      clearSourceForm();
      await refreshProfiles();
      loadData();
      flashSaved();
    } catch (err) {
      console.error("Erro ao salvar perfil:", err);
    }
  }

  async function handleDeleteProfile(id: string) {
    if (!confirm("Tem certeza que deseja excluir esta fonte?")) return;
    try {
      await deleteProfile(id);
      loadData();
    } catch (err) {
      console.error("Erro ao deletar perfil:", err);
    }
  }

  async function handleSaveSettings() {
    try {
      const uaError = validateUserAgent(settings.user_agent || DEFAULT_USER_AGENT);
      if (uaError) {
        setSettingsError(uaError);
        return;
      }
      setSettingsError(null);
      await updateSettings(settings);
      flashSaved();
    } catch (err) {
      console.error("Erro ao salvar settings:", err);
    }
  }

  async function handleSetPin(e: React.FormEvent) {
    e.preventDefault();
    if (newPin.length < 4) return;
    try {
      await setParentalPin(newPin);
      setNewPin("");
      setPinSuccess(true);
      setTimeout(() => setPinSuccess(false), 3000);
    } catch (err) {
      console.error("Erro ao definir PIN:", err);
    }
  }

  function flashSaved() {
    setSavedSuccess(true);
    setTimeout(() => setSavedSuccess(false), 3000);
  }

  async function handleExportBackup() {
    try {
      setBackupStatus(null);
      const selected = await save({
        defaultPath: "tv2all_backup.json",
        filters: [{ name: "Backup TV2All", extensions: ["json"] }],
      });
      if (!selected) {
        setBackupStatus({ type: "info", message: "Exportação cancelada." });
        return;
      }
      await exportBackup(selected);
      setBackupStatus({ type: "success", message: "Backup exportado com sucesso." });
    } catch {
      setBackupStatus({ type: "error", message: "Não foi possível exportar o backup." });
    }
  }

  async function handleImportBackup() {
    try {
      setBackupStatus(null);
      const selected = await open({
        multiple: false,
        filters: [{ name: "Backup TV2All", extensions: ["json"] }],
      });
      if (!selected || Array.isArray(selected)) {
        setBackupStatus({ type: "info", message: "Importação cancelada." });
        return;
      }
      await importBackup(selected);
      await refreshProfiles();
      await loadData();
      setBackupStatus({ type: "success", message: "Backup importado com sucesso." });
    } catch {
      setBackupStatus({ type: "error", message: "Arquivo inválido, muito grande ou incompatível." });
    }
  }

  return (
    <div className="flex-1 flex flex-col bg-[#0f172a] text-[#ebf4ff] overflow-y-auto p-6 select-none">
      <div className="flex items-center justify-between border-b border-[#273343] pb-4 mb-6">
        <div>
          <h1 className="text-xl font-bold">Configurações do TV2All</h1>
          <p className="text-xs text-[#8798ae]">Gerenciamento de fontes, rede, decodificação e segurança.</p>
        </div>
        {savedSuccess && (
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#58d38e]/20 text-[#58d38e] text-xs font-semibold">
            <Check className="w-4 h-4" />
            Configurações salvas com sucesso!
          </div>
        )}
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-[#273343] mb-6">
        <button
          onClick={() => setActiveTab("sources")}
          className={`flex items-center gap-2 px-4 py-2 border-b-2 text-xs font-semibold transition-colors ${
            activeTab === "sources"
              ? "border-[#0ea5e9] text-[#38bdf8]"
              : "border-transparent text-[#8798ae] hover:text-[#ebf4ff]"
          }`}
        >
          <Server className="w-4 h-4" />
          Fontes e Playlists
        </button>
        <button
          onClick={() => setActiveTab("network")}
          className={`flex items-center gap-2 px-4 py-2 border-b-2 text-xs font-semibold transition-colors ${
            activeTab === "network"
              ? "border-[#0ea5e9] text-[#38bdf8]"
              : "border-transparent text-[#8798ae] hover:text-[#ebf4ff]"
          }`}
        >
          <Globe className="w-4 h-4" />
          Rede e Reprodução
        </button>
        <button
          onClick={() => setActiveTab("security")}
          className={`flex items-center gap-2 px-4 py-2 border-b-2 text-xs font-semibold transition-colors ${
            activeTab === "security"
              ? "border-[#0ea5e9] text-[#38bdf8]"
              : "border-transparent text-[#8798ae] hover:text-[#ebf4ff]"
          }`}
        >
          <Shield className="w-4 h-4" />
          Segurança e Backup
        </button>
        <button
          onClick={() => setActiveTab("disclaimer")}
          className={`flex items-center gap-2 px-4 py-2 border-b-2 text-xs font-semibold transition-colors ${
            activeTab === "disclaimer"
              ? "border-[#0ea5e9] text-[#38bdf8]"
              : "border-transparent text-[#8798ae] hover:text-[#ebf4ff]"
          }`}
        >
          <ShieldAlert className="w-4 h-4" />
          Disclaimer
        </button>
        <button
          onClick={() => setActiveTab("about")}
          className={`flex items-center gap-2 px-4 py-2 border-b-2 text-xs font-semibold transition-colors ${
            activeTab === "about"
              ? "border-[#0ea5e9] text-[#38bdf8]"
              : "border-transparent text-[#8798ae] hover:text-[#ebf4ff]"
          }`}
        >
          <Info className="w-4 h-4" />
          Sobre
        </button>
      </div>

      {/* Tab 1: Fontes */}
      {activeTab === "sources" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-[#111827] border border-[#273343] rounded-xl p-5">
            <h2 className="text-sm font-bold mb-4 flex items-center gap-2 text-[#38bdf8]">
              {editingProfileId ? <Pencil className="w-4 h-4" /> : <Plus className="w-4 h-4" />}
              {editingProfileId ? "Editar Fonte" : "Adicionar Nova Fonte"}
            </h2>
            <form onSubmit={handleSaveProfile} className="space-y-3 text-xs">
              <div>
                <label className="block text-[#8798ae] mb-1 font-medium">Nome do Perfil</label>
                <input
                  type="text"
                  required
                  placeholder="Minha Assinatura Principal"
                  value={sourceName}
                  onChange={(e) => setSourceName(e.target.value)}
                  className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                />
              </div>

              <div>
                <label className="block text-[#8798ae] mb-1 font-medium">Tipo de Protocolo</label>
                <select
                  value={sourceType}
                  onChange={(e) => setSourceType(e.target.value as any)}
                  className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                >
                  <option value="xtream">Xtream Codes API</option>
                  <option value="m3u">M3U / M3U8 Playlist</option>
                  <option value="stalker">Stalker Portal / MAC</option>
                </select>
              </div>

              <div>
                <label className="block text-[#8798ae] mb-1 font-medium">URL / Servidor</label>
                <input
                  type="text"
                  required
                  placeholder={sourceType === "m3u" ? "https://exemplo/lista.m3u ou C:\\listas\\canais.m3u" : "http://servidor.exemplo:8080"}
                  value={sourceUrl}
                  onChange={(e) => setSourceUrl(e.target.value)}
                  className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                />
              </div>

              {(sourceType === "xtream" || sourceType === "stalker") && (
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[#8798ae] mb-1 font-medium">
                      {sourceType === "stalker" ? "MAC" : "Usuário"}
                    </label>
                    <input
                      type="text"
                      required
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                    />
                  </div>
                  {sourceType === "xtream" && (
                  <div>
                    <label className="block text-[#8798ae] mb-1 font-medium">Senha</label>
                    <input
                      type="password"
                      required={!editingProfileId}
                      placeholder={editingProfileId ? "Deixe em branco para manter a senha atual" : ""}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                    />
                  </div>
                  )}
                </div>
              )}

              {sourceType === "xtream" && (
              <div className="flex items-center gap-2 pt-2">
                <input
                  type="checkbox"
                  id="remember"
                  checked={rememberPassword}
                  onChange={(e) => setRememberPassword(e.target.checked)}
                  className="accent-[#0ea5e9]"
                />
                <label htmlFor="remember" className="text-[#cbd5e1]">
                  Lembrar senha neste dispositivo (Cofre Seguro do Windows)
                </label>
              </div>
              )}

              <div className="flex gap-2 pt-1">
                {editingProfileId && (
                  <button
                    type="button"
                    onClick={clearSourceForm}
                    className="flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-[#1f293d] hover:bg-[#273343] text-[#cbd5e1] font-semibold transition-colors"
                  >
                    <X className="w-4 h-4" />
                    Cancelar
                  </button>
                )}
                <button
                  type="submit"
                  className="flex-1 flex items-center justify-center gap-2 bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-semibold py-2.5 rounded-lg transition-colors shadow-lg shadow-[#0ea5e9]/20"
                >
                  <Save className="w-4 h-4" />
                  {editingProfileId ? "Salvar Alterações" : "Cadastrar e Carregar Fonte"}
                </button>
              </div>
            </form>
          </div>

          {/* Lista de Fontes Cadastradas */}
          <div className="bg-[#111827] border border-[#273343] rounded-xl p-5">
            <h2 className="text-sm font-bold mb-4 text-[#38bdf8]">Fontes Salvas</h2>
            <div className="space-y-2">
              {profiles.map((p) => {
                const isActive = p.profile_id === activeProfileId;
                return (
                  <div
                    key={p.profile_id}
                    className={`flex items-center justify-between p-3 bg-[#080d18] border rounded-lg transition-all ${
                      isActive ? "border-[#10b981]/50 bg-[#10b981]/5" : "border-[#273343]"
                    }`}
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-xs text-[#ebf4ff]">{p.name}</span>
                        {isActive && (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-[#10b981]/20 text-[#10b981] border border-[#10b981]/40 flex items-center gap-1">
                            <span className="w-1.5 h-1.5 rounded-full bg-[#10b981]" />
                            EM USO
                          </span>
                        )}
                      </div>
                      <div className="text-[11px] text-[#8798ae] flex items-center gap-2 mt-0.5">
                        <span className="uppercase font-bold text-[#0ea5e9]">{p.source_type}</span>
                        <span>•</span>
                        <span className="truncate max-w-[200px]">{p.source}</span>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {!isActive && (
                        <button
                          onClick={async () => {
                            await setActiveProfile(p.profile_id);
                            await refreshProfiles();
                            loadData();
                          }}
                          className="flex items-center gap-1 px-2.5 py-1.5 bg-[#1f293d] hover:bg-[#0ea5e9] text-[#cbd5e1] hover:text-white rounded-lg text-xs font-semibold transition-colors"
                          title="Usar esta fonte como ativa"
                        >
                          <Play className="w-3 h-3 fill-current" />
                          <span>Carregar</span>
                        </button>
                      )}
                      <button
                        onClick={() => beginEditProfile(p)}
                        className="p-2 text-[#38bdf8] hover:bg-[#0ea5e9]/10 rounded-lg transition-colors"
                        title="Editar Fonte"
                      >
                        <Pencil className="w-4 h-4" />
                      </button>
                      <button
                        onClick={async () => {
                          await handleDeleteProfile(p.profile_id);
                          await refreshProfiles();
                          loadData();
                        }}
                        className="p-2 text-[#ef4444] hover:bg-[#ef4444]/10 rounded-lg transition-colors"
                        title="Excluir Fonte"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                );
              })}
              {profiles.length === 0 && (
                <div className="text-center py-8 text-xs text-[#8798ae]">
                  Nenhuma fonte cadastrada. Use o formulário ao lado para adicionar.
                </div>
              )}
            </div>
          </div>
        </div>
      )}


      {/* Tab 2: Rede e Conectividade DNS */}
      {activeTab === "network" && (
        <div className="max-w-3xl bg-[#111827] border border-[#273343] rounded-xl p-6 space-y-6 text-xs">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-bold text-[#38bdf8] flex items-center gap-2">
                <Globe className="w-4 h-4" />
                Conectividade e DNS Personalizado
              </h3>
              <span className="text-[10px] px-2 py-0.5 rounded bg-[#0ea5e9]/20 text-[#38bdf8] border border-[#0ea5e9]/40 font-mono">
                Ativo: {settings.dns_mode || "system"}
              </span>
            </div>
            <p className="text-[#8798ae] text-[11px] mb-4">
              O DNS configurado afeta exclusivamente as conexões internas do TV2All e <strong className="text-white">não altera as configurações de rede do Windows</strong>.
            </p>

            <div className="space-y-4">
              <div>
                <label className="block text-[#cbd5e1] mb-1 font-medium">Modo de Resolução DNS</label>
                <select
                  value={settings.dns_mode || "system"}
                  onChange={(e) => {
                    const newMode = e.target.value;
                    setSettings({ ...settings, dns_mode: newMode });
                  }}
                  className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                >
                  <option value="system">DNS do Sistema (Padrão do Windows)</option>
                  <option value="cloudflare">Cloudflare DNS (1.1.1.1 / 1.0.0.1)</option>
                  <option value="google">Google Public DNS (8.8.8.8 / 8.8.4.4)</option>
                  <option value="quad9">Quad9 DNS Seguro (9.9.9.9 / 149.112.112.112)</option>
                  <option value="custom">Personalizado (Servidores IP explícitos)</option>
                </select>
              </div>

              {settings.dns_mode === "custom" && (
                <div>
                  <label className="block text-[#cbd5e1] mb-1 font-medium">
                    Servidores DNS Personalizados (IPs separados por vírgula)
                  </label>
                  <input
                    type="text"
                    placeholder="Ex: 1.1.1.1, 8.8.8.8, 2606:4700:4700::1111"
                    value={(settings.dns_servers || []).join(", ")}
                    onChange={(e) => {
                      const list = e.target.value.split(",").map((s) => s.trim()).filter(Boolean);
                      setSettings({ ...settings, dns_servers: list });
                    }}
                    className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9] font-mono text-[11px]"
                  />
                  <span className="text-[10px] text-[#8798ae] mt-1 block">
                    * Digite apenas endereços IP IPv4 ou IPv6 válidos. Hostnames não são aceitos como servidor DNS.
                  </span>
                </div>
              )}

              {/* Opção Rede Local */}
              <div className="bg-[#080d18] border border-[#273343] rounded-lg p-3 space-y-2">
                <label className="flex items-center gap-2 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={Boolean(settings.allow_local_network)}
                    onChange={(e) => setSettings({ ...settings, allow_local_network: e.target.checked })}
                    className="accent-[#0ea5e9] w-3.5 h-3.5"
                  />
                  <span className="text-[#ebf4ff] font-medium text-xs">
                    Permitir fontes na rede local (IPs privados / RFC1918)
                  </span>
                </label>
                <p className="text-[11px] text-[#8798ae] pl-5">
                  Por padrão, destinos em faixas privadas (192.168.x.x, 10.x.x.x, 127.0.0.1) são bloqueados por segurança. Marque apenas se você possuir um servidor de IPTV na sua própria rede doméstica.
                </p>
              </div>

              {/* Ferramenta de Teste de Resolução */}
              <div className="bg-[#080d18] border border-[#273343] rounded-lg p-4 space-y-3">
                <div className="font-semibold text-xs text-[#38bdf8] flex items-center gap-1.5">
                  <Server className="w-3.5 h-3.5" />
                  Testar Resolução DNS
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    placeholder="Digite um hostname (ex: bymart628.com ou seu servidor)"
                    value={testHost}
                    onChange={(e) => setTestHost(e.target.value)}
                    className="flex-1 bg-[#111827] border border-[#273343] rounded-lg px-3 py-1.5 text-xs text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
                  />
                  <button
                    type="button"
                    disabled={isTestingDns || !testHost.trim()}
                    onClick={async () => {
                      if (!testHost.trim()) return;
                      setIsTestingDns(true);
                      setTestResult(null);
                      try {
                        const res = await testDnsResolution({
                          host: testHost.trim(),
                          dns_mode: settings.dns_mode || "system",
                          dns_servers: settings.dns_servers,
                          allow_local_network: settings.allow_local_network,
                        });
                        setTestResult(res);
                      } catch (err: any) {
                        setTestResult({
                          status: "timeout",
                          message: "Erro ao executar teste de resolução",
                          ips_count: 0,
                        });
                      } finally {
                        setIsTestingDns(false);
                      }
                    }}
                    className="px-4 py-1.5 bg-[#1f293d] hover:bg-[#273343] text-[#38bdf8] border border-[#0ea5e9]/40 rounded-lg text-xs font-semibold transition-colors disabled:opacity-50"
                  >
                    {isTestingDns ? "Testando..." : "Testar Resolução"}
                  </button>
                </div>

                {testResult && (
                  <div
                    className={`p-3 rounded-lg border text-xs space-y-1 ${
                      testResult.status === "resolved"
                        ? "bg-[#10b981]/10 border-[#10b981]/30 text-[#10b981]"
                        : testResult.status === "system"
                        ? "bg-[#0ea5e9]/10 border-[#0ea5e9]/30 text-[#38bdf8]"
                        : "bg-[#ef4444]/10 border-[#ef4444]/30 text-[#ef4444]"
                    }`}
                  >
                    <div className="font-bold flex items-center justify-between">
                      <span>Status: {testResult.status.toUpperCase()}</span>
                      {testResult.ip_family && (
                        <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-black/30">
                          {testResult.ip_family}
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-[#cbd5e1]">{testResult.message}</div>
                    {testResult.masked_ip && (
                      <div className="text-[10px] font-mono text-[#94a3b8]">
                        IP Resolvido (mascarado): {testResult.masked_ip}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>

          <div className="h-px bg-[#273343]" />

          {/* Configurações de Idioma da Interface */}
          <div className="space-y-4">
            <h3 className="text-sm font-bold text-[#38bdf8] flex items-center gap-2">
              <Languages className="w-4 h-4" />
              {t("settings.language")}
            </h3>
            <div>
              <label className="block text-[#cbd5e1] mb-1 font-medium">{t("settings.language")}</label>
              <select
                value={i18n.language.startsWith("en") ? "en" : "pt-BR"}
                onChange={(e) => {
                  const lang = e.target.value;
                  i18n.changeLanguage(lang);
                  try {
                    localStorage.setItem("tv2all_language", lang);
                  } catch {}
                }}
                className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
              >
                <option value="pt-BR">Português do Brasil (pt-BR)</option>
                <option value="en">English (US / UK)</option>
              </select>
              <span className="text-[10px] text-[#8798ae] mt-1 block">
                {t("settings.languageHelp")}
              </span>
            </div>
          </div>

          <div className="h-px bg-[#273343]" />

          {/* Configurações de Hardware & Cache */}
          <div className="space-y-4">
            <h3 className="text-sm font-bold text-[#38bdf8]">Aceleração de Hardware & Cache (libmpv)</h3>

            <div>
              <label className="block text-[#cbd5e1] mb-1 font-medium">Decodificação de Vídeo</label>
              <select
                value={settings.hwdec || "auto-safe"}
                onChange={(e) => setSettings({ ...settings, hwdec: e.target.value })}
                className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9]"
              >
                <option value="auto-safe">Automática Segura (auto-safe) - Recomendado</option>
                <option value="d3d11va">Direct3D 11 (d3d11va - Nativo Windows)</option>
                <option value="nvdec">NVIDIA NVDEC (nvdec)</option>
                <option value="no">Desativada (Software)</option>
              </select>
            </div>

            <div>
              <label className="block text-[#cbd5e1] mb-1 font-medium">
                Buffer de Rede: {settings.cache_secs || 10} segundos
              </label>
              <input
                type="range"
                min="2"
                max="60"
                value={settings.cache_secs || 10}
                onChange={(e) => setSettings({ ...settings, cache_secs: parseInt(e.target.value, 10) })}
                className="w-full accent-[#0ea5e9] cursor-pointer"
              />
            </div>

            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="block text-[#cbd5e1] font-medium">User-Agent de reprodução</label>
                <button
                  type="button"
                  onClick={() => {
                    setSettings({ ...settings, user_agent: DEFAULT_USER_AGENT });
                    setSettingsError(null);
                  }}
                  className="text-[11px] text-[#38bdf8] hover:text-white"
                >
                  Restaurar padrão
                </button>
              </div>
              <input
                type="text"
                value={settings.user_agent || DEFAULT_USER_AGENT}
                onChange={(e) => {
                  setSettings({ ...settings, user_agent: e.target.value });
                  setSettingsError(null);
                }}
                className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] focus:outline-none focus:border-[#0ea5e9] font-mono text-[11px]"
              />
              <span className="text-[10px] text-[#8798ae] mt-1 block">
                Aplicado ao player nativo em cada nova reprodução. Use um valor curto e sem quebras de linha.
              </span>
            </div>

            {settingsError && (
              <div className="text-xs text-[#fca5a5] bg-[#ef4444]/10 border border-[#ef4444]/30 rounded-lg p-2">
                {settingsError}
              </div>
            )}
          </div>

          <button
            onClick={handleSaveSettings}
            className="flex items-center justify-center gap-2 w-full bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-semibold py-2.5 rounded-lg transition-colors shadow-lg shadow-[#0ea5e9]/20"
          >
            <Save className="w-4 h-4" />
            Salvar Preferências de Conectividade & Hardware
          </button>
        </div>
      )}

      {/* Tab 3: Segurança e Backup */}
      {activeTab === "security" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 text-xs">
          <div className="bg-[#111827] border border-[#273343] rounded-xl p-5">
            <h2 className="text-sm font-bold mb-3 text-[#38bdf8]">Controle Parental</h2>
            <form onSubmit={handleSetPin} className="space-y-3">
              <label className="block text-[#8798ae] font-medium">Cadastrar / Alterar PIN (4 dígitos)</label>
              <input
                type="password"
                maxLength={4}
                required
                placeholder="****"
                value={newPin}
                onChange={(e) => setNewPin(e.target.value)}
                className="w-full bg-[#080d18] border border-[#273343] rounded-lg px-3 py-2 text-[#ebf4ff] text-center tracking-widest text-base focus:outline-none focus:border-[#0ea5e9]"
              />
              <button
                type="submit"
                className="w-full bg-[#0ea5e9] hover:bg-[#38bdf8] text-white font-semibold py-2 rounded-lg transition-colors"
              >
                Definir PIN Seguro (PBKDF2)
              </button>
              {pinSuccess && (
                <div className="text-[#58d38e] text-center font-semibold mt-2">PIN atualizado com sucesso!</div>
              )}
            </form>
          </div>

          <div className="bg-[#111827] border border-[#273343] rounded-xl p-5 space-y-4">
            <h2 className="text-sm font-bold text-[#38bdf8]">Backup de Configurações</h2>
            <p className="text-[#8798ae]">
              Exporte suas fontes e preferências em arquivo JSON seguro (senhas nunca são exportadas).
            </p>
            <div className="flex gap-3">
              <button
                onClick={handleExportBackup}
                className="flex-1 flex items-center justify-center gap-2 bg-[#1f293d] hover:bg-[#273343] text-white py-2.5 rounded-lg transition-colors font-medium"
              >
                <Download className="w-4 h-4 text-[#38bdf8]" />
                Exportar Backup
              </button>
              <button
                onClick={handleImportBackup}
                className="flex-1 flex items-center justify-center gap-2 bg-[#1f293d] hover:bg-[#273343] text-white py-2.5 rounded-lg transition-colors font-medium"
              >
                <Upload className="w-4 h-4 text-[#38bdf8]" />
                Importar Backup
              </button>
            </div>
            {backupStatus && (
              <div
                className={`p-2 rounded-lg border ${
                  backupStatus.type === "success"
                    ? "bg-[#10b981]/10 border-[#10b981]/30 text-[#58d38e]"
                    : backupStatus.type === "error"
                    ? "bg-[#ef4444]/10 border-[#ef4444]/30 text-[#fca5a5]"
                    : "bg-[#0ea5e9]/10 border-[#0ea5e9]/30 text-[#38bdf8]"
                }`}
              >
                {backupStatus.message}
              </div>
            )}
          </div>
        </div>
      )}

      {activeTab === "disclaimer" && (
        <div className="max-w-4xl bg-[#111827] border border-[#273343] rounded-xl p-6 space-y-4 text-xs leading-relaxed">
          <h2 className="text-sm font-bold text-[#38bdf8] flex items-center gap-2">
            <ShieldAlert className="w-4 h-4" />
            Termo de Responsabilidade e Uso
          </h2>
          <p className="text-[#cbd5e1]">
            O TV2All é um aplicativo de reprodução de mídia (media player) de uso geral. Ele não hospeda,
            armazena, distribui, produz ou tem qualquer vínculo com conteúdo audiovisual de terceiros.
          </p>
          <p className="text-[#cbd5e1]">
            O aplicativo funciona exclusivamente como um cliente técnico capaz de se conectar a fontes de
            conteúdo (playlists M3U/M3U8, servidores Xtream Codes ou portais Stalker/Ministra) fornecidas
            e configuradas pelo próprio usuário. O TV2All não fornece, revende, indica ou possui qualquer
            relação comercial com provedores de conteúdo, assinaturas IPTV ou serviços de streaming.
          </p>
          <p className="text-[#cbd5e1]">
            Toda fonte de conteúdo adicionada é de responsabilidade exclusiva do usuário, que declara
            possuir a titularidade legal, licença ou autorização necessária para acessar e reproduzir o
            conteúdo correspondente. O TV2All não verifica, monitora, aprova ou se responsabiliza pela
            legalidade, origem ou conteúdo transmitido pelas fontes cadastradas pelo usuário.
          </p>
          <div className="space-y-2 text-[#cbd5e1]">
            <p>Ao continuar, você declara estar ciente de que:</p>
            <ul className="list-disc space-y-1 pl-5">
              <li>É o único responsável pelas fontes de conteúdo que configurar e utilizar dentro do aplicativo.</li>
              <li>
                O uso do aplicativo para acessar conteúdo protegido por direitos autorais sem a devida
                autorização é de sua exclusiva responsabilidade, sujeito às leis aplicáveis em sua jurisdição.
              </li>
              <li>
                O TV2All e seus desenvolvedores não se responsabilizam por qualquer conteúdo transmitido,
                disponibilidade dos serviços de terceiros, ou consequências decorrentes do uso de fontes não autorizadas.
              </li>
              <li>
                As credenciais e URLs de fontes cadastradas permanecem armazenadas localmente em seu dispositivo,
                sob sua responsabilidade de proteção.
              </li>
            </ul>
          </div>
          <p className="font-semibold text-[#ebf4ff]">
            Ao instalar e usar o TV2All, você confirma ter lido, compreendido e concordado com estes termos.
          </p>
        </div>
      )}

      {activeTab === "about" && (
        <div className="max-w-3xl bg-[#111827] border border-[#273343] rounded-xl p-6 space-y-4 text-xs leading-relaxed">
          <h2 className="text-sm font-bold text-[#38bdf8] flex items-center gap-2">
            <Info className="w-4 h-4" />
            Sobre
          </h2>
          <div className="space-y-2 text-[#cbd5e1]">
            <p>TV2All Desktop Next</p>
            <p>Direitos autorais © 2026 WL Tech. Todos os direitos reservados.</p>
            <p>Desenvolvido por WL Tech.</p>
          </div>
        </div>
      )}
    </div>
  );
}
