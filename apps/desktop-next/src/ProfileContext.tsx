import React, { createContext, useContext, useState, useEffect, useCallback, ReactNode } from "react";
import { SourceProfile } from "./types";
import { fetchProfiles, fetchSettings, updateSettings } from "./api";

interface ProfileContextType {
  profiles: SourceProfile[];
  activeProfile: SourceProfile | null;
  activeProfileId: string | null;
  loading: boolean;
  setActiveProfile: (profileId: string) => Promise<void>;
  refreshProfiles: () => Promise<void>;
}

const ProfileContext = createContext<ProfileContextType | undefined>(undefined);

export function ProfileProvider({ children }: { children: ReactNode }) {
  const [profiles, setProfiles] = useState<SourceProfile[]>([]);
  const [activeProfileId, setActiveProfileIdState] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      const [profs, settings] = await Promise.all([fetchProfiles(), fetchSettings()]);
      setProfiles(profs);

      let targetId: string | null = settings.active_profile_id || null;

      // Se o targetId não existir na lista de perfis salvos, cai para o primeiro perfil ou null
      if (targetId && !profs.some((p) => p.profile_id === targetId)) {
        targetId = profs.length > 0 ? profs[0].profile_id : null;
        if (targetId) {
          await updateSettings({ active_profile_id: targetId });
        }
      } else if (!targetId && profs.length > 0) {
        targetId = profs[0].profile_id;
        await updateSettings({ active_profile_id: targetId });
      }

      setActiveProfileIdState(targetId);
    } catch (err) {
      console.error("Erro ao carregar dados de perfil:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const setActiveProfile = useCallback(
    async (profileId: string) => {
      try {
        await updateSettings({ active_profile_id: profileId });
        setActiveProfileIdState(profileId);
      } catch (err) {
        console.error("Erro ao definir perfil ativo:", err);
        throw err;
      }
    },
    []
  );

  const activeProfile = profiles.find((p) => p.profile_id === activeProfileId) || null;

  return (
    <ProfileContext.Provider
      value={{
        profiles,
        activeProfile,
        activeProfileId,
        loading,
        setActiveProfile,
        refreshProfiles: loadData,
      }}
    >
      {children}
    </ProfileContext.Provider>
  );
}

export function useProfile(): ProfileContextType {
  const context = useContext(ProfileContext);
  if (!context) {
    throw new Error("useProfile deve ser utilizado dentro de um ProfileProvider");
  }
  return context;
}
