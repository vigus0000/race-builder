/** What the livery editor accepts, matching the rules of the contract: a color
 * as #RRGGBB and a number from 0 to 99. The server checks both again.
 */

/** The color as lowercase #rrggbb, or null. The # may be left out. */
export function readColor(raw: string): string | null {
  const match = /^#?([0-9a-fA-F]{6})$/.exec(raw.trim());
  return match ? `#${match[1].toLowerCase()}` : null;
}

export function readNumber(raw: string): number | null {
  const text = raw.trim();
  return /^\d{1,2}$/.test(text) ? Number(text) : null;
}
