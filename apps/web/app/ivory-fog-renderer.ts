import type { FogLightMap } from "./fog-light-map";

const vertexSource = `
  attribute vec2 position;
  varying vec2 uv;

  void main() {
    uv = vec2(position.x * 0.5 + 0.5, 0.5 - position.y * 0.5);
    gl_Position = vec4(position, 0.0, 1.0);
  }
`;

const fragmentSource = `
  precision highp float;
  varying vec2 uv;
  uniform vec2 viewport;
  uniform float seconds;
  uniform sampler2D textLightMap;
  uniform bool hasTextLight;

  float hash(vec2 p) {
    vec3 n = fract(vec3(p.xyx) * 0.1031);
    n += dot(n, n.yzx + 33.33);
    return fract((n.x + n.y) * n.z);
  }

  float noise(vec2 p) {
    vec2 cell = floor(p);
    vec2 f = fract(p);
    vec2 weight = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(cell), hash(cell + vec2(1.0, 0.0)), weight.x),
               mix(hash(cell + vec2(0.0, 1.0)), hash(cell + 1.0), weight.x), weight.y);
  }

  // Different frequencies give the haze larger folds and finer wisps.
  float fog(vec2 p) {
    mat2 turn = mat2(1.62, -1.23, 1.23, 1.62);
    float value = 0.54 * noise(p);
    p = turn * p + 11.4;
    value += 0.27 * noise(p);
    p = turn * p + 11.4;
    value += 0.13 * noise(p);
    return value + 0.06 * noise(turn * p + 11.4);
  }

  vec3 ivoryPalette(float light) {
    vec3 color = mix(vec3(0.094, 0.060, 0.045), vec3(0.200, 0.122, 0.081),
                     smoothstep(0.0, 0.32, light));
    color = mix(color, vec3(0.480, 0.321, 0.214), smoothstep(0.15, 0.63, light));
    color = mix(color, vec3(0.755, 0.585, 0.407), smoothstep(0.36, 0.78, light));
    return mix(color, vec3(0.990, 0.937, 0.821), smoothstep(0.55, 1.0, light));
  }

  float motes(vec2 position, float grid, vec2 speed, float seed) {
    vec2 point = position * grid + speed * seconds;
    vec2 cell = floor(point);
    float chance = hash(cell + seed);
    vec2 offset = vec2(hash(cell + seed + 9.14), hash(cell + seed + 20.81));
    vec2 center = 0.18 + 0.64 * offset;
    center += 0.052 * sin(seconds * vec2(0.18, 0.25) + offset * 19.0);
    float radius = mix(0.009, 0.032, hash(cell + seed + 42.7));
    float distance = length(fract(point) - center);
    float intensity = smoothstep(0.50, 0.94, chance);
    return (1.0 - smoothstep(radius * 0.20, radius * 1.85, distance)) * intensity;
  }

  float textScattering(vec2 at, float aspect, vec2 curl) {
    vec2 metric = vec2(1.0 / aspect, 1.0);
    vec2 wind = (vec2(0.90, -0.37) + curl * 0.90) * metric;
    vec2 crosswind = vec2(0.38, 0.92) * metric;
    vec2 air = at + curl * metric * 0.017;
    float sum = 0.0;

    // The widening samples carry the glyph light into successive folds of fog.
    for (int sampleIndex = 0; sampleIndex < 6; sampleIndex++) {
      float step = float(sampleIndex) / 5.0;
      float distance = 0.004 + 0.147 * step * step;
      vec2 origin = air - wind * distance;
      vec2 spread = crosswind * (0.006 + step * 0.029);
      float density = texture2D(textLightMap, origin).a * 0.40;
      density += texture2D(textLightMap, origin + spread).a * 0.30;
      density += texture2D(textLightMap, origin - spread).a * 0.30;
      sum += density * (1.0 - step * 0.70);
    }

    return pow(sum / 3.9, 0.81);
  }

  void main() {
    float aspect = viewport.x / viewport.y;
    vec2 drift = vec2(-0.023, 0.010) * seconds;
    vec2 space = uv * vec2(mix(1.03, 1.76, smoothstep(0.55, 1.85, aspect)), 1.0);
    vec2 curl = vec2(fog(space * 1.75 + drift * 0.53 + 7.2),
                     fog(space * 1.60 - drift * 0.68 + 23.4)) - 0.5;
    float body = fog(space * 2.47 + curl * 1.43 + drift + vec2(12.1, 8.4));

    // Stretch a second moving field along the diagonal of the light.
    vec2 diagonal = vec2(dot(space, vec2(0.88, -0.48)), dot(space, vec2(0.48, 0.88)));
    vec2 filament = diagonal * vec2(2.25, 11.5);
    filament += vec2(curl.x * 1.3, curl.y * 4.1) + drift * vec2(1.6, 1.25);
    float silk = fog(filament + vec2(5.7, 18.2));

    vec2 source = vec2(1.05 + 0.025 * sin(seconds * 0.085), 0.035);
    vec2 lightDistance = (uv - source) * vec2(0.93, 1.06);
    float glow = exp(-2.4 * dot(lightDistance, lightDistance));
    float slope = uv.x - 0.66 * uv.y - 0.32;
    float veil = smoothstep(-0.28, 0.54, slope + (body - 0.52) * 0.84 + (silk - 0.50) * 0.23);
    float light = 0.048 + glow * 0.545 + veil * 0.415;
    light += (body - 0.51) * (0.16 + glow * 0.22);
    light += (silk - 0.51) * (0.07 + 0.22 * veil);
    float lowHaze = (uv.y + 0.27 * uv.x - 0.65 - curl.y * 0.13) * 7.8;
    light += 0.07 * exp(-lowHaze * lowHaze) * body;
    light = clamp(light, 0.0, 0.975);

    vec3 color = ivoryPalette(light);
    float lettering = 0.0;
    if (hasTextLight) {
      float scattering = textScattering(uv, aspect, curl);
      lettering = scattering * (0.53 + body * 0.75 + silk * 0.37) * (1.0 - light * 0.28);
      color += vec3(1.0, 0.83, 0.61) * lettering * 0.48;
    }
    vec2 dustPosition = uv * vec2(aspect, 1.0);
    float dust = motes(dustPosition, 16.0, vec2(-0.064, 0.026), 13.7);
    dust += 0.52 * motes(dustPosition, 28.0, vec2(-0.097, 0.037), 84.2);
    float dustLight = 0.016 + 0.105 * smoothstep(0.13, 0.72, light) * (1.0 - 0.5 * light);
    color += vec3(1.0, 0.90, 0.71) * dust * (dustLight + lettering * 0.14);

    // Mostly stationary film grain with a small changing component.
    vec2 pixel = floor(gl_FragCoord.xy);
    float fixedGrain = hash(pixel + 73.3) - 0.5;
    float movingGrain = hash(pixel + floor(seconds * 11.0) * vec2(41.1, 67.7)) - 0.5;
    float paper = noise(pixel * 0.43 + 9.4) - 0.5;
    float grain = fixedGrain * 0.049 + movingGrain * 0.014 + paper * 0.024;
    color += grain * mix(0.64, 1.08, smoothstep(0.05, 0.72, light));

    gl_FragColor = vec4(color, 1.0);
  }
`;

const MAX_PIXELS = 850_000;

function compile(gl: WebGLRenderingContext, type: number, source: string) {
  const shader = gl.createShader(type);
  if (!shader) return null;

  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (gl.getShaderParameter(shader, gl.COMPILE_STATUS)) return shader;

  gl.deleteShader(shader);
  return null;
}

export function createFogRenderer(canvas: HTMLCanvasElement) {
  const gl = canvas.getContext("webgl", {
    alpha: false,
    antialias: false,
    depth: false,
    powerPreference: "low-power",
  });
  if (!gl) return null;

  const program = gl.createProgram();
  const vertex = compile(gl, gl.VERTEX_SHADER, vertexSource);
  const fragment = compile(gl, gl.FRAGMENT_SHADER, fragmentSource);
  const triangle = gl.createBuffer();
  const lightTexture = gl.createTexture();

  if (program && vertex && fragment) {
    gl.attachShader(program, vertex);
    gl.attachShader(program, fragment);
    gl.linkProgram(program);
  }
  gl.deleteShader(vertex);
  gl.deleteShader(fragment);

  if (!program || !triangle || !lightTexture || !gl.getProgramParameter(program, gl.LINK_STATUS)) {
    gl.deleteProgram(program);
    gl.deleteBuffer(triangle);
    gl.deleteTexture(lightTexture);
    return null;
  }

  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, triangle);
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  const position = gl.getAttribLocation(program, "position");
  gl.enableVertexAttribArray(position);
  gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);

  const viewport = gl.getUniformLocation(program, "viewport");
  const time = gl.getUniformLocation(program, "seconds");
  const hasTextLight = gl.getUniformLocation(program, "hasTextLight");

  gl.activeTexture(gl.TEXTURE0);
  gl.bindTexture(gl.TEXTURE_2D, lightTexture);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  gl.uniform1i(gl.getUniformLocation(program, "textLightMap"), 0);
  let uploadedRevision = -1;
  let textureWidth = 1;
  let textureHeight = 1;

  return {
    draw(width: number, height: number, seconds: number, lightMap?: FogLightMap) {
      const scale = Math.min(window.devicePixelRatio || 1, 1.15, Math.sqrt(MAX_PIXELS / (width * height)));
      const pixelWidth = Math.max(1, Math.round(width * scale));
      const pixelHeight = Math.max(1, Math.round(height * scale));

      if (canvas.width !== pixelWidth || canvas.height !== pixelHeight) {
        canvas.width = pixelWidth;
        canvas.height = pixelHeight;
      }

      gl.viewport(0, 0, pixelWidth, pixelHeight);
      gl.uniform2f(viewport, width, height);
      gl.uniform1f(time, seconds);
      gl.uniform1i(hasTextLight, lightMap ? 1 : 0);
      if (lightMap && lightMap.revision !== uploadedRevision) {
        const source = lightMap.canvas;
        if (source.width === textureWidth && source.height === textureHeight) {
          gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, source);
        } else {
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
          textureWidth = source.width;
          textureHeight = source.height;
        }
        uploadedRevision = lightMap.revision;
      }
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    dispose() {
      gl.deleteProgram(program);
      gl.deleteBuffer(triangle);
      gl.deleteTexture(lightTexture);
    },
  };
}
