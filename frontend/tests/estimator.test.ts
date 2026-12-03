// Debounce of the live estimate, and dropping responses that are out of date.
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { load } from "./designer_helpers";

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

/** An estimator whose requests are answered by hand. */
async function setup() {
  const { createEstimator } = await load("../src/designer/estimator");
  const calls: { input: string; resolve: (v: string) => void; reject: (e: unknown) => void }[] =
    [];
  const results: string[] = [];
  const errors: unknown[] = [];
  const estimator = createEstimator({
    delayMs: 250,
    send: (input: string) =>
      new Promise<string>((resolve, reject) => calls.push({ input, resolve, reject })),
    onResult: (result: string) => results.push(result),
    onError: (error: unknown) => errors.push(error),
  });
  const wait = (ms: number) => vi.advanceTimersByTimeAsync(ms);
  return { estimator, calls, results, errors, wait };
}

test("nothing is sent before 250 ms", async () => {
  const { estimator, calls, wait } = await setup();

  estimator.request("a");
  await wait(249);
  expect(calls).toHaveLength(0);

  await wait(1);
  expect(calls.map((c) => c.input)).toEqual(["a"]);
});

test("quick changes send only the last one, 250 ms after it", async () => {
  const { estimator, calls, wait } = await setup();

  estimator.request("a");
  await wait(100);
  estimator.request("b");
  await wait(100);
  estimator.request("c");
  await wait(249);
  expect(calls).toHaveLength(0);

  await wait(1);
  expect(calls.map((c) => c.input)).toEqual(["c"]);
});

test("the response of the latest request is delivered", async () => {
  const { estimator, calls, results, wait } = await setup();

  estimator.request("a");
  await wait(250);
  calls[0].resolve("A");
  await wait(0);

  expect(results).toEqual(["A"]);
});

test("an older response arriving after a newer one is dropped", async () => {
  const { estimator, calls, results, wait } = await setup();

  estimator.request("a");
  await wait(250);
  estimator.request("b");
  await wait(250);
  calls[1].resolve("B");
  await wait(0);
  calls[0].resolve("A");
  await wait(0);

  expect(results).toEqual(["B"]);
});

test("an older response arriving before the newer one is dropped too", async () => {
  const { estimator, calls, results, wait } = await setup();

  estimator.request("a");
  await wait(250);
  estimator.request("b");
  await wait(250);
  calls[0].resolve("A");
  await wait(0);
  expect(results).toEqual([]);

  calls[1].resolve("B");
  await wait(0);
  expect(results).toEqual(["B"]);
});

test("a response is out of date as soon as the next change is made", async () => {
  const { estimator, calls, results, wait } = await setup();

  estimator.request("a");
  await wait(250);
  estimator.request("b");
  calls[0].resolve("A");
  await wait(0);

  expect(results).toEqual([]);
});

test("only the error of the latest request is reported", async () => {
  const { estimator, calls, errors, wait } = await setup();

  estimator.request("a");
  await wait(250);
  estimator.request("b");
  await wait(250);
  calls[0].reject("old");
  calls[1].reject("new");
  await wait(0);

  expect(errors).toEqual(["new"]);
});

test("cancel stops the pending request and drops the ones in flight", async () => {
  const { estimator, calls, results, wait } = await setup();

  estimator.request("a");
  await wait(250);
  estimator.request("b");
  estimator.cancel();
  calls[0].resolve("A");
  await wait(1000);

  expect(calls).toHaveLength(1);
  expect(results).toEqual([]);
});
