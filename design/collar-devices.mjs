// Collar's pictures for the web: renders (Collar's Design/launch/devices.py) and screens (faces.py) as AVIF, with WebP
// for browsers without it, in the widths the page asks for.
//   node design/collar-devices.mjs <folder of PNGs> name:width,width [name:width …] [--quality 62]
import { mkdir } from "node:fs/promises";
import path from "node:path";
import sharp from "sharp";

const [from, ...rest] = process.argv.slice(2);
const at = rest.indexOf("--quality");
const quality = at < 0 ? 62 : Number(rest.splice(at, 2)[1]);
const out = "public/collar/devices";
await mkdir(out, { recursive: true });

await Promise.all(
  rest.map(async (job) => {
    const [name, widths] = job.split(":");
    for (const width of widths.split(",").map(Number)) {
      const image = sharp(path.join(from, `${name}.png`)).resize({ width, kernel: "lanczos3" });
      const file = path.join(out, `${name}-${width}`);
      const avif = await image.clone().avif({ quality, effort: 6, chromaSubsampling: "4:4:4" }).toFile(`${file}.avif`);
      const webp = await image.clone().webp({ quality: quality + 20, alphaQuality: 90, effort: 5 }).toFile(`${file}.webp`);
      console.log(`${name}-${width}`, `${avif.width}x${avif.height}`, `avif ${Math.round(avif.size / 1024)}K`, `webp ${Math.round(webp.size / 1024)}K`);
    }
  }),
);
