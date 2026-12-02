import Lenis from "lenis";
import "lenis/dist/lenis.css";
import { useEffect } from "react";

/** Eased page scrolling for pages that animate with scroll. Off when the user asks for less motion. */
export function useSmoothScroll() {
  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const topbar = parseFloat(
      getComputedStyle(document.documentElement).getPropertyValue("--topbar-h"),
    );
    const lenis = new Lenis({
      autoRaf: true,
      lerp: 0.085,
      // Anchor links land below the sticky top bar.
      anchors: { offset: -(topbar || 0) },
    });
    return () => lenis.destroy();
  }, []);
}
