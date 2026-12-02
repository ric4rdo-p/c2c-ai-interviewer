import assert from "node:assert/strict";
import test from "node:test";
import {
  pinnedProgress,
  storyPath,
  storyPosition,
} from "../src/features/landing/storyMotion.ts";

test("the trail stays within its endpoints and reverses with scroll", () => {
  assert.equal(storyPosition(800, 1000, 1000), 0);
  assert.equal(storyPosition(20, 1000, 1000), 0.5);
  assert.equal(storyPosition(-900, 1000, 1000), 1);
  assert.equal(storyPosition(270, 1000, 1000), 0.25);
});

test("the trail stays in the reading gutter, then makes wide turns in the illustrated gaps", () => {
  for (const [width, narrow, center] of [
    [1000, false, 500],
    [360, true, 23],
  ]) {
    const path = storyPath(
      width,
      [
        { top: 0, readingHeight: 380, bottom: 600 },
        { top: 600, readingHeight: 320, bottom: 1200 },
      ],
      narrow,
    );
    assert.ok(path.startsWith(`M ${center} 0 `));
    assert.ok(path.endsWith(`${center} 1200`));
    assert.equal(path.split(" C ").length - 1, 4);
    assert.ok(path.includes(`${narrow ? 324 : 860} ${380 + 220 * 0.48}`));
    assert.ok(path.includes(`${narrow ? 324 : 140} ${920 + 280 * 0.48}`));
  }
});

test("a pinned section starts at 0, ends at 1, and has no distance to travel when it fits", () => {
  assert.equal(pinnedProgress(64, 64, 1000), 0);
  assert.equal(pinnedProgress(200, 64, 1000), 0);
  assert.equal(pinnedProgress(-436, 64, 1000), 0.5);
  assert.equal(pinnedProgress(-2000, 64, 1000), 1);
  assert.equal(pinnedProgress(64, 64, 0), 1);
});
