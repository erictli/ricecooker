"use client";

import { useEffect, useRef, type CSSProperties } from "react";

// Steam, drawn live: domain-warped noise drifting upward, gathered into a plume that rises off the bottom edge,
// widens and thins out by the middle of the page. Drawn at a fraction of the screen's resolution and scaled up,
// which is cheaper and softens it for free. White on a warm grey page by day, faint white on black at night.
// Holds still for prefers-reduced-motion and stops while the tab is hidden.

const VERT = `
attribute vec2 a;
void main() { gl_Position = vec4(a, 0.0, 1.0); }
`;

const FRAG = `
precision highp float;
uniform vec2 res;
uniform float t;
uniform float strength;
uniform vec2 origin;   // where the plume starts, in 0..1 of the canvas (y up)
uniform float unit;    // the length the sizes below are in, as a share of the canvas height
uniform float spread;  // how wide it gets, in units
uniform float base;    // its half-width at the origin, likewise
uniform float reach;   // how far up it goes before it's gone, likewise
uniform float zoom;    // the size of its features: larger is finer
uniform vec3 tint;
uniform float shade;   // how much darker its side away from the light is (0, flat), so it reads on a light page

float hash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), u.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), u.x), u.y);
}
float fbm(vec2 p) {
  float v = 0.0, a = 0.5;
  mat2 r = mat2(0.8, -0.6, 0.6, 0.8);
  for (int i = 0; i < 5; i++) { v += a * noise(p); p = r * p * 2.02; a *= 0.5; }
  return v;
}

void main() {
  vec2 uv = gl_FragCoord.xy / res;
  float aspect = res.x / res.y;
  // height above the origin, and sideways distance, both in units
  float h = (uv.y - origin.y) / unit;
  float x = (uv.x - origin.x) * aspect / unit;
  // the plume sways a little as it rises
  x += 0.05 * sin(h * 3.0 + t * 0.25) * h;
  vec2 p = vec2(x, h) * zoom;
  p.y -= t * 0.16;                       // the whole field drifts up
  vec2 w = vec2(fbm(p + vec2(0.0, t * 0.05)), fbm(p + vec2(5.2, 1.3) - t * 0.04));
  // a soft body of haze...
  float d = fbm(p * 1.3 + 1.8 * w + vec2(0.0, -t * 0.08));
  // lit from the window on the left: where the haze is thicker a little towards the light, this is in its shadow
  float dl = fbm((p + vec2(-0.3, 0.1)) * 1.3 + 1.8 * w + vec2(0.0, -t * 0.08));
  float lit = clamp(0.5 + (d - dl) * 4.0, 0.0, 1.0);
  float haze = smoothstep(0.40, 0.80, d);
  // ...and thin curling threads through it: ridged noise, stretched upward and bent by the same warp
  vec2 q = vec2(x * 7.0, h * 2.4 - t * 0.22) + 2.6 * w;
  float r = 1.0 - abs(2.0 * fbm(q) - 1.0);
  float threads = pow(r, 7.0) * smoothstep(0.30, 0.60, d);
  float width = base + spread * max(h, 0.0);
  float across = exp(-(x * x) / (width * width));
  float rise = smoothstep(-0.01, 0.04, h) * (1.0 - smoothstep(reach * 0.22, reach, h));
  float a = (0.55 * haze + 0.9 * threads) * across * rise * strength;
  // only where it's thick: thin haze lets the light through, and shaded it would read as smoke
  float shaded = shade * (1.0 - lit) * smoothstep(0.08, 0.45, a);
  // premultiplied, as the canvas is: where there's no steam it's (0, 0, 0, 0), not white with no alpha
  float al = clamp(a, 0.0, 1.0);
  gl_FragColor = vec4(tint * (1.0 - shaded) * al, al);
}
`;

export default function SteamCanvas({
  className = "",
  style,
  origin = [0.5, 0.0],
  unit = 1,
  spread = 0.5,
  strength = 0.9,
  scale = 0.5,
  base = 0.06,
  reach = 0.72,
  zoom = 3.2,
  tint = [1, 1, 1],
  shade = 0,
  speed = 1,
}: {
  className?: string;
  style?: CSSProperties;
  origin?: [number, number];
  /** The length spread, base, reach and zoom are measured in, as a share of the canvas's height (1, its height):
   *  a canvas taller than the plume needs keeps the plume the same size. */
  unit?: number;
  spread?: number;
  strength?: number;
  /** Rendering resolution as a share of the element's CSS pixels. */
  scale?: number;
  base?: number;
  reach?: number;
  zoom?: number;
  tint?: [number, number, number];
  /** How much darker its side away from the light (on the left) is: 0 is flat colour. Helps it read on a light page. */
  shade?: number;
  /** How fast it rises and curls: 1 is as drawn, less is slower. */
  speed?: number;
}) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [ox, oy] = origin;
  const [tr, tg, tb] = tint;

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    // Premultiplied alpha, the default: Safari composites a canvas that isn't premultiplied as if it were opaque,
    // so the whole canvas showed white over the cooker on iPhones.
    const gl = canvas.getContext("webgl", { premultipliedAlpha: true, alpha: true, antialias: false });
    if (!gl) return;
    const sh = (type: number, src: string) => {
      const s = gl.createShader(type)!;
      gl.shaderSource(s, src);
      gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) console.error(gl.getShaderInfoLog(s));
      return s;
    };
    const prog = gl.createProgram()!;
    gl.attachShader(prog, sh(gl.VERTEX_SHADER, VERT));
    gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, FRAG));
    gl.linkProgram(prog);
    gl.useProgram(prog);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, "a");
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const uRes = gl.getUniformLocation(prog, "res");
    const uT = gl.getUniformLocation(prog, "t");
    gl.uniform1f(gl.getUniformLocation(prog, "strength"), strength);
    gl.uniform2f(gl.getUniformLocation(prog, "origin"), ox, oy);
    gl.uniform1f(gl.getUniformLocation(prog, "unit"), unit);
    gl.uniform1f(gl.getUniformLocation(prog, "spread"), spread);
    gl.uniform1f(gl.getUniformLocation(prog, "base"), base);
    gl.uniform1f(gl.getUniformLocation(prog, "reach"), reach);
    gl.uniform1f(gl.getUniformLocation(prog, "zoom"), zoom);
    gl.uniform3f(gl.getUniformLocation(prog, "tint"), tr, tg, tb);
    gl.uniform1f(gl.getUniformLocation(prog, "shade"), shade);
    // one full-screen pass straight into a transparent canvas: no blending, so the steam's colour is as drawn

    const size = () => {
      const r = canvas.getBoundingClientRect();
      canvas.width = Math.max(1, Math.round(r.width * scale));
      canvas.height = Math.max(1, Math.round(r.height * scale));
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform2f(uRes, canvas.width, canvas.height);
    };
    size();
    const ro = new ResizeObserver(size);
    ro.observe(canvas);

    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const t0 = performance.now() - 40000; // start mid-flow, not from an empty frame
    let raf = 0;
    const draw = () => {
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform1f(uT, ((performance.now() - t0) / 1000) * speed);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (!still && !document.hidden) raf = requestAnimationFrame(draw);
    };
    const onVis = () => {
      cancelAnimationFrame(raf);
      if (!document.hidden) draw();
    };
    document.addEventListener("visibilitychange", onVis);
    draw();
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [ox, oy, unit, spread, strength, scale, base, reach, zoom, tr, tg, tb, shade, speed]);

  return <canvas ref={ref} aria-hidden className={className} style={style} />;
}
