// The estimate says in words what the change did (docs/decisions/0012 4).
import { expect, test } from "vitest";

import { estimate, load } from "./designer_helpers";

const summary = () => load("../src/designer/summary");

function withLap(lap: number, delta: number, others: Record<string, number> = {}) {
  const result = estimate({ lap_time_s: delta, ...others });
  result.current.lap_time_s = lap;
  return result;
}

test.each([
  [-1.464, "比範例車快 1.464 s", "better"],
  [0.8, "比範例車慢 0.800 s", "worse"],
  [0, "和範例車一樣快", "same"],
])("a lap difference of %s s reads %s", async (delta, text, tone) => {
  const { headline } = await summary();

  expect(headline(withLap(65, delta), "範例車")).toMatchObject({ text, tone });
});

test("a difference inside the uncertainty is called uncertain", async () => {
  const { headline } = await summary();

  expect(headline(withLap(65, -0.3), "範例車").unsure).toBe(true); // 0.9 % of 65 s
  expect(headline(withLap(65, -1.0), "範例車").unsure).toBe(false);
  expect(headline(withLap(65, 0), "範例車").unsure).toBe(false);
});

test("what got better and what got worse is listed", async () => {
  const { changes } = await summary();

  const result = changes(withLap(65, -1, { v_max_mps: -3, ay_max_g: 0.2, tire_temp_max_C: 5 }));

  expect(result.better).toEqual(["圈速", "側向 G"]);
  expect(result.worse).toEqual(["最高速"]);
});

test("every metric belongs to one group and has a plain explanation", async () => {
  const { GROUPS, GLOSS } = await summary();
  const { deltaRows } = await load("../src/designer/delta");

  const grouped = GROUPS.flatMap((group: any) => group.keys);
  expect([...grouped].sort()).toEqual(deltaRows(estimate()).map((r: any) => r.key).sort());
  for (const key of grouped) expect(GLOSS[key].length, key).toBeGreaterThan(5);
});
