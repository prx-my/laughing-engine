const MAX_SIDE = 576;
const SOURCE_SELECTOR = "[data-fog-light]";

export type FogLightMap = { canvas: HTMLCanvasElement; revision: number };

function rasterize(element: HTMLElement, bounds: DOMRect, scale: number) {
  const surface = document.createElement("canvas");
  surface.width = Math.max(1, Math.ceil(bounds.width * scale));
  surface.height = Math.max(1, Math.ceil(bounds.height * scale));
  const ink = surface.getContext("2d");
  if (!ink) return null;

  const style = getComputedStyle(element);
  ink.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
  ink.letterSpacing = style.letterSpacing === "normal" ? "0px" : style.letterSpacing;
  ink.scale(scale, scale);
  ink.fillStyle = "white";
  const descent = ink.measureText("Hg").fontBoundingBoxDescent ?? Number.parseFloat(style.fontSize) * 0.24;
  const range = document.createRange();
  const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);

  // The range supplies the real wrapped lines and their on-screen positions.
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const text = node.textContent ?? "";
    let line: { start: number; end: number; x: number; top: number; bottom: number } | undefined;

    const paintLine = () => {
      if (!line) return;
      ink.fillText(text.slice(line.start, line.end), line.x - bounds.left, line.bottom - bounds.top - descent);
    };

    for (let index = 0; index < text.length; index++) {
      if (text[index] === "\n") continue;
      range.setStart(node, index);
      range.setEnd(node, index + 1);
      const rect = range.getBoundingClientRect();
      if (!rect.width) continue;

      if (!line || Math.abs(rect.top - line.top) > 1) {
        paintLine();
        line = { start: index, end: index + 1, x: rect.left, top: rect.top, bottom: rect.bottom };
      } else {
        line.end = index + 1;
      }
    }
    paintLine();
  }

  return surface;
}

function revealMask(context: CanvasRenderingContext2D, width: number, height: number, edge: number) {
  const angle = 147 * Math.PI / 180;
  const dx = Math.sin(angle);
  const dy = -Math.cos(angle);
  const length = dx * width + dy * height;
  const x = width / 2 - dx * length / 2;
  const y = height / 2 - dy * length / 2;
  const gradient = context.createLinearGradient(x, y, x + dx * length, y + dy * length);
  const solid = (edge - 13) / 100;
  const clear = (edge + 6) / 100;
  const clamp = (value: number) => Math.min(1, Math.max(0, value));
  const opacity = (position: number) => clamp((clear - position) / (clear - solid));

  for (const position of [0, clamp(solid), clamp(clear), 1]) {
    gradient.addColorStop(position, `rgba(255, 255, 255, ${opacity(position)})`);
  }
  context.globalCompositeOperation = "destination-in";
  context.fillStyle = gradient;
  context.fillRect(0, 0, width, height);
}

export function createFogLightMap(scene: HTMLElement) {
  const map = document.createElement("canvas");
  const layer = document.createElement("canvas");
  const output = map.getContext("2d");
  const scratch = layer.getContext("2d");
  if (!output || !scratch) return null;

  let scale = 1;
  let dirty = true;
  let revision = 0;
  let previousFrame = "";
  let sources: { element: HTMLElement; glyphs: HTMLCanvasElement }[] = [];

  return {
    invalidate() { dirty = true; },
    sample(view: DOMRect): FogLightMap | undefined {
      const nextScale = Math.min(1, MAX_SIDE / Math.max(view.width, view.height));
      const width = Math.max(1, Math.round(view.width * nextScale));
      const height = Math.max(1, Math.round(view.height * nextScale));
      if (width !== map.width || height !== map.height || nextScale !== scale) {
        map.width = width;
        map.height = height;
        scale = nextScale;
        dirty = true;
      }

      if (dirty) {
        sources = Array.from(scene.querySelectorAll<HTMLElement>(SOURCE_SELECTOR)).flatMap((element) => {
          const bounds = element.getBoundingClientRect();
          if (!bounds.width || !bounds.height) return [];
          const glyphs = rasterize(element, bounds, scale);
          return glyphs ? [{ element, glyphs }] : [];
        });
      }

      const visible = sources.flatMap(({ element, glyphs }, index) => {
        const style = getComputedStyle(element);
        const progress = Number.parseFloat(style.getPropertyValue("--fog-light-reveal"));
        const edge = Number.isFinite(progress) ? Math.min(113, Math.round(progress * 2) / 2) : 113;
        if (edge <= -6 || style.visibility !== "visible") return [];

        const bounds = element.getBoundingClientRect();
        if (!bounds.width || !bounds.height) return [];
        const x = Math.round((bounds.left - view.left) * scale);
        const y = Math.round((bounds.top - view.top) * scale);
        return [{ glyphs, index, edge, x, y }];
      });

      const key = visible.map(({ index, edge, x, y }) => `${index}:${edge}:${x}:${y}`).join(";");
      if (dirty || key !== previousFrame) {
        dirty = false;
        previousFrame = key;
        revision++;
        output.clearRect(0, 0, width, height);
        output.filter = "blur(1px)";

        for (const { glyphs, edge, x, y } of visible) {
          if (edge >= 113) {
            output.drawImage(glyphs, x, y);
          } else {
            layer.width = glyphs.width;
            layer.height = glyphs.height;
            scratch.drawImage(glyphs, 0, 0);
            revealMask(scratch, layer.width, layer.height, edge);
            output.drawImage(layer, x, y);
          }
        }
      }

      return visible.length ? { canvas: map, revision } : undefined;
    },
  };
}
