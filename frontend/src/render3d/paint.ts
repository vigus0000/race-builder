/** The livery as painting commands on a unit square. On the body, x runs from
 * the tail to the nose and y = 0.5 is the top of the car.
 */
import type { CarSpec } from "../api/types";

export type Livery = CarSpec["livery"];

export type PaintCommand =
  | { kind: "rect"; x: number; y: number; w: number; h: number; fill: string }
  /** Centred on x, y; size is the letter height as a part of the square. */
  | { kind: "text"; x: number; y: number; text: string; fill: string; size: number };

/** Squares of the checker pattern along each side. */
export const CHECKS = 8;
const STRIPE_WIDTH = 0.14;
const GRADIENT_STEPS = 64;

function rect(x: number, y: number, w: number, h: number, fill: string): PaintCommand {
  return { kind: "rect", x, y, w, h, fill };
}

const channels = (color: string) =>
  [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16));

function between(from: string, to: string, t: number): string {
  const b = channels(to);
  const mixed = channels(from).map((a, i) => Math.round(a + (b[i] - a) * t));
  return `#${mixed.map((v) => v.toString(16).padStart(2, "0")).join("")}`;
}

export function bodyPaint(livery: Livery): PaintCommand[] {
  const { primary_color: primary, secondary_color: secondary, pattern } = livery;
  const base = rect(0, 0, 1, 1, primary);
  switch (pattern) {
    case "stripe":
      return [base, rect(0, 0.5 - STRIPE_WIDTH / 2, 1, STRIPE_WIDTH, secondary)];
    case "checker": {
      const commands = [base];
      for (let i = 0; i < CHECKS; i++) {
        for (let j = 0; j < CHECKS; j++) {
          if ((i + j) % 2) commands.push(rect(i / CHECKS, j / CHECKS, 1 / CHECKS, 1 / CHECKS, secondary));
        }
      }
      return commands;
    }
    case "gradient":
      return Array.from({ length: GRADIENT_STEPS }, (_, i) =>
        rect(i / GRADIENT_STEPS, 0, 1 / GRADIENT_STEPS, 1, between(secondary, primary, i / (GRADIENT_STEPS - 1))),
      );
    default:
      return [base];
  }
}

/** Relative luminance of an sRGB color (WCAG). */
function luminance(color: string): number {
  const [r, g, b] = channels(color).map((value) => {
    const c = value / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** The number on a plate of the secondary color, in black or white, whichever
 * stands out more.
 */
export function numberPaint(livery: Livery): PaintCommand[] {
  const plate = livery.secondary_color;
  // Above this luminance black has the higher contrast.
  const ink = luminance(plate) > 0.179 ? "#000000" : "#ffffff";
  return [
    rect(0, 0, 1, 1, plate),
    { kind: "text", x: 0.5, y: 0.5, text: String(livery.number), fill: ink, size: 0.72 },
  ];
}
