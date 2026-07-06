"use client";

import { useState } from "react";

const SIZES = { sm: 20, md: 28, lg: 40 } as const;

/** Circular coin logo with graceful fallback to symbol initials.
 *  Never shows a broken-image icon. */
export function CoinIcon({
  symbol,
  imageUrl,
  size = "md",
}: {
  symbol: string;
  imageUrl?: string | null;
  size?: keyof typeof SIZES;
}) {
  const [failed, setFailed] = useState(false);
  const px = SIZES[size];
  const initials = symbol.slice(0, 3).toUpperCase();

  if (!imageUrl || failed) {
    return (
      <span
        aria-label={symbol}
        style={{ width: px, height: px, fontSize: px * 0.36 }}
        className="inline-flex shrink-0 items-center justify-center rounded-full border border-line bg-brand-soft font-semibold text-brand"
      >
        {initials}
      </span>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={imageUrl}
      alt={symbol}
      width={px}
      height={px}
      loading="lazy"
      onError={() => setFailed(true)}
      style={{ width: px, height: px }}
      className="shrink-0 rounded-full border border-line bg-surface object-cover"
    />
  );
}
