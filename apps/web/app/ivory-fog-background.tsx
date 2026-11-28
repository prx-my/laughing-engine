"use client";

import { useEffect, useRef } from "react";
import { createFogLightMap } from "./fog-light-map";
import { createFogRenderer } from "./ivory-fog-renderer";

const FRAME_INTERVAL = 1000 / 30;

export default function IvoryFogBackground() {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const scene = canvas.closest<HTMLElement>("[data-fog-scene]");
    const lights = scene ? createFogLightMap(scene) : null;
    let renderer: ReturnType<typeof createFogRenderer>;
    let frame = 0;
    let lastDraw: number | undefined;
    let elapsed = 0;

    const paint = () => {
      if (!renderer || document.hidden) return;
      const width = canvas.clientWidth;
      const height = canvas.clientHeight;
      if (!width || !height) return;

      renderer.draw(width, height, elapsed, lights?.sample(canvas.getBoundingClientRect()));
      canvas.style.visibility = "visible";
    };

    const animate = (now: number) => {
      frame = 0;
      if (!renderer || document.hidden || motion.matches) return;

      const delta = lastDraw === undefined ? FRAME_INTERVAL : now - lastDraw;
      if (delta >= FRAME_INTERVAL - 2) {
        if (lastDraw !== undefined) elapsed += Math.min(delta, 100) / 1000;
        lastDraw = now;
        paint();
      }
      frame = requestAnimationFrame(animate);
    };

    const syncMotion = () => {
      cancelAnimationFrame(frame);
      lastDraw = undefined;
      if (!renderer || document.hidden) return;

      paint();
      if (!motion.matches) frame = requestAnimationFrame(animate);
    };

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

    const refreshLights = () => {
      lights?.invalidate();
      paint();
    };

    const resize = new ResizeObserver(refreshLights);
    resize.observe(canvas);
    const changes = scene && lights ? new MutationObserver(refreshLights) : null;
    if (scene) changes?.observe(scene, { subtree: true, childList: true, characterData: true, attributeFilter: ["data-fog-light"] });
    canvas.addEventListener("webglcontextlost", loseContext);
    canvas.addEventListener("webglcontextrestored", connect);
    document.addEventListener("visibilitychange", syncMotion);
    motion.addEventListener("change", syncMotion);
    if (lights) {
      document.fonts.addEventListener("loadingdone", refreshLights);
      window.addEventListener("scroll", paint, { passive: true });
    }
    connect();

    return () => {
      cancelAnimationFrame(frame);
      resize.disconnect();
      changes?.disconnect();
      canvas.removeEventListener("webglcontextlost", loseContext);
      canvas.removeEventListener("webglcontextrestored", connect);
      document.removeEventListener("visibilitychange", syncMotion);
      motion.removeEventListener("change", syncMotion);
      document.fonts.removeEventListener("loadingdone", refreshLights);
      window.removeEventListener("scroll", paint);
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
      <canvas
        ref={canvasRef}
        style={{ display: "block", width: "100%", height: "100%", visibility: "hidden" }}
      />
    </div>
  );
}
