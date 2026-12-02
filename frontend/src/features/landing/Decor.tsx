import type { CSSProperties, ReactNode } from "react";

export type DecorKind =
  | "cloud"
  | "sparkle"
  | "plane"
  | "notes"
  | "bulb"
  | "ball";

export type DecorItem = {
  kind: DecorKind;
  left: number;
  top: number;
  /** Seconds to offset the loop so neighbours don't move in step. */
  delay?: number;
  /** Width in px at full size. */
  size?: number;
  /** Face and travel the other way (the plane). */
  flip?: boolean;
};

const INK = "#123e56";

const art: Record<DecorKind, ReactNode> = {
  cloud: (
    <svg viewBox="0 0 200 90">
      <g fill="#fff">
        <circle cx="58" cy="52" r="28" />
        <circle cx="100" cy="40" r="36" />
        <circle cx="144" cy="52" r="26" />
        <rect x="58" y="52" width="86" height="28" rx="14" />
      </g>
    </svg>
  ),
  sparkle: (
    <svg viewBox="0 0 40 40">
      <path
        d="M20 2Q22 18 38 20Q22 22 20 38Q18 22 2 20Q18 18 20 2Z"
        fill="#ffd166"
        stroke={INK}
        strokeWidth="2"
        strokeLinejoin="round"
      />
    </svg>
  ),
  plane: (
    <svg viewBox="0 0 160 70" fill="none" strokeLinejoin="round">
      <path
        d="M4 62C40 66 56 20 108 30"
        stroke={INK}
        strokeWidth="2.5"
        strokeDasharray="2 8"
        strokeLinecap="round"
      />
      <path
        d="M104 20L156 22L120 46L116 36Z"
        fill="#fff"
        stroke={INK}
        strokeWidth="3"
      />
      <path d="M116 36L156 22" stroke={INK} strokeWidth="3" />
    </svg>
  ),
  notes: (
    <svg viewBox="0 0 90 60" fill={INK}>
      <path d="M14 44V12L34 8V40" stroke={INK} strokeWidth="3" fill="none" />
      <ellipse cx="10" cy="46" rx="8" ry="6" />
      <ellipse cx="30" cy="42" rx="8" ry="6" />
      <path d="M64 38V20" stroke={INK} strokeWidth="3" />
      <ellipse cx="60" cy="40" rx="7" ry="5" fill="#00aff0" stroke={INK} />
    </svg>
  ),
  bulb: (
    <svg viewBox="0 0 60 80" strokeWidth="3" strokeLinejoin="round">
      <path
        d="M30 6C14 6 6 18 8 30C9 40 20 44 20 56H40C40 44 51 40 52 30C54 18 46 6 30 6Z"
        fill="#ffd166"
        stroke={INK}
      />
      <path d="M21 62H39M24 70H36" stroke={INK} strokeLinecap="round" />
    </svg>
  ),
  ball: (
    <svg viewBox="0 0 60 60" strokeWidth="3" strokeLinejoin="round">
      <circle cx="30" cy="30" r="24" fill="#fff" stroke={INK} />
      <path
        d="M30 20L40 27L36 39H24L20 27Z"
        fill={INK}
        stroke={INK}
        strokeWidth="2"
      />
    </svg>
  ),
};

/** A decorative illustration that loops on its own, whether or not the page is scrolling. */
export function Decor({
  kind,
  left,
  top,
  delay = 0,
  size = 64,
  flip,
}: DecorItem) {
  const style = {
    left: `${left}%`,
    top: `${top}%`,
    "--delay": `${delay}s`,
    "--size": `${size}px`,
  } as CSSProperties;
  return (
    <span
      className={`decor decor-${kind}${flip ? " decor-flip" : ""}`}
      style={style}
      aria-hidden="true"
    >
      {art[kind]}
    </span>
  );
}
