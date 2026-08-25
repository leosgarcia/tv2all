import { RefObject, useEffect, useRef } from "react";
import { invoke } from "@tauri-apps/api/core";

interface NativePlayerViewportOptions {
  active: boolean;
  anchorRef: RefObject<HTMLElement | null>;
  fullscreen: boolean;
  fullscreenInsets?: {
    top?: number;
    right?: number;
    bottom?: number;
    left?: number;
  };
  extraDeps?: unknown[];
}

export function useNativePlayerViewport({
  active,
  anchorRef,
  fullscreen,
  fullscreenInsets,
  extraDeps = [],
}: NativePlayerViewportOptions) {
  const lastRectRef = useRef<{ x: number; y: number; w: number; h: number } | null>(null);

  useEffect(() => {
    if (!active) return;

    function updateVideoRect() {
      let x = 0;
      let y = 0;
      let width = 0;
      let height = 0;

      if (fullscreen) {
        x = fullscreenInsets?.left ?? 0;
        y = fullscreenInsets?.top ?? 0;
        width = window.innerWidth - x - (fullscreenInsets?.right ?? 0);
        height = window.innerHeight - y - (fullscreenInsets?.bottom ?? 0);
      } else {
        if (!anchorRef.current) return;
        const rect = anchorRef.current.getBoundingClientRect();
        x = Math.round(rect.left);
        y = Math.round(rect.top);
        width = Math.round(rect.width);
        height = Math.round(rect.height);
      }

      if (width <= 0 || height <= 0) return;

      if (
        lastRectRef.current &&
        lastRectRef.current.x === x &&
        lastRectRef.current.y === y &&
        lastRectRef.current.w === width &&
        lastRectRef.current.h === height
      ) {
        return;
      }

      lastRectRef.current = { x, y, w: width, h: height };
      invoke("player_set_video_rect", { x, y, width, height }).catch(console.error);
    }

    lastRectRef.current = null;
    updateVideoRect();

    const currentAnchor = anchorRef.current;
    let observer: ResizeObserver | null = null;
    if (currentAnchor) {
      observer = new ResizeObserver(() => updateVideoRect());
      observer.observe(currentAnchor);
    }

    const interval = window.setInterval(updateVideoRect, 50);
    window.addEventListener("resize", updateVideoRect);

    return () => {
      if (observer) observer.disconnect();
      window.clearInterval(interval);
      window.removeEventListener("resize", updateVideoRect);
    };
  }, [
    active,
    anchorRef,
    fullscreen,
    fullscreenInsets?.top,
    fullscreenInsets?.right,
    fullscreenInsets?.bottom,
    fullscreenInsets?.left,
    ...extraDeps,
  ]);
}
