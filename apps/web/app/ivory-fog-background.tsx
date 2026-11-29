"use client";

import { useEffect, useRef } from "react";
import { createFogRenderer } from "./ivory-fog-renderer";

const FRAME_INTERVAL = 1000 / 30;
const LAYOUT_TRANSITION_SECONDS = 3.55;
const LAYOUT_TARGETS = {
  landing: { home: 0, login: 0 },
  home: { home: 1, login: 0 },
  login: { home: 0, login: 1 },
};

export default function IvoryFogBackground({ layout = "landing" }: { layout?: keyof typeof LAYOUT_TARGETS }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const destination = useRef(LAYOUT_TARGETS[layout]);
  const sync = useRef<(() => void) | null>(null);

  useEffect(() => {
    destination.current = LAYOUT_TARGETS[layout];
    sync.current?.();
  }, [layout]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let renderer: ReturnType<typeof createFogRenderer>;
    let frame = 0;
    let lastDraw: number | undefined;
    let elapsed = 0;
    const progress = { ...destination.current };

    const paint = () => {
      if (!renderer || document.hidden) return;
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      if (!width || !height) return;

      renderer.draw(width, height, elapsed, progress, destination.current);
      canvas.style.visibility = "visible";
    };

    const animate = (now: number) => {
      frame = 0;
      if (!renderer || document.hidden || motion.matches) return;

      const delta = lastDraw === undefined ? FRAME_INTERVAL : now - lastDraw;
      if (delta >= FRAME_INTERVAL - 2) {
        if (lastDraw !== undefined) {
          elapsed += Math.min(delta, 100) / 1000;
          const step = delta / (1000 * LAYOUT_TRANSITION_SECONDS);
          progress.home += Math.max(-step, Math.min(step, destination.current.home - progress.home));
          progress.login += Math.max(-step, Math.min(step, destination.current.login - progress.login));
        }
        lastDraw = now;
        paint();
      }
      frame = requestAnimationFrame(animate);
    };

    const syncMotion = () => {
      cancelAnimationFrame(frame);
      lastDraw = undefined;
      if (motion.matches) Object.assign(progress, destination.current);
      if (!renderer || document.hidden) return;

      paint();
      if (!motion.matches) frame = requestAnimationFrame(animate);
    };

    sync.current = syncMotion;

    const connect = () => {
      try {
        renderer = createFogRenderer(canvas);
      } catch {
        renderer = null;
      }
      syncMotion();
    };

    const loseContext = (event: Event) => {
      event.preventDefault();
      renderer = null;
      canvas.style.visibility = "hidden";
      syncMotion();
    };

    const resize = new ResizeObserver(paint);
    resize.observe(canvas);
    canvas.addEventListener("webglcontextlost", loseContext);
    canvas.addEventListener("webglcontextrestored", connect);
    document.addEventListener("visibilitychange", syncMotion);
    motion.addEventListener("change", syncMotion);
    connect();

    return () => {
      sync.current = null;
      cancelAnimationFrame(frame);
      resize.disconnect();
      canvas.removeEventListener("webglcontextlost", loseContext);
      canvas.removeEventListener("webglcontextrestored", connect);
      document.removeEventListener("visibilitychange", syncMotion);
      motion.removeEventListener("change", syncMotion);
      renderer?.dispose();
    };
  }, []);

  return (
    <div
      aria-hidden="true"
      style={{
        position: "absolute",
        inset: 0,
        zIndex: -1,
        pointerEvents: "none",
        backgroundColor: "#221711",
        backgroundImage: [
          "radial-gradient(ellipse at 100% 5%, #fff0d3 0%, #e5c498 18%, #bc9066 35%, transparent 68%)",
          "radial-gradient(ellipse at 74% 45%, #b0855c 0%, #5c3c29 36%, transparent 73%)",
          "linear-gradient(146deg, #201410 10%, #322016 54%, #60412d)",
        ].join(", "),
      }}
    >
      <div className="ivory-fog-home-fallback" style={{ opacity: layout === "home" ? 1 : 0 }} />
      <div className="ivory-fog-login-fallback" style={{ opacity: layout === "login" ? 1 : 0 }} />
      <canvas
        ref={canvasRef}
        style={{ display: "block", position: "relative", width: "100%", height: "100%", visibility: "hidden" }}
      />
    </div>
  );
}
