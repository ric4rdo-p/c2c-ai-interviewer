/** Spread label positions so none is closer than `minGap` to its neighbour,
 * keeping each as near its own target as possible and inside [top, bottom]. */
export function spreadLabels(
  targets: number[],
  minGap: number,
  top: number,
  bottom: number,
): number[] {
  const order = targets
    .map((_, i) => i)
    .sort((a, b) => targets[a] - targets[b]);
  const placed = [...targets];

  let previous = top - minGap;
  for (const i of order) {
    placed[i] = Math.max(targets[i], previous + minGap);
    previous = placed[i];
  }

  let next = bottom + minGap;
  for (const i of [...order].reverse()) {
    placed[i] = Math.min(placed[i], next - minGap);
    next = placed[i];
  }
  return placed;
}

/** X position of point `index` out of `count`, evenly spread over [left, left + width]. */
export function pointX(
  index: number,
  count: number,
  left: number,
  width: number,
): number {
  return count < 2 ? left + width / 2 : left + (index * width) / (count - 1);
}

/** Index of the position in `xs` closest to `x`. */
export function nearestIndex(x: number, xs: number[]): number {
  let best = 0;
  for (let i = 1; i < xs.length; i += 1) {
    if (Math.abs(xs[i] - x) < Math.abs(xs[best] - x)) best = i;
  }
  return best;
}
