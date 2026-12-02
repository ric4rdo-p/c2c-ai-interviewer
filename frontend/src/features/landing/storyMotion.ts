export function storyPosition(top: number, height: number, viewport: number) {
  return Math.min(1, Math.max(0, (viewport * 0.52 - top) / height));
}

export type ChapterBounds = {
  top: number;
  readingHeight: number;
  bottom: number;
};

/** Stay in the reading gutter, then sweep out into the illustrated space between chapters. */
export function storyPath(
  width: number,
  chapters: ChapterBounds[],
  narrow: boolean,
) {
  const spine = narrow ? 23 : width / 2;
  const gutter = narrow ? 10 : width * 0.04;
  let path = `M ${spine} 0`;
  const first = chapters[0]?.top ?? 0;
  if (first > 0) path += ` L ${spine} ${first}`;
  chapters.forEach(({ top, readingHeight, bottom }, index) => {
    const side = index % 2 === 0 ? 1 : -1;
    const exit = top + readingHeight;
    const bend = spine + gutter * side;
    path += ` C ${spine} ${top + readingHeight * 0.2}, ${bend} ${top + readingHeight * 0.25}, ${bend} ${top + readingHeight * 0.5}`;
    path += ` S ${spine} ${exit - readingHeight * 0.12}, ${spine} ${exit}`;
    const gap = bottom - exit;
    if (gap > 0) {
      const outer = narrow ? width * 0.9 : spine + width * 0.36 * side;
      path += ` C ${spine} ${exit + gap * 0.24}, ${outer} ${exit + gap * 0.12}, ${outer} ${exit + gap * 0.48}`;
      path += ` S ${spine} ${bottom - gap * 0.24}, ${spine} ${bottom}`;
    }
  });
  return path;
}

/** How far a tall section has scrolled while its sticky stage stays pinned, from 0 to 1. */
export function pinnedProgress(
  top: number,
  stickTop: number,
  distance: number,
) {
  if (distance <= 0) return 1;
  return Math.min(1, Math.max(0, (stickTop - top) / distance));
}
