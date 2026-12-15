// Short, quiet mechanical sounds. The hinge settles when the last frame arrives.
type Cue = "release" | "stop" | "close" | "cook" | "pause" | "finish";

// Amaryllis, the traditional finish tune. Pitches are semitones above C6.
const melody = [
  [7, 1], [9, 1],
  [7, 1], [12, 1], [7, 1], [9, 1],
  [7, 2], [9, 1], [9, 1],
  [7, 1], [9, 1], [7, 0.5], [5, 0.5], [4, 0.5], [2, 0.5],
  [0, 2],
];
const beat = 0.2;
export const finishSeconds = melody.reduce((sum, [, beats]) => sum + beats, 0) * beat;

function finishTune(rate: number) {
  // A single buffer keeps the rhythm steady while the lid images decode.
  const samples = new Float32Array(Math.ceil(rate * finishSeconds));
  let offset = 0;
  for (const [pitch, beats] of melody) {
    const hz = 1046.5 * 2 ** (pitch / 12);
    const duration = beats * beat - 0.024;
    const start = Math.round(rate * offset);
    for (let i = 0; i < rate * duration; i++) {
      const t = i / rate;
      const phase = 2 * Math.PI * hz * t;
      const envelope = Math.min(1, t / 0.007, (duration - t) / (pitch === 0 ? 0.15 : 0.03));
      samples[start + i] = 0.018 * envelope ** 2 * Math.exp(-t * 1.8) * (Math.sin(phase) + 0.06 * Math.sin(2 * phase));
    }
    offset += beats * beat;
  }
  return samples;
}

export function samplesFor(cue: Cue, rate: number, hot = false) {
  if (cue === "finish") return finishTune(rate);
  if (cue === "cook" || cue === "pause") {
    // A rounded single tone with a slightly lower, shorter confirmation on stop.
    const start = cue === "cook";
    const hz = start ? 1568 : 1175;
    const duration = start ? 0.099 : 0.075;
    const samples = new Float32Array(Math.ceil(rate * duration));
    for (let i = 0; i < samples.length; i++) {
      const t = i / rate;
      const envelope = Math.min(1, t / 0.008, (duration - t) / 0.035);
      samples[i] = 0.022 * envelope ** 2 * Math.sin(2 * Math.PI * hz * t);
    }
    return samples;
  }

  const samples = new Float32Array(Math.ceil(rate * (cue === "release" ? 0.65 : 0.15)));
  let seed = 5513;
  const noise = () => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 2147483648 - 1;
  };
  // One muted contact. Dampen the upper frequencies very quickly so the
  // housing doesn't ring like a pitched instrument.
  const release = cue === "release";
  const pitch = release ? 490 : 220;
  const gain = release ? 0.033 : cue === "stop" ? 0.016 : 0.046;
  const lowPass = 1 - Math.exp((-2 * Math.PI * (release ? 3100 : 1900)) / rate);
  const bodyPass = 1 - Math.exp((-2 * Math.PI * 470) / rate);
  let fast = 0,
    slow = 0;
  for (let i = 0; i < samples.length; i++) {
    const t = i / rate;
    fast += (noise() - fast) * lowPass;
    slow += (fast - slow) * bodyPass;
    const angle = 2 * Math.PI * pitch * t;
    const click = (fast - slow) * Math.exp(-t * 215);
    const body = Math.sin(angle) * Math.exp(-t * (release ? 155 : 95));
    samples[i] = gain * Math.min(1, t * 1700) * (1.4 * click + 0.65 * body);
    if (release) {
      // Low friction through the swing, with a little escaping air when hot.
      const glide = Math.sin((Math.PI * t) / 0.65) ** 2;
      const air = hot ? Math.max(0, 1 - Math.abs((t - 0.12) / (t < 0.12 ? 0.1 : 0.39))) ** 2 : 0;
      samples[i] += 0.012 * slow * glide + 0.007 * (fast - slow) * air;
    }
  }
  return samples;
}

export function enableSound(existing: AudioContext | null) {
  try {
    // A closed context cannot be restarted. Safari can also report an
    // interrupted context after a tab switch or a change of audio output.
    const ctx = existing && existing.state !== "closed" ? existing : new AudioContext();
    if (ctx.state !== "running") void ctx.resume().catch(() => {});
    return ctx;
  } catch {
    return null;
  }
}

export function sound(ctx: AudioContext | null, cue: Cue, hot = false) {
  if (!ctx || ctx.state === "closed") return;
  const data = samplesFor(cue, ctx.sampleRate, hot);
  const buffer = ctx.createBuffer(1, data.length, ctx.sampleRate);
  buffer.getChannelData(0).set(data);
  const source = ctx.createBufferSource();
  source.buffer = buffer;
  source.connect(ctx.destination);
  source.start();
  return source;
}
