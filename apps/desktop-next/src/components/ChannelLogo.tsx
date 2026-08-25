import React, { useState, useEffect } from "react";
import { Tv } from "lucide-react";
import { fetchChannelLogo } from "../api";

interface ChannelLogoProps {
  logoUrl?: string | null;
  channelName: string;
  className?: string;
  size?: "sm" | "md" | "lg";
}

export const ChannelLogo = React.memo(function ChannelLogo({
  logoUrl,
  channelName,
  className = "",
  size = "md",
}: ChannelLogoProps) {
  const [dataUrl, setDataUrl] = useState<string | null>(null);
  const [hasError, setHasError] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(Boolean(logoUrl));

  useEffect(() => {
    let active = true;

    if (!logoUrl || logoUrl.trim().length < 4) {
      setDataUrl(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    setHasError(false);

    fetchChannelLogo(logoUrl)
      .then((url) => {
        if (active) {
          if (url) {
            setDataUrl(url);
            setHasError(false);
          } else {
            setHasError(true);
          }
          setLoading(false);
        }
      })
      .catch(() => {
        if (active) {
          setHasError(true);
          setLoading(false);
        }
      });

    return () => {
      active = false;
    };
  }, [logoUrl]);

  const sizeClasses = {
    sm: "w-7 h-7 min-w-[28px]",
    md: "w-9 h-9 min-w-[36px]",
    lg: "w-12 h-12 min-w-[48px]",
  }[size];

  // Iniciais do nome do canal para fallback elegante
  const initials = channelName
    .replace(/[^a-zA-Z0-9 ]/g, "")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w[0]?.toUpperCase() || "")
    .join("") || "TV";

  if (dataUrl && !hasError) {
    return (
      <div
        className={`${sizeClasses} bg-[#080d18] border border-[#273343] rounded-lg flex items-center justify-center p-1 overflow-hidden select-none flex-shrink-0 ${className}`}
      >
        <img
          src={dataUrl}
          alt={`Logo do canal ${channelName}`}
          className="w-full h-full object-contain"
          onError={() => setHasError(true)}
          loading="lazy"
        />
      </div>
    );
  }

  return (
    <div
      className={`${sizeClasses} bg-[#111827] border border-[#273343] rounded-lg flex flex-col items-center justify-center select-none flex-shrink-0 text-[#8798ae] ${className}`}
      title={`Canal: ${channelName}`}
    >
      {loading ? (
        <div className="w-3.5 h-3.5 rounded-full border-2 border-[#0ea5e9] border-t-transparent animate-spin" />
      ) : initials.length > 0 ? (
        <span className="text-[10px] font-bold tracking-tight text-[#38bdf8] uppercase">{initials}</span>
      ) : (
        <Tv className="w-3.5 h-3.5 text-[#8798ae]" />
      )}
    </div>
  );
});
