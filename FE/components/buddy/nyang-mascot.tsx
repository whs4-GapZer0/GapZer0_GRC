import { useId } from "react";
import type { Mood } from "@/lib/buddy-model";
import { moodLabels } from "@/lib/buddy-model";

/**
 * 비서냥 "반반 치즈": an orange-capped, white-faced cat drawn as one SVG.
 * Eyes and mouth carry the mood, and a small mark beside the head (!, sweat, ?,
 * zzz, sparkles, hearts) says why. Poses: sit (the dock), perch (on a card's
 * corner, tail hanging), hop (the one jump to a card and back) and sleep.
 * Colors are CSS variables (--nyang-*) defined in globals.css.
 */
export type NyangPose = "sit" | "perch" | "hop" | "sleep";

const C = {
  eyeDX: 12.6, eyeY: 4.5, eyeR: 7.2, mouthY: 13.8, noseY: 10.2, blushDX: 20.5, blushY: 13, headScale: 1.06,
};
const HEAD = "M0 -25 C 20 -25 32 -14 33 -1 C 37.5 2 37.5 9.5 33 12.5 C 28 21.5 15 26 0 26 C -15 26 -28 21.5 -33 12.5 C -37.5 9.5 -37.5 2 -33 -1 C -32 -14 -20 -25 0 -25 Z";
const CAP = "M-42 -40 H42 V6 C 30 4 19 1 11 -3.5 C 6 -7 3 -13 0 -17.5 C -3 -13 -6 -7 -11 -3.5 C -19 1 -30 4 -42 6 Z";
const SIT_BODY = "M-23 -1.5 C -28 -17 -20 -34 0 -35.5 C 20 -34 28 -17 23 -1.5 Z";
const HOP_BODY = "M-27 -17 C -27 -31 -13 -35 4 -34 C 20 -33 28 -26 27 -16 C 26 -8.5 17 -6.5 3 -6.5 C -13 -6.5 -27 -7.5 -27 -17 Z";
const LOAF = "M-26 -1.5 C -28 -14 -18 -24 0 -25 C 18 -24 28 -14 26 -1.5 Z";

const line = { stroke: "var(--nyang-line)", strokeWidth: 2, strokeLinejoin: "round", strokeLinecap: "round" } as const;

/** A tail drawn as an outlined thick stroke: outline first, colour on top. */
function Tube({ d, width = 6.4 }: { d: string; width?: number }) {
  return (
    <>
      <path d={d} fill="none" stroke="var(--nyang-line)" strokeWidth={width + 4.4} strokeLinecap="round" strokeLinejoin="round" />
      <path d={d} fill="none" stroke="var(--nyang-cap)" strokeWidth={width} strokeLinecap="round" strokeLinejoin="round" />
    </>
  );
}

function OpenEyes({ look = { x: 0, y: 0 }, sizes = [1, 1] }: { look?: { x: number; y: number }; sizes?: [number, number] }) {
  return (
    <g className="nyang-eyes">
      {[-1, 1].map((side, index) => {
        const x = side * C.eyeDX + look.x, y = C.eyeY + look.y, r = C.eyeR * sizes[index];
        return (
          <g key={side}>
            <ellipse cx={x} cy={y} rx={r} ry={r * 1.06} fill="var(--nyang-eye)" />
            <ellipse cx={x} cy={y + r * 0.42} rx={r * 0.7} ry={r * 0.46} fill="var(--nyang-iris)" opacity={0.9} />
            <circle cx={x + r * 0.3} cy={y - r * 0.34} r={r * 0.38} fill="var(--nyang-shine)" />
            <circle cx={x - r * 0.36} cy={y + r * 0.38} r={r * 0.15} fill="var(--nyang-shine)" />
            <circle cx={x - r * 0.42} cy={y - r * 0.44} r={r * 0.1} fill="var(--nyang-shine)" opacity={0.9} />
          </g>
        );
      })}
    </g>
  );
}

function ArcEyes({ up }: { up: boolean }) {
  const w = 6.2, h = 6;
  return (
    <>
      {[-1, 1].map(side => {
        const x = side * C.eyeDX, y = C.eyeY + (up ? 1.5 : -0.5);
        const d = up ? `M${x - w} ${y} Q ${x} ${y - h * 1.6} ${x + w} ${y}` : `M${x - w} ${y} Q ${x} ${y + h * 1.2} ${x + w} ${y}`;
        return <path key={side} d={d} fill="none" stroke="var(--nyang-line)" strokeWidth={2.2} strokeLinecap="round" />;
      })}
    </>
  );
}

function Face({ mood }: { mood: Mood }) {
  const m = C.mouthY, n = C.noseY;
  return (
    <>
      <ellipse cx={-C.blushDX} cy={C.blushY} rx={5.2} ry={3.1} fill="var(--nyang-blush)" opacity={0.85} />
      <ellipse cx={C.blushDX} cy={C.blushY} rx={5.2} ry={3.1} fill="var(--nyang-blush)" opacity={0.85} />
      {mood === "happy" || mood === "love" ? <ArcEyes up />
        : mood === "sleepy" ? <ArcEyes up={false} />
          : mood === "thinking" ? <OpenEyes look={{ x: -1.6, y: -1.6 }} />
            : mood === "confused" ? <OpenEyes sizes={[1.08, 0.78]} />
              : <OpenEyes />}
      {mood === "worried" && [-1, 1].map(side => (
        <path key={side} d={`M${side * (C.eyeDX + 5)} ${C.eyeY - 10} L ${side * (C.eyeDX - 3)} ${C.eyeY - 13}`} stroke="var(--nyang-line)" strokeWidth={1.8} strokeLinecap="round" />
      ))}
      <path d={`M-2.3 ${n - 0.6} H 2.3 L 0 ${n + 1.9} Z`} fill="var(--nyang-nose)" stroke="var(--nyang-line)" strokeWidth={0.9} strokeLinejoin="round" />
      {(mood === "happy" || mood === "love") && <>
        <path d={`M-4.8 ${m - 0.2} Q 0 ${m + 7.5} 4.8 ${m - 0.2} Z`} fill="var(--nyang-mouth)" stroke="var(--nyang-line)" strokeWidth={1.5} strokeLinejoin="round" />
        <path d={`M-2.3 ${m + 3.6} Q 0 ${m + 2} 2.3 ${m + 3.6} Q 0 ${m + 5.4} -2.3 ${m + 3.6} Z`} fill="var(--nyang-tongue)" />
      </>}
      {mood === "sweat" && <path d={`M-3.5 ${m + 1.2} H 3.5`} stroke="var(--nyang-line)" strokeWidth={1.6} strokeLinecap="round" />}
      {mood === "worried" && <path d={`M-4.5 ${m + 2} Q -2.2 ${m - 0.2} 0 ${m + 2} Q 2.2 ${m + 4.2} 4.5 ${m + 2}`} fill="none" stroke="var(--nyang-line)" strokeWidth={1.5} strokeLinecap="round" />}
      {mood === "thinking" && <ellipse cx={1.5} cy={m + 1.6} rx={1.8} ry={2.2} fill="var(--nyang-mouth)" stroke="var(--nyang-line)" strokeWidth={1.2} />}
      {mood === "confused" && <path d={`M-4.5 ${m + 2.4} Q 0 ${m - 1.4} 4.5 ${m + 1.2}`} fill="none" stroke="var(--nyang-line)" strokeWidth={1.5} strokeLinecap="round" />}
      {(mood === "normal" || mood === "sleepy") && <path d={`M-4.6 ${m} Q -2.3 ${m + 3} 0 ${m + 0.2} Q 2.3 ${m + 3} 4.6 ${m}`} fill="none" stroke="var(--nyang-line)" strokeWidth={1.5} strokeLinecap="round" />}
    </>
  );
}

function Ear({ side }: { side: -1 | 1 }) {
  const s = (value: number) => value * side;
  return (
    <g className={side < 0 ? "nyang-ear nyang-ear-left" : "nyang-ear nyang-ear-right"}>
      <path d={`M${s(-27.5)} -9 C ${s(-30)} -20 ${s(-29)} -30 ${s(-25)} -36.5 C ${s(-20.5)} -36.5 ${s(-12)} -29 ${s(-7)} -22 Z`} fill="var(--nyang-cap)" {...line} />
      <path d={`M${s(-24.4)} -14.5 C ${s(-25.4)} -21 ${s(-25)} -27 ${s(-23.3)} -31 C ${s(-19.8)} -29 ${s(-15)} -25 ${s(-12.6)} -21.8 Z`} fill="var(--nyang-inner)" />
      <path d={`M${s(-21.5)} -17 L ${s(-18.6)} -21.6 M ${s(-18.6)} -14.6 L ${s(-15.2)} -18.2`} stroke="var(--nyang-fur)" strokeWidth={1.2} strokeLinecap="round" />
    </g>
  );
}

function Head({ mood, clip }: { mood: Mood; clip: string }) {
  return (
    <>
      <Ear side={-1} />
      <Ear side={1} />
      <clipPath id={clip}><path d={HEAD} /></clipPath>
      <path d={HEAD} fill="var(--nyang-fur)" />
      <g clipPath={`url(#${clip})`}>
        <path d={CAP} fill="var(--nyang-cap)" />
        <path d="M-19 -21 Q -15.5 -17.5 -12 -19.5 M 19 -21 Q 15.5 -17.5 12 -19.5 M -27 -11 Q -23 -9 -20 -10.5 M 27 -11 Q 23 -9 20 -10.5"
          fill="none" stroke="var(--nyang-cap-deep)" strokeWidth={2} strokeLinecap="round" />
      </g>
      <path d={HEAD} fill="none" {...line} />
      <path d="M-27 11.5 H -38 M -27.4 15.5 L -37 18 M 27 11.5 H 38 M 27.4 15.5 L 37 18" fill="none" stroke="var(--nyang-line)" strokeWidth={1.15} strokeLinecap="round" />
      <Face mood={mood} />
    </>
  );
}

/** The mark beside the head's top-right; (x, y) is that corner in the pose's coordinates. */
function Mark({ mood, x, y }: { mood: Mood; x: number; y: number }) {
  switch (mood) {
    case "worried":
      return <g className="nyang-mark" fill="var(--nyang-alert)"><rect x={x - 2.6} y={y - 16} width={5.2} height={12} rx={2.6} /><circle cx={x} cy={y + 0.6} r={2.9} /></g>;
    case "sweat":
      return <path className="nyang-mark" d={`M${x} ${y - 10} C ${x - 4.6} ${y - 2.5} ${x - 4.6} ${y + 2.5} ${x} ${y + 3.6} C ${x + 4.6} ${y + 2.5} ${x + 4.6} ${y - 2.5} ${x} ${y - 10} Z`} fill="var(--nyang-sweat)" stroke="var(--nyang-line)" strokeWidth={1} />;
    case "thinking": case "confused":
      return <text className="nyang-mark nyang-glyph" x={x - 4} y={y + 2} fontSize={17}>?</text>;
    case "sleepy":
      return <g className="nyang-mark nyang-glyph nyang-zzz"><text x={x - 6} y={y + 2} fontSize={11}>z</text><text x={x + 2} y={y - 8} fontSize={8}>z</text></g>;
    case "happy":
      return <g className="nyang-mark" fill="var(--nyang-sparkle)"><path d={`M${x} ${y - 12} l2 6 6 2 -6 2 -2 6 -2 -6 -6 -2 6 -2z`} /><path d={`M${x - 66} ${y + 2} l1.3 4 4 1.3 -4 1.3 -1.3 4 -1.3 -4 -4 -1.3 4 -1.3z`} /></g>;
    case "love":
      return <g className="nyang-mark" fill="var(--nyang-heart)"><path d={`M${x} ${y + 4} c -7 -5 -6 -12 0 -9.5 c 6 -2.5 7 4.5 0 9.5z`} /><path d={`M${x - 64} ${y + 10} c -5 -3.6 -4.3 -8.6 0 -6.8 c 4.3 -1.8 5 3.2 0 6.8z`} /></g>;
    default:
      return null;
  }
}

function Sit({ mood, clip, perch }: { mood: Mood; clip: string; perch: boolean }) {
  return (
    <>
      <ellipse className="nyang-ground" cx={0} cy={1.5} rx={24} ry={3.6} />
      {perch ? (
        <g className="nyang-tail nyang-tail-hang">
          <Tube d="M15 -5 C 24 -4 27 6 26 18 C 25.5 25 23 28 20 28" />
          <path d="M22.4 -1.8 L 27.2 -3.2 M 23.4 9 L 28.6 9.4" stroke="var(--nyang-cap-deep)" strokeWidth={2.2} strokeLinecap="round" />
        </g>
      ) : (
        <g className="nyang-tail nyang-tail-sway">
          <Tube d="M17 -5 C 31 -5 36 -16 30 -27" />
          <path d="M26.6 -8.8 L 29.4 -3.6 M 33.4 -15.6 L 37.6 -13.4" stroke="var(--nyang-cap-deep)" strokeWidth={2.2} strokeLinecap="round" />
        </g>
      )}
      <path d={SIT_BODY} fill="var(--nyang-fur)" {...line} />
      <path d="M10 -32 C 19 -30 24 -21 23.5 -11 C 17.5 -14 12.5 -22 10 -32 Z M -10 -32 C -15 -30 -19.5 -25 -21.5 -19 C -17 -21 -13 -26 -10 -32 Z" fill="var(--nyang-cap)" />
      <path d={SIT_BODY} fill="none" {...line} />
      <ellipse cx={-7.2} cy={-2.4} rx={6.2} ry={4.3} fill="var(--nyang-fur)" {...line} />
      <ellipse cx={7.2} cy={-2.4} rx={6.2} ry={4.3} fill="var(--nyang-fur)" {...line} />
      <g transform={`translate(0 -54) scale(${C.headScale})`}><Head mood={mood} clip={clip} /></g>
      <Mark mood={mood} x={36} y={-86} />
    </>
  );
}

function Sleep({ clip }: { clip: string }) {
  return (
    <>
      <ellipse className="nyang-ground" cx={0} cy={1.5} rx={27} ry={3.6} />
      <path d={LOAF} fill="var(--nyang-fur)" {...line} />
      <path d="M6 -24 C 16 -22 23 -15 24.5 -6 C 17 -9 10 -15 6 -24 Z" fill="var(--nyang-cap)" />
      <path d={LOAF} fill="none" {...line} />
      <g className="nyang-tail"><Tube d="M24 -4 C 18 3 -10 3 -20 -3" /></g>
      <g className="nyang-breathe" transform={`translate(-4 -30) rotate(-7) scale(${C.headScale})`}><Head mood="sleepy" clip={clip} /></g>
      <Mark mood="sleepy" x={34} y={-62} />
    </>
  );
}

function Hop({ mood, clip }: { mood: Mood; clip: string }) {
  const leg = (x: number, fill: string) => (
    <path d={`M${x - 4.2} -15 L ${x - 4.4} -3.4 Q ${x - 4.9} 0.2 ${x} 0.2 Q ${x + 4.9} 0.2 ${x + 4.4} -3.4 L ${x + 4.2} -15 Z`} fill={fill} {...line} />
  );
  return (
    <>
      <ellipse className="nyang-ground" cx={2} cy={1.5} rx={27} ry={3.2} />
      <g className="nyang-tail"><Tube d="M-23 -22 C -35 -23 -41 -32 -37 -44" /></g>
      {leg(-10, "var(--nyang-cap)")}{leg(17, "var(--nyang-cap)")}
      <path d={HOP_BODY} fill="var(--nyang-fur)" {...line} />
      <path d="M-21 -30 C -10 -35.5 6 -35.5 15 -32.5 C 10 -26.5 -2 -24.5 -11 -25.5 C -17 -26 -21 -28 -21 -30 Z" fill="var(--nyang-cap)" />
      <path d="M-6 -33.5 L -8 -28.5 M 2 -34 L 1 -29" stroke="var(--nyang-cap-deep)" strokeWidth={2} strokeLinecap="round" />
      <path d={HOP_BODY} fill="none" {...line} />
      {leg(-19, "var(--nyang-fur)")}{leg(9, "var(--nyang-fur)")}
      <g transform={`translate(27 -42) scale(${0.88 * C.headScale})`}><Head mood={mood} clip={clip} /></g>
      <Mark mood={mood} x={56} y={-76} />
    </>
  );
}

const VIEWBOX: Record<NyangPose, [number, number, number, number]> = {
  sit: [-50, -96, 100, 128], perch: [-50, -96, 100, 128], sleep: [-50, -96, 100, 128], hop: [-50, -90, 112, 94],
};

/** Height of the pose for a given width, and where its ground line sits from the top. */
export function nyangBox(pose: NyangPose, size: number) {
  const [, top, width, height] = VIEWBOX[pose];
  const scale = size / 100;
  return { width: width * scale, height: height * scale, ground: -top * scale };
}

export function NyangMascot({ mood, size = 72, pose = "sit", className, decorative = false, wiggle = false }: {
  mood: Mood; size?: number; pose?: NyangPose; className?: string; decorative?: boolean; wiggle?: boolean;
}) {
  const clip = `nyang-${useId().replace(/[^a-zA-Z0-9_-]/g, "")}`;
  const box = nyangBox(pose, size);
  const shown: Mood = pose === "sleep" ? "sleepy" : mood;
  // Inline size: Button styles shrink nested SVG icons, and the cat is not an icon.
  return (
    <svg
      viewBox={VIEWBOX[pose].join(" ")} width={box.width} height={box.height} style={{ width: box.width, height: box.height }}
      className={["nyang", className].filter(Boolean).join(" ")} data-mood={shown} data-pose={pose} data-wiggle={wiggle || undefined}
      role={decorative ? undefined : "img"} aria-hidden={decorative || undefined} aria-label={decorative ? undefined : `비서냥, ${moodLabels[shown]}`}
    >
      {pose === "sleep" ? <Sleep clip={clip} /> : pose === "hop" ? <Hop mood={shown} clip={clip} /> : <Sit mood={shown} clip={clip} perch={pose === "perch"} />}
    </svg>
  );
}
