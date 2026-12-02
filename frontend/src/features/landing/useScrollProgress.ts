import { useEffect, type RefObject } from "react";
import { pinnedProgress } from "./storyMotion";

/** Writes how far a section has scrolled (0 to 1) into its --p variable, for CSS to animate.
 * The section's first child is its sticky stage. */
export function useScrollProgress(section: RefObject<HTMLElement>) {
  useEffect(() => {
    const box = section.current;
    const stage = box?.firstElementChild;
    if (!box || !stage) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let frame = 0;

    function update() {
      frame = 0;
      if (!box || !stage) return;
      const stickTop = parseFloat(getComputedStyle(stage).top) || 0;
      const distance = box.offsetHeight - stage.clientHeight;
      const progress = pinnedProgress(
        box.getBoundingClientRect().top,
        stickTop,
        distance,
      );
      box.style.setProperty("--p", progress.toFixed(4));
      box.toggleAttribute("data-late", progress > 0.8);
      // Once Cody has left the hero, the trail's Cody takes over. Never both.
      box.toggleAttribute("data-done", progress >= 0.999);
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(update);
    }
    function listen() {
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      if (motion.matches) {
        // Without motion the stylesheet shows the finished scene.
        box?.style.removeProperty("--p");
        box?.removeAttribute("data-late");
        box?.removeAttribute("data-done");
        return;
      }
      window.addEventListener("scroll", schedule, { passive: true });
      window.addEventListener("resize", schedule);
      schedule();
    }
    listen();
    motion.addEventListener("change", listen);
    return () => {
      motion.removeEventListener("change", listen);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      cancelAnimationFrame(frame);
    };
  }, [section]);
}
