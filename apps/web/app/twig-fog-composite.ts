import { compileFogShader } from "./fog-advection";

const fragmentSource = `
  precision highp float;
  varying vec2 uv;
  uniform sampler2D fog;
  uniform sampler2D wordmark;
  uniform vec4 wordmarkBounds;
  uniform float wordmarkOpacity;
  uniform vec2 pixelSize;

  void main() {
    vec4 backdrop = texture2D(fog, vec2(uv.x, 1.0 - uv.y));
    vec3 color = backdrop.rgb;
    vec2 padding = 2.0 * pixelSize;
    if (wordmarkOpacity > 0.0 && all(greaterThanEqual(uv, wordmarkBounds.xy - padding))
        && all(lessThan(uv, wordmarkBounds.xy + wordmarkBounds.zw + padding))) {
      vec2 markUV = (uv - wordmarkBounds.xy) / wordmarkBounds.zw;
      // Leave room for adjacent fragments to compute texture derivatives at the edge.
      vec4 mark = texture2D(wordmark, markUV);
      vec2 inside = step(vec2(0.0), markUV) * (1.0 - step(vec2(1.0), markUV));
      float darkInk = smoothstep(0.198, 0.222, backdrop.a);
      vec3 ivoryInk = vec3(243.0, 233.0, 216.0) / 255.0;
      vec3 espressoInk = vec3(56.0, 34.0, 24.0) / 255.0;
      vec3 textureColor = mark.rgb / max(mark.a, 0.0001);
      float detail = dot(textureColor - ivoryInk, vec3(0.2126, 0.7152, 0.0722));
      vec3 ink = mix(ivoryInk + detail * 1.05, espressoInk + clamp(detail * 0.36, -0.075, 0.055), darkInk);
      color = mix(color, clamp(ink, 0.0, 1.0), mark.a * wordmarkOpacity * inside.x * inside.y);
    }
    gl_FragColor = vec4(color, 1.0);
  }
`;

const MAX_COMPOSITE_PIXELS = 8_300_000;

export type FogWordmark = {
  image: HTMLImageElement;
  bounds: [number, number, number, number];
  opacity: number;
};

export function createFogComposite(gl: WebGLRenderingContext, vertex: WebGLShader) {
  const program = gl.createProgram();
  const fragment = compileFogShader(gl, gl.FRAGMENT_SHADER, fragmentSource);
  const framebuffer = gl.createFramebuffer();
  const fogTexture = gl.createTexture();
  const wordmarkTexture = gl.createTexture();

  if (program && fragment) {
    gl.attachShader(program, vertex);
    gl.attachShader(program, fragment);
    gl.bindAttribLocation(program, 0, "position");
    gl.linkProgram(program);
  }
  gl.deleteShader(fragment);

  const dispose = () => {
    gl.deleteProgram(program);
    gl.deleteFramebuffer(framebuffer);
    gl.deleteTexture(fogTexture);
    gl.deleteTexture(wordmarkTexture);
  };
  if (!program || !framebuffer || !fogTexture || !wordmarkTexture || !gl.getProgramParameter(program, gl.LINK_STATUS)) {
    dispose();
    return null;
  }

  gl.useProgram(program);
  gl.uniform1i(gl.getUniformLocation(program, "fog"), 0);
  gl.uniform1i(gl.getUniformLocation(program, "wordmark"), 1);
  const bounds = gl.getUniformLocation(program, "wordmarkBounds");
  const opacity = gl.getUniformLocation(program, "wordmarkOpacity");
  const pixelSize = gl.getUniformLocation(program, "pixelSize");
  const [maxWidth, maxHeight] = gl.getParameter(gl.MAX_VIEWPORT_DIMS) as Int32Array;
  let fogWidth = 0;
  let fogHeight = 0;
  let uploadedSource = "";
  let failedSource = "";

  return {
    prepare(wordmark: FogWordmark, width: number, height: number) {
      const source = wordmark.image.currentSrc;
      if (!source || source === failedSource) return false;
      if (uploadedSource !== source) {
        try {
          // Power-of-two dimensions support mipmaps in WebGL 1.
          const bitmap = document.createElement("canvas");
          bitmap.width = 1024;
          bitmap.height = 256;
          const context = bitmap.getContext("2d");
          if (!context) return false;
          context.drawImage(wordmark.image, 0, 0, bitmap.width, bitmap.height);
          gl.activeTexture(gl.TEXTURE1);
          gl.bindTexture(gl.TEXTURE_2D, wordmarkTexture);
          gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
          gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, bitmap);
          gl.generateMipmap(gl.TEXTURE_2D);
          gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
          if (gl.getError() !== gl.NO_ERROR) {
            failedSource = source;
            return false;
          }
          uploadedSource = source;
        } catch {
          failedSource = source;
          return false;
        } finally {
          gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
        }
      }

      gl.bindFramebuffer(gl.FRAMEBUFFER, framebuffer);
      if (fogWidth !== width || fogHeight !== height) {
        gl.activeTexture(gl.TEXTURE0);
        gl.bindTexture(gl.TEXTURE_2D, fogTexture);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, width, height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, fogTexture, 0);
        if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) {
          gl.bindFramebuffer(gl.FRAMEBUFFER, null);
          return false;
        }
        fogWidth = width;
        fogHeight = height;
      }
      return true;
    },
    outputSize(width: number, height: number) {
      const scale = Math.min(window.devicePixelRatio || 1, maxWidth / width, maxHeight / height,
        Math.sqrt(MAX_COMPOSITE_PIXELS / (width * height)));
      return [Math.max(1, Math.round(width * scale)), Math.max(1, Math.round(height * scale))] as const;
    },
    draw(wordmark: FogWordmark, width: number, height: number) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.viewport(0, 0, width, height);
      gl.useProgram(program);
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, fogTexture);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, wordmarkTexture);
      gl.uniform4f(bounds, ...wordmark.bounds);
      gl.uniform1f(opacity, wordmark.opacity);
      gl.uniform2f(pixelSize, 1 / width, 1 / height);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
    dispose,
  };
}
