"use client";

import { useEffect, useRef } from "react";
import points from "./cooker-points.json";

const vertex = `
attribute vec2 position;
void main() { gl_Position = vec4(position, 0., 1.); }
`;

const fragment = `
precision highp float;
uniform vec2 size;
uniform float t;
uniform float heat;
uniform float lid;
uniform vec2 vent;
uniform vec2 rice;

float hash(vec2 p) {
  vec3 v = fract(p.xyx * vec3(.1031,.103,.0973));
  v += dot(v, v.yzx + 33.33);
  return fract((v.x + v.y) * v.z);
}

float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  vec2 u = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i+vec2(1,0)), u.x),
             mix(hash(i+vec2(0,1)), hash(i+vec2(1,1)), u.x), u.y);
}

float fbm(vec2 p) {
  float n = 0., a = .5;
  mat2 rot = mat2(.8,-.6,.6,.8);
  for (int i = 0; i < 5; i++) {
    n += a * noise(p);
    p = rot * p * 2.04 + 7.;
    a *= .5;
  }
  return n;
}

uniform float sinceLift;
uniform float sinceSeal;

float vapor(vec2 p, float broad) {
  float h = max(0., p.y);
  float reach = mix(.416, .49, broad);
  if (p.y < -.034 || p.y > reach || abs(p.x) > .31) return 0.;
  // Steam already in the air rises away when the source shuts off. The
  // vent shoots a thin jet, the bowl releases a much slower, wider cloud.
  // The first puff rises faster as the seal breaks.
  float age = h / mix(.21, .165, broad);
  float distanceToFront = mix(sinceSeal, sinceLift + .38*min(1.,sinceLift*3.), broad) - age;
  float tail = mix(sinceLift, sinceSeal, broad);
  float source = smoothstep(-.22, .12, distanceToFront);
  if (tail < mix(sinceSeal, sinceLift, broad)) {
    source *= smoothstep(-.15, .09, age - tail) * exp(-2.4 * tail);
  }
  if (source <= 0.) return 0.;
  // Curl a sheet of cooling air around a faster core. Distort it in
  // moving coordinates so that the thin filaments travel up together.
  float height = smoothstep(.0, .28, h);
  vec2 q = p * vec2(10., 6.2) - vec2(0., t * mix(1.08,.76,broad));
  vec2 flow = vec2(fbm(q + vec2(t*.14,0.)), fbm(q + vec2(6.7,1.5) - t*.09)) - .49;
  float x = p.x + h * (.14*sin(t*.86-age*1.2) + flow.x*.74);
  q.x = x * 10.;
  q += (1.1 + 1.65*height) * flow;
  float width = .007 + h*.255 + .133*broad;
  float envelope = exp(-x*x/(width*width));
  float strand = fbm(q*vec2(1.85, .82) + flow*.74);
  float veil = fbm(q + vec2(.18,-t*.12));
  float filament = pow(max(0., 1.-abs(2.*strand-1.)), 5.);
  float density = .15 + .62*smoothstep(.2,.72,veil) + .76*filament;
  // A nearly continuous white column directly above the slot.
  density = mix(.75, density, max(broad, smoothstep(.008,.043,h)));
  // Fresh steam hangs low across the rice before separating into wisps.
  // Keep the layer diffuse and taper it inside the lip of the pan.
  float low = broad * (1. - smoothstep(.018, .114, h));
  density = mix(density, .78 + .46*veil, low);
  float pulse = .88 + .12*sin(t*2.8-age*3.1);
  float fade = smoothstep(-.002-.03*broad,.003,p.y) * (1.-smoothstep(.086,reach,h));
  float release = broad * (1. - smoothstep(.14,1.,sinceLift)) * .28;
  return (mix(.88,.36,broad) + .215*low + release) * source * density * envelope * pulse *
    fade * (1. - smoothstep(.23,.31,abs(p.x)));
}

void main() {
  vec2 uv = gl_FragCoord.xy / size;
  // The top of the lid passes in front of the vent's last plume.
  float jet = vapor(uv - vent, 0.) * (1. - smoothstep(.05,.29,lid));
  float mist = vapor(uv - rice, 1.) * smoothstep(.12,.66,lid);
  // In the bowl the deepest layer of vapor pools along the front.
  // Follow the lip and fade away before the far edge of the rice.
  vec2 p = uv - rice;
  float r2 = (p.x/.15)*(p.x/.15);
  float rim = -.027 + .023*r2 + .007*r2*r2;
  float pool = smoothstep(rim, rim+.003, p.y) *
    (1.-smoothstep(-.006,.05,p.y+.036*r2)) * (1.-smoothstep(.08,1.,r2));
  float eddy = sin(t*1.53 + 34.*p.x + 13.*p.y) * sin(.93*t - 19.*p.x + 42.*p.y);
  pool *= smoothstep(.08,.38,lid) * (.88 + .12*eddy);
  float alpha = min(.96, (jet + mist) * heat);
  alpha += (1.-alpha) * pool * sqrt(heat) * 0.6;
  // The warm white steam picks up a little blue skylight in its shade.
  // Keep a shaded edge visible over the near-white background.
  float edge = smoothstep(.12,.48,jet+mist);
  vec3 color = mix(vec3(.78,.795,.82), vec3(1.), edge);
  color = mix(color, vec3(1.,.993,.977), smoothstep(.03,.30,mist+pool));
  gl_FragColor = vec4(color * alpha, alpha);
}
`;

export default function SteamCanvas({ openness, heat }: { openness: number; heat: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const settings = useRef({ openness, heat });
  const refresh = useRef<() => void>(() => {});

  useEffect(() => {
    settings.current = { openness, heat };
    refresh.current();
  }, [openness, heat]);

  useEffect(() => {
    const canvas = ref.current!;
    const gl = canvas.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false });
    if (!gl) return;
    const program = gl.createProgram()!;
    for (const [kind, source] of [
      [gl.VERTEX_SHADER, vertex],
      [gl.FRAGMENT_SHADER, fragment],
    ] as const) {
      const shader = gl.createShader(kind)!;
      gl.shaderSource(shader, source);
      gl.compileShader(shader);
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
      console.error(gl.getProgramInfoLog(program));
      gl.deleteProgram(program);
      return;
    }
    gl.useProgram(program);
    const buffer = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buffer);
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    const position = gl.getAttribLocation(program, "position");
    gl.enableVertexAttribArray(position);
    gl.vertexAttribPointer(position, 2, gl.FLOAT, false, 0, 0);
    const uniform = (name: string) => gl.getUniformLocation(program, name);
    const time = uniform("t"),
      power = uniform("heat"),
      lid = uniform("lid"),
      size = uniform("size");
    for (const [key, [x, y]] of [
      ["vent", points.vent],
      ["rice", points.bowl],
    ] as const) {
      gl.uniform2f(uniform(key), x / 1000, 1 - y / 1000);
    }

    const motion = matchMedia("(prefers-reduced-motion: reduce)");
    const lift = uniform("sinceLift"),
      seal = uniform("sinceSeal");
    let raf = 0,
      last = 0,
      temperature = settings.current.heat;
    let lifted = settings.current.openness > 0.1,
      changed = -10;
    const draw = (now: number) => {
      raf = 0;
      if (document.hidden) return;
      const { openness, heat } = settings.current;
      if (!motion.matches && now - last < 1000 / 64) {
        raf = requestAnimationFrame(draw);
        return;
      }
      const dt = Math.min((now - last) / 1000, 0.1);
      last = now;
      temperature += (heat - temperature) * (motion.matches ? 1 : 1 - Math.exp(-dt * 2));
      if (Math.abs(heat - temperature) < 0.01) temperature = heat;
      const isOpen = openness > 0.1;
      if (lifted !== isOpen) {
        lifted = isOpen;
        changed = now / 1000;
      }
      const elapsed = motion.matches ? 10 : Math.min(10, now / 1000 - changed);
      gl.uniform1f(time, motion.matches ? 27 : now / 1000);
      gl.uniform1f(power, temperature);
      gl.uniform1f(lift, lifted ? elapsed : 20);
      gl.uniform1f(seal, lifted ? 20 : elapsed);
      gl.uniform1f(lid, openness);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      if (!motion.matches && temperature > 0) raf = requestAnimationFrame(draw);
    };
    const update = () => {
      if (!raf) raf = requestAnimationFrame(draw);
    };
    refresh.current = update;
    const resize = () => {
      // Soft transparent vapor needs only a fraction of the full resolution.
      canvas.width = canvas.height = Math.max(1, Math.min(900, Math.round(canvas.clientWidth * 0.62)));
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform2f(size, canvas.width, canvas.height);
      update();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    resize();
    document.addEventListener("visibilitychange", update);
    motion.addEventListener("change", update);
    return () => {
      cancelAnimationFrame(raf);
      observer.disconnect();
      motion.removeEventListener("change", update);
      document.removeEventListener("visibilitychange", update);
      gl.deleteBuffer(buffer);
      gl.deleteProgram(program);
    };
  }, []);

  return <canvas ref={ref} aria-hidden className="absolute inset-0 size-full" />;
}
