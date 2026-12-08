// Every setting explains what changing it does (docs/decisions/0012 3).
import { expect, test } from "vitest";

import { load } from "./designer_helpers";

const help = () => load("../src/designer/help");

async function fields(): Promise<string[]> {
  const { FIELD_LABELS } = await load("../src/designer/labels");
  return Object.keys(FIELD_LABELS);
}

test("every setting has an explanation and a size of effect", async () => {
  const { HELP } = await help();

  for (const path of await fields()) {
    expect(HELP[path]?.what.length, path).toBeGreaterThan(5);
    expect(["大", "中", "小", "無"], path).toContain(HELP[path].effect);
  }
});

test("a setting that does something says what happens", async () => {
  const { HELP } = await help();

  for (const path of await fields()) {
    const { effect, up, down, choices } = HELP[path];
    if (effect !== "無") expect(Boolean((up && down) || choices), path).toBe(true);
  }
});

test("what the model ignores is said to change nothing", async () => {
  const { HELP } = await help();

  for (const path of ["chassis.damper_rate_front_Nspm", "chassis.damper_rate_rear_Nspm"]) {
    expect(HELP[path].effect).toBe("無");
    expect(HELP[path].what).toContain("不影響");
  }
});

// The page tests find these messages by their words, so no help may repeat them.
test("the explanations do not repeat the page's own messages", async () => {
  const { HELP } = await help();
  const text = JSON.stringify(HELP);

  for (const message of ["無法測試", "胎溫過低", "沒有幽靈車", "設計已改動", "超出預算"]) {
    expect(text).not.toContain(message);
  }
});
