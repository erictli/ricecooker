// Package the transparent Cycles frames and camera coordinates from hinge.py.
// Run from the project root with node design/blender/pack.mjs design/blender/raw
import sharp from "sharp";
import { mkdir, copyFile } from "node:fs/promises";
import path from "node:path";

const input = process.argv[2];
const home = "public/home";
await mkdir(home, { recursive: true });
await copyFile(path.join(input, "marks.json"), "src/app/cooker-points.json");

for (const i of [0, 20, ...Array.from({ length: 19 }, (_, j) => j + 1)]) {
  const still = i === 0 || i === 20;
  const { data, info } = await sharp(path.join(input, i + ".png"))
    .ensureAlpha()
    .raw()
    .toBuffer({ resolveWithObject: true });
  const ease = (x) => {
    const t = Math.min(1, Math.max(0, x));
    return t * t * (3 - 2 * t);
  };
  // Steam diffuses light most where we look through the deepest layer
  // over the rice. Bake that soft focus into the frames for the fixed
  // camera. Leave the back row of grains, metal lip and controls sharp.
  const soft = i < 2 ? null : await sharp(data, { raw: info }).blur(0.00245 * info.width).raw().toBuffer();
  for (let j = 0; j < data.length; j += 4) {
    const x = ((j / 4) % info.width) / info.width;
    const y = Math.floor(j / 4 / info.width) / info.height;
    if (soft && y > 0.589 && y < 0.654 && Math.abs(x - 0.358) < 0.15) {
      const r2 = ((x - 0.358) / 0.15) ** 2;
      // The projected curves of the near rim and far rice surface.
      const front = 0.654 - 0.023 * r2 - 0.007 * r2 * r2;
      const back = 0.589 + 0.037 * r2;
      const depth = ease((y - back) / 0.042) * ease((front - y) / 0.006) * ease((1 - r2) / 0.91);
      for (let c = 0; c < 3; c++) {
        const value = data[j + c];
        const blurred = value + (soft[j + c] - value) * depth * 0.9;
        data[j + c] = Math.round(blurred + (255 - blurred) * depth * 0.177);
      }
    }
    const a = data[j + 3] / 255;
    // The softbox throws an oval shadow to the right. Fade it along
    // that contour, so the bottom of the image never reads as a shelf.
    const dx = (x - 0.41) / (x < 0.41 ? 0.41 : 0.59);
    const dy = Math.max(0, y - 0.765) / 0.235;
    const fade = ease((1 - Math.sqrt(dx * dx + dy * dy)) / 0.55);
    const shadow = fade * a * (0.56 + 0.44 * ease((a - 0.48) / 0.52)) * ease(a / 0.075);
    data[j + 3] = Math.round(255 * (shadow + (a - shadow) * ease(data[j] / 75)));
  }
  const name = i === 0 ? "cooker" : "lid-" + i;
  const result = await sharp(data, { raw: info })
    .webp({ quality: still ? 94 : 85, alphaQuality: 100, effort: 5 })
    .toFile(path.join(home, name + ".webp"));
  console.log(name, result.size);
}
