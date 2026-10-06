const STROKE = 3;

/**
 * A small decorative ring for a 0–100 percentage that is always shown as a
 * number beside it (the ring is hidden from screen readers). It fills
 * clockwise from 12 o'clock in the same primary (teal) colours as Progress.
 */
export function DonutRate({ value, size = 22 }: { value: number; size?: number }) {
  const percent = Math.min(100, Math.max(0, Number.isFinite(value) ? value : 0));
  const center = size / 2;
  const radius = (size - STROKE) / 2;
  const circumference = 2 * Math.PI * radius;
  const filled = Number(((circumference * percent) / 100).toFixed(3));
  return <svg aria-hidden="true" focusable="false" width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="shrink-0" data-percent={percent}>
    <circle cx={center} cy={center} r={radius} fill="none" strokeWidth={STROKE} className="stroke-primary/20" />
    {percent > 0 && <circle cx={center} cy={center} r={radius} fill="none" strokeWidth={STROKE} className="stroke-primary"
      strokeDasharray={`${filled} ${Number(circumference.toFixed(3))}`} transform={`rotate(-90 ${center} ${center})`} />}
  </svg>;
}
