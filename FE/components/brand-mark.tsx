type BrandMarkProps = {
  compact?: boolean;
};

/** A local, immediately rendered brand asset; intentionally not an Avatar. */
export function BrandMark({ compact = false }: BrandMarkProps) {
  return (
    // This small local SVG must render synchronously, without Avatar's load state.
    // eslint-disable-next-line @next/next/no-img-element
    <img
      alt=""
      aria-hidden="true"
      className={compact ? "brand-image is-compact" : "brand-image"}
      decoding="sync"
      draggable={false}
      fetchPriority="high"
      height={64}
      src="/brand-mark.svg"
      width={64}
    />
  );
}
