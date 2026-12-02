import assert from "node:assert/strict";
import test from "node:test";
import {
  nearestIndex,
  pointX,
  spreadLabels,
} from "../src/features/dashboard/trendChart.ts";

test("labels that are far apart stay where they are", () => {
  assert.deepEqual(spreadLabels([10, 50, 100], 14, 0, 200), [10, 50, 100]);
});

test("crowded labels are pushed apart and keep their order", () => {
  const placed = spreadLabels([40, 42, 45, 90], 14, 0, 200);
  assert.deepEqual(
    placed.slice().sort((a, b) => a - b),
    placed,
  );
  for (let i = 1; i < placed.length; i += 1) {
    assert.ok(placed[i] - placed[i - 1] >= 14);
  }
  assert.equal(placed[3], 90);
});

test("labels are not pushed outside the plot", () => {
  const placed = spreadLabels([2, 3, 198, 199], 14, 0, 200);
  assert.ok(Math.min(...placed) >= 0);
  assert.ok(Math.max(...placed) <= 200);
  assert.ok(placed[1] - placed[0] >= 14);
  assert.ok(placed[3] - placed[2] >= 14);
});

test("points are spread evenly, and one point sits in the middle", () => {
  assert.equal(pointX(0, 3, 40, 200), 40);
  assert.equal(pointX(1, 3, 40, 200), 140);
  assert.equal(pointX(2, 3, 40, 200), 240);
  assert.equal(pointX(0, 1, 40, 200), 140);
});

test("the nearest point wins, and ties go to the earlier one", () => {
  assert.equal(nearestIndex(10, [0, 100, 200]), 0);
  assert.equal(nearestIndex(120, [0, 100, 200]), 1);
  assert.equal(nearestIndex(50, [0, 100, 200]), 0);
  assert.equal(nearestIndex(500, [0, 100, 200]), 2);
});
