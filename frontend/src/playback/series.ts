/** Looking values up in sampled series. Nothing here computes physics. */

export function clamp(value: number, low: number, high: number): number {
  return Math.min(high, Math.max(low, value));
}

/** The last index whose value is not above x; 0 when x is before the first.
 * The values must increase.
 */
export function indexAtOrBefore(values: number[], x: number): number {
  let low = 0;
  let high = values.length - 1;
  while (low < high) {
    const middle = Math.ceil((low + high) / 2);
    if (values[middle] <= x) low = middle;
    else high = middle - 1;
  }
  return low;
}

/** ys at x, linear between the samples and held beyond the ends. */
export function interpolate(xs: number[], ys: number[], x: number): number {
  const last = xs.length - 1;
  const at = clamp(x, xs[0], xs[last]);
  const i = indexAtOrBefore(xs, at);
  if (i === last) return ys[last];
  const share = (at - xs[i]) / (xs[i + 1] - xs[i]);
  return ys[i] + (ys[i + 1] - ys[i]) * share;
}
