import type { Mood } from "@/lib/buddy-model";
import { moodLabels } from "@/lib/buddy-model";

/**
 * 비서냥, the team's mint cat with a headset, drawn as one SVG.
 * Expressions follow a sticker-sheet vocabulary: eyes and mouth carry the mood,
 * and a small mark above the head (!, sweat, ?, zzz, sparkles, hearts) says why.
 * Colors live in globals.css (--nyang-*) so the audit and dark surfaces stay consistent.
 */
export function NyangMascot({ mood, size = 72, className, decorative = false, wiggle = false }: { mood: Mood; size?: number; className?: string; decorative?: boolean; wiggle?: boolean }) {
  const roundEyes = mood === "normal" || mood === "worried" || mood === "sweat" || mood === "thinking" || mood === "confused";
  const look = mood === "thinking" ? { x: -2, y: -2 } : mood === "worried" ? { x: 0, y: -1 } : { x: 0, y: 0 };
  // Inline size: Button styles shrink nested SVG icons, and the cat is not an icon.
  return (
    <svg
      viewBox="0 0 120 120" width={size} height={size} style={{ width: size, height: size }} className={["nyang nyang-size", className].filter(Boolean).join(" ")}
      data-mood={mood} data-wiggle={wiggle || undefined} role={decorative ? undefined : "img"} aria-hidden={decorative || undefined}
      aria-label={decorative ? undefined : `비서냥, ${moodLabels[mood]}`}
    >
      <ellipse className="nyang-ground" cx="60" cy="112" rx="34" ry="5" />
      <g className="nyang-ear nyang-ear-left">
        <path className="nyang-fur-shade" d="M23 54 C 18 36, 20 19, 29 9 C 37 13, 48 26, 54 38 Z" />
        <path className="nyang-ear-inner" d="M30 42 C 28 31, 29 23, 32 17 C 37 21, 42 28, 46 35 Z" />
      </g>
      <g className="nyang-ear nyang-ear-right">
        <path className="nyang-fur-shade" d="M97 54 C 102 36, 100 19, 91 9 C 83 13, 72 26, 66 38 Z" />
        <path className="nyang-ear-inner" d="M90 42 C 92 31, 91 23, 88 17 C 83 21, 78 28, 74 35 Z" />
      </g>
      <ellipse className="nyang-fur-shade" cx="60" cy="68" rx="41" ry="37" />
      <ellipse className="nyang-fur" cx="60" cy="63" rx="38.5" ry="32.5" />
      <ellipse className="nyang-fur-light" cx="47" cy="44" rx="13" ry="6" transform="rotate(-18 47 44)" />
      <ellipse className="nyang-face" cx="60" cy="81" rx="25" ry="16" />
      {/* headset */}
      <path className="nyang-band" d="M19 58 C 17 15, 103 15, 101 58" />
      <rect className="nyang-headset" x="12" y="45" width="14" height="25" rx="7" />
      <rect className="nyang-headset" x="94" y="45" width="14" height="25" rx="7" />
      <rect className="nyang-headset-shine" x="15.5" y="49" width="3.5" height="14" rx="1.75" />
      <path className="nyang-mic-arm" d="M19 69 C 19 84, 28 93, 41 92" />
      <circle className="nyang-headset" cx="43.5" cy="91.5" r="3.6" />
      {/* cheeks and whiskers */}
      <ellipse className="nyang-blush" cx="34" cy="77" rx="5.5" ry="3.2" />
      <ellipse className="nyang-blush" cx="86" cy="77" rx="5.5" ry="3.2" />
      <path className="nyang-whisker" d="M31 80 L 19 79 M 32 84 L 21 87 M 89 80 L 101 79 M 88 84 L 99 87" />
      {/* eyes */}
      {roundEyes && (
        <g className="nyang-eyes">
          <circle className="nyang-ink" cx={45 + look.x} cy={64 + look.y} r={mood === "confused" ? 7 : 7.5} />
          <circle className="nyang-ink" cx={75 + look.x} cy={64 + look.y} r={mood === "confused" ? 5.6 : 7.5} />
          <circle className="nyang-shine" cx={47.6 + look.x} cy={61 + look.y} r="2.6" />
          <circle className="nyang-shine" cx={77.6 + look.x} cy={61 + look.y} r="2.6" />
          <circle className="nyang-shine" cx={43.4 + look.x} cy={67 + look.y} r="1.2" />
          <circle className="nyang-shine" cx={73.4 + look.x} cy={67 + look.y} r="1.2" />
        </g>
      )}
      {(mood === "happy" || mood === "love") && <path className="nyang-line" d="M38.5 66 Q 45 57.5 51.5 66 M 68.5 66 Q 75 57.5 81.5 66" />}
      {mood === "sleepy" && <path className="nyang-line" d="M38.5 64 Q 45 69.5 51.5 64 M 68.5 64 Q 75 69.5 81.5 64" />}
      {mood === "worried" && <path className="nyang-line nyang-line-thin" d="M38.5 55.5 L 50 51.5 M 81.5 55.5 L 70 51.5" />}
      {/* nose and mouth */}
      <path className="nyang-nose" d="M56.8 73.2 Q 60 71.8 63.2 73.2 Q 61.6 76.2 60 76.6 Q 58.4 76.2 56.8 73.2 Z" />
      {(mood === "happy" || mood === "love") && <path className="nyang-mouth" d="M54 78.4 Q 60 88 66 78.4 Z" />}
      {(mood === "normal" || mood === "sleepy") && <path className="nyang-line nyang-line-thin" d="M53.5 78.6 Q 56.8 82.6 60 78.9 Q 63.2 82.6 66.5 78.6" />}
      {mood === "worried" && <path className="nyang-line nyang-line-thin" d="M54 81 Q 57 78.6 60 81 Q 63 83.4 66 81" />}
      {mood === "sweat" && <path className="nyang-line nyang-line-thin" d="M55 81 L 65 81" />}
      {mood === "thinking" && <ellipse className="nyang-mouth" cx="60" cy="81.4" rx="2.4" ry="3" />}
      {mood === "confused" && <path className="nyang-line nyang-line-thin" d="M54 82 Q 60 77.5 66 81" />}
      {/* the mark above the head */}
      {mood === "worried" && <g className="nyang-mark nyang-mark-alert"><rect x="99" y="8" width="6.5" height="17" rx="3.25" /><circle cx="102.25" cy="31" r="3.6" /></g>}
      {mood === "sweat" && <path className="nyang-mark nyang-sweat" d="M101 34 C 96 42, 96 48, 101 49.5 C 106 48, 106 42, 101 34 Z" />}
      {(mood === "thinking" || mood === "confused") && <text className="nyang-mark nyang-glyph" x="96" y="30">?</text>}
      {mood === "sleepy" && <g className="nyang-mark nyang-glyph nyang-zzz"><text x="92" y="30" fontSize="14">z</text><text x="102" y="18" fontSize="10">z</text></g>}
      {mood === "happy" && (
        <g className="nyang-mark nyang-sparkle">
          <path d="M101 10 L 103.2 17 L 110 19 L 103.2 21 L 101 28 L 98.8 21 L 92 19 L 98.8 17 Z" />
          <path d="M16 22 L 17.4 26.2 L 21.6 27.6 L 17.4 29 L 16 33.2 L 14.6 29 L 10.4 27.6 L 14.6 26.2 Z" />
        </g>
      )}
      {mood === "love" && (
        <g className="nyang-mark nyang-hearts">
          <path d="M101 30 C 94 25, 95 17, 101 19.5 C 107 17, 108 25, 101 30 Z" />
          <path d="M18 34 C 13 30.5, 14 25, 18 26.8 C 22 25, 23 30.5, 18 34 Z" />
        </g>
      )}
    </svg>
  );
}
