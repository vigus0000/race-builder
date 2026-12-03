// Cost of a car (contract section 9.3). The cases are shared with the backend.
import { expect, test } from "vitest";

import { BUDGET_CASES, load } from "./designer_helpers";

test.each(BUDGET_CASES)("$name", async ({ parts, car, limit, expected }) => {
  const { quote } = await load("../src/designer/budget");

  const result = quote(parts, car, limit);

  expect(result.total).toBeCloseTo(expected.total, 9);
  expect(result.remaining).toBeCloseTo(expected.remaining, 9);
  expect(result.over).toBe(expected.over);
  expect(result.invalid).toEqual(expected.invalid);
});

test("the order of the rows does not matter", async () => {
  const { quote } = await load("../src/designer/budget");
  const { parts, car } = BUDGET_CASES.find((c) =>
    c.name.startsWith("an option that has no row"),
  );

  expect(quote([...parts].reverse(), car, 100)).toEqual(quote(parts, car, 100));
});
