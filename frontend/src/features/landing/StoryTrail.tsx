import { useEffect, useRef } from "react";
import asking from "../../assets/cody-02-speaking.svg";
import listening from "../../assets/cody-04-listening.svg";
import followUp from "../../assets/cody-06-follow-up.svg";
import finish from "../../assets/cody-09-wrap-up.svg";
import { storyPath, storyPosition, type ChapterBounds } from "./storyMotion";

const poses = [asking, listening, followUp, finish];

export function StoryTrail() {
  const trail = useRef<HTMLDivElement>(null);
  const guide = useRef<SVGPathElement>(null);
  const ink = useRef<SVGPathElement>(null);
  const rider = useRef<HTMLImageElement>(null);

  useEffect(() => {
    const box = trail.current;
    const path = guide.current;
    const stroke = ink.current;
    const cody = rider.current;
    if (!box || !path || !stroke || !cody) return;
    const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const narrow = window.matchMedia("(max-width: 760px)");
    let length = 0;
    // The ink is already drawn where the trail leaves the hero's curve.
    let head = 0;
    let frame = 0;
    let pose = -1;
    const articles = Array.from(
      box.parentElement?.querySelectorAll<HTMLElement>(".story-moment") ?? [],
    );
    const scenes = articles.map((article) =>
      article.querySelector<HTMLElement>(".story-scene"),
    );
    let chapters: ChapterBounds[] = [];
    let samples: { y: number; distance: number }[] = [];

    function draw() {
      frame = 0;
      if (!box || !path || !stroke || !cody) return;
      const bounds = box.getBoundingClientRect();
      if (!bounds.height) return;
      const progress = storyPosition(bounds.top, bounds.height, innerHeight);
      if (motion.matches) {
        stroke.style.strokeDashoffset = "0";
        return;
      }
      if (!length || samples.length < 2) return;
      const y = head + (bounds.height - head) * progress;
      // Arc length and vertical scroll diverge on the wide turns. Interpolate the
      // measured path so the rider stays at the reading line through every turn.
      const end = samples.findIndex((sample) => sample.y >= y);
      const next = samples[end < 0 ? samples.length - 1 : Math.max(1, end)];
      const prev = samples[end < 0 ? samples.length - 2 : Math.max(0, end - 1)];
      const ratio = Math.min(
        1,
        Math.max(0, (y - prev.y) / (next.y - prev.y || 1)),
      );
      const distance = prev.distance + ratio * (next.distance - prev.distance);
      stroke.style.strokeDashoffset = String(1 - distance / length);
      const point = path.getPointAtLength(distance);
      cody.style.left = `${point.x}px`;
      cody.style.top = `${point.y}px`;
      const nextPose = chapters.filter((chapter) => chapter.bottom <= y).length;
      scenes.forEach((scene, i) => {
        if (!scene) return;
        const { top, readingHeight, bottom } = chapters[i];
        const local =
          (y - top - readingHeight) / (bottom - top - readingHeight);
        scene.style.setProperty(
          "--travel",
          String(Math.max(-1, Math.min(1, local * 2 - 1))),
        );
      });
      const sprite = Math.min(poses.length - 1, nextPose);
      if (pose !== sprite) {
        cody.src = poses[sprite];
        pose = sprite;
      }
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(draw);
    }
    function measure() {
      if (!box || !path || !stroke) return;
      const origin = box.getBoundingClientRect().top;
      chapters = articles.map((article, i) => {
        const top = article.getBoundingClientRect().top - origin;
        const height = article.offsetHeight;
        return {
          top,
          readingHeight: height - (scenes[i]?.offsetHeight ?? 0),
          bottom: top + height,
        };
      });
      const d = storyPath(box.clientWidth, chapters, narrow.matches);
      path.setAttribute("d", d);
      stroke.setAttribute("d", d);
      length = path.getTotalLength();
      head = parseFloat(getComputedStyle(stroke).strokeWidth) * 1.5 || 0;
      samples = Array.from({ length: 201 }, (_, i) => {
        const distance = (i * length) / 200;
        return { distance, y: path.getPointAtLength(distance).y };
      });
      schedule();
    }
    function listen() {
      window.removeEventListener("scroll", schedule);
      if (!motion.matches)
        window.addEventListener("scroll", schedule, { passive: true });
      measure();
    }
    const resize = new ResizeObserver(measure);
    resize.observe(box);
    listen();
    motion.addEventListener("change", listen);
    window.addEventListener("resize", measure);
    return () => {
      resize.disconnect();
      motion.removeEventListener("change", listen);
      window.removeEventListener("resize", measure);
      window.removeEventListener("scroll", schedule);
      cancelAnimationFrame(frame);
    };
  }, []);

  return (
    <div className="story-trail" ref={trail} aria-hidden="true">
      <svg width="100%" height="100%" fill="none">
        <path ref={guide} className="trail-guide" />
        <path
          ref={ink}
          className="trail-ink"
          pathLength="1"
          strokeDasharray="1"
        />
      </svg>
      <img ref={rider} src={asking} alt="" className="trail-rider" />
    </div>
  );
}
