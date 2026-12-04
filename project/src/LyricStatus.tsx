// Black-screen lyric status video: one card per lyric beat.
// Each card = a heavy white word (shimmering) + an overlapping neon script word.
// Card motion: anisotropic blur-zoom IN (6f) -> slow push + shimmer HOLD -> fade OUT (5f).
// Everything is driven by props (see src/songs/*.json), so a new song needs no code change:
//   npx remotion render src/index.ts LyricStatus out/lyric/<name>.mp4 --props=src/songs/<name>.json
import React, { useEffect, useState } from "react";
import {
  AbsoluteFill, Audio, Easing, continueRender, delayRender, interpolate, staticFile, useCurrentFrame, useVideoConfig,
} from "remotion";

// Bundled OFL fonts (public/lyric/fonts, from github.com/google/fonts). Family names are prefixed "LS "
// so they never collide with installed fonts.
export const LYRIC_FONTS: { family: string; file: string; weight?: string }[] = [
  { family: "LS Montserrat", file: "Montserrat-VF.ttf", weight: "100 900" },
  { family: "LS Herr", file: "HerrVonMuellerhoff-Regular.ttf" },
  { family: "LS MrsSaint", file: "MrsSaintDelafield-Regular.ttf" },
  { family: "LS Monsieur", file: "MonsieurLaDoulaise-Regular.ttf" },
  // "cute" set: rounded top word + bubbly/handwritten scripts
  { family: "LS Fredoka", file: "Fredoka-VF.ttf", weight: "300 700" },
  { family: "LS Pacifico", file: "Pacifico-Regular.ttf" },
  { family: "LS Dancing", file: "DancingScript-VF.ttf", weight: "400 700" },
  { family: "LS Cookie", file: "Cookie-Regular.ttf" },
  { family: "LS Sofia", file: "Sofia-Regular.ttf" },
  { family: "LS GrandHotel", file: "GrandHotel-Regular.ttf" },
  { family: "LS GreatVibes", file: "GreatVibes-Regular.ttf" },
  { family: "LS Sacramento", file: "Sacramento-Regular.ttf" },
];
let fontsReady: Promise<unknown> | null = null;
const loadLyricFonts = () =>
  (fontsReady ??= Promise.all(
    LYRIC_FONTS.map((f) =>
      new FontFace(f.family, `url(${staticFile(`lyric/fonts/${f.file}`)})`, f.weight ? { weight: f.weight } : {})
        .load()
        .then((ff) => document.fonts.add(ff)),
    ),
  ));
import type { CalculateMetadataFunction } from "remotion";

export type Card = {
  t: number;            // start, seconds (card is fully IN at t + inFrames/fps)
  top: string;          // heavy white word(s); rendered upper-case
  script?: string;      // neon script word(s)
  end?: number;         // optional end, seconds (default: next card's t)
  exit?: "fade" | "cut"; // "cut" = no fade-out, next card's blur-in covers it
  layout?: "under" | "over" | "center"; // where the script sits vs the top word
};

export type Theme = {
  bg: string;
  topFont: string;      // CSS font-family stack
  topWeight: number;
  topColor: string;     // shimmer highlight
  topShade: string;     // shimmer dark band
  topSize: number;      // px at 1080 wide (auto-shrinks for long words)
  topTracking: number;  // px
  scriptFont: string;
  scriptSize: number;
  scriptColor: string;
  glow: string;         // glow colour (rgba core)
  scriptRotate: number; // deg
  scriptDx: number;     // script left edge, fraction of the top word's width
  scriptDy: number;     // script box top, in multiples of the top word's font size
  scriptWeight: number; // px of same-colour stroke that thickens thin script fonts (0 = as designed)
  inFrames: number;
  outFrames: number;
  zoomFrom: number;     // entrance scale
  blurFrom: number;     // entrance horizontal blur px
  push: number;         // scale gained over the hold
  shimmerSec: number;   // shimmer sweep period
  y: number;            // vertical centre, 0..1
};

export type LyricProps = {
  audio?: string;       // path under public/, e.g. "lyric/my-song/audio.m4a"
  audioOffset?: number; // seconds to skip into the audio
  durationSec: number;
  cards: Card[];
  theme?: Partial<Theme>;
};

export const DEFAULT_THEME: Theme = {
  bg: "#000",
  topFont: "'LS Montserrat', 'Avenir Next', 'Arial Black', sans-serif",
  topWeight: 800,
  topColor: "#ffffff",
  topShade: "#8a8a8a",
  topSize: 84,
  topTracking: 3,
  scriptFont: "'LS Herr', 'Savoye LET', cursive",
  scriptSize: 195,
  scriptColor: "#2fb0ff",
  glow: "rgba(0,150,255,",
  scriptRotate: -5,
  scriptDx: 0.46,
  scriptDy: 0.7,
  scriptWeight: 2.5,
  inFrames: 7,
  outFrames: 5,
  zoomFrom: 1.3,
  blurFrom: 26,
  push: 0.035,
  shimmerSec: 1.1,
  y: 0.47,
};

export const calcLyricMeta: CalculateMetadataFunction<LyricProps> = ({ props }) => ({
  durationInFrames: Math.max(1, Math.round(props.durationSec * 30)),
  fps: 30,
  width: 1080,
  height: 1920,
});

const easeOut = Easing.bezier(0.3, 0.55, 0.35, 1); // blur clears over ~5 frames, like the reference
const MAX_TOP_W = 820;   // px, widest the white word may be
const MAX_GROUP_W = 960; // px, widest a whole card may be (60 px margins)
let measureCtx: CanvasRenderingContext2D | null = null;
const textWidth = (text: string, font: string) => {
  measureCtx ??= document.createElement("canvas").getContext("2d")!;
  measureCtx.font = font;
  return measureCtx.measureText(text).width;
};

const CardView: React.FC<{ card: Card; f: number; len: number; th: Theme; id: string; fps: number }> = ({
  card, f, len, th, id, fps,
}) => {
  const pin = interpolate(f, [0, th.inFrames], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: easeOut });
  const fadeOut = card.exit === "cut" ? 1
    : interpolate(f, [len - th.outFrames, len], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const outBlur = card.exit === "cut" ? 0
    : interpolate(f, [len - th.outFrames, len], [0, 6], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const scale = interpolate(pin, [0, 1], [th.zoomFrom, 1]) * (1 + th.push * (f / Math.max(len, 1)));
  const stretch = interpolate(pin, [0, 1], [1.3, 1]);       // horizontal smear on entry
  const bx = th.blurFrom * (1 - pin) + outBlur;
  const by = th.blurFrom * 0.25 * (1 - pin) + outBlur;
  const opacity = Math.min(1, 0.4 + pin * 2) * fadeOut; // frame 0 is already visible (blurred): no black gap

  // Shimmer: a dark band sweeping left->right across the white word.
  const phase = ((f / fps) / th.shimmerSec) % 1;
  const bgPos = interpolate(phase, [0, 1], [120, -20]);

  // Layout is measured (fonts are loaded before any card renders), so long words never leave the frame.
  const top = card.top.toUpperCase();
  const topFontCss = (sz: number) => `${th.topWeight} ${sz}px ${th.topFont}`;
  const topW0 = textWidth(top, topFontCss(th.topSize)) + th.topTracking * top.length;
  const topSize = th.topSize * Math.min(1, MAX_TOP_W / Math.max(1, topW0));
  const topW = topW0 * (topSize / th.topSize);
  const script = card.script ?? "";
  const layout = card.layout ?? "under";
  const scriptLeft = layout === "center" ? topW / 2 : layout === "over" ? topW * 0.4 : topW * th.scriptDx;
  const rot = Math.cos((th.scriptRotate * Math.PI) / 180);
  const sw = (sz: number) => (textWidth(script, `${sz}px ${th.scriptFont}`) + th.scriptWeight) * rot;
  let scriptSize = th.scriptSize;
  if (script) {
    const room = MAX_GROUP_W - scriptLeft;           // shrink the script first (down to 65%) ...
    const w = sw(scriptSize);
    if (w > room) scriptSize *= Math.max(0.65, room / w);
  }
  const scriptW = script ? sw(scriptSize) : 0;
  const sx0 = layout === "center" ? scriptLeft - scriptW / 2 : scriptLeft;
  const L = Math.min(0, sx0 - scriptSize * 0.06);  // flourishes overhang the left edge a little
  const R = Math.max(topW, sx0 + scriptW);
  const fit = Math.min(1, MAX_GROUP_W / (R - L));  // ... then the whole card
  const cx = (L + R) / 2;
  const scriptPos: React.CSSProperties =
    layout === "over" ? { left: sx0, bottom: topSize * 0.35 }
    : layout === "center" ? { left: sx0, top: topSize * th.scriptDy }
    : { left: sx0, top: topSize * th.scriptDy };

  return (
    <AbsoluteFill style={{ opacity }}>
      <svg width="0" height="0" style={{ position: "absolute" }}>
        <filter id={id} x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation={`${bx.toFixed(2)} ${by.toFixed(2)}`} />
        </filter>
      </svg>
      <div
        style={{
          position: "absolute",
          top: `${th.y * 100}%`,
          left: 540 - cx,
          transformOrigin: `${cx}px 50%`,
          transform: `translateY(-50%) scale(${scale * stretch * fit}, ${scale * fit})`,
          filter: bx > 0.05 ? `url(#${id})` : undefined,
        }}
      >
        <div style={{ position: "relative", display: "inline-block", whiteSpace: "nowrap" }}>
          <span
            style={{
              fontFamily: th.topFont,
              fontWeight: th.topWeight,
              fontSize: topSize,
              letterSpacing: th.topTracking,
              lineHeight: 1,
              backgroundImage: `linear-gradient(100deg, ${th.topColor} 0%, ${th.topColor} 38%, ${th.topShade} 50%, ${th.topColor} 62%, ${th.topColor} 100%)`,
              backgroundSize: "300% 100%",
              backgroundPosition: `${bgPos}% 0`,
              WebkitBackgroundClip: "text",
              backgroundClip: "text",
              color: "transparent",
              filter: "drop-shadow(0 0 10px rgba(255,255,255,0.45)) drop-shadow(0 0 2px rgba(255,255,255,0.6))",
              display: "inline-block",
            }}
          >
            {top}
          </span>
          {script
            ? (["knockout", "ink"] as const).map((layer) => (
                // knockout: fat black stroke that cuts the script out of the white word.
                // ink: the blue script, thickened by a same-colour stroke, with the neon glow.
                <span
                  key={layer}
                  style={{
                    position: "absolute",
                    ...scriptPos,
                    transform: scriptPos.transform ?? `rotate(${th.scriptRotate}deg)`,
                    transformOrigin: "left center",
                    fontFamily: th.scriptFont,
                    fontSize: scriptSize,
                    lineHeight: 1,
                    whiteSpace: "nowrap",
                    ...(layer === "knockout"
                      ? { color: "#000", WebkitTextStroke: `${th.scriptWeight + 8}px #000` }
                      : {
                          color: th.scriptColor,
                          WebkitTextStroke: `${th.scriptWeight}px ${th.scriptColor}`,
                          textShadow: `0 0 4px ${th.glow}0.9), 0 0 14px ${th.glow}0.85), 0 0 34px ${th.glow}0.6), 0 0 70px ${th.glow}0.35)`,
                        }),
                  }}
                >
                  {script}
                </span>
              ))
            : null}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const LyricStatus: React.FC<LyricProps> = ({ audio, audioOffset = 0, cards, theme, durationSec }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const th = { ...DEFAULT_THEME, ...theme };
  const [handle] = useState(() => delayRender("lyric fonts"));
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const done = () => { setReady(true); continueRender(handle); };
    loadLyricFonts().then(done, (e) => { console.error(e); done(); });
  }, [handle]);
  const total = Math.round(durationSec * fps);

  return (
    <AbsoluteFill style={{ background: th.bg }}>
      {audio ? <Audio src={staticFile(audio)} startFrom={Math.round(audioOffset * fps)} /> : null}
      {ready && cards.map((c, i) => {
        const a = Math.round(c.t * fps);
        const nextT = cards[i + 1]?.t;
        const b = Math.round((c.end ?? nextT ?? durationSec) * fps);
        const end = Math.min(b, total);
        if (frame < a || frame >= end) return null;
        return <CardView key={i} id={`lyb${i}`} card={c} f={frame - a} len={end - a} th={th} fps={fps} />;
      })}
    </AbsoluteFill>
  );
};
