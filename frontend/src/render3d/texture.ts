/** Paints livery commands onto a canvas that becomes a texture. */
import type { PaintCommand } from "./paint";

/** False where there is no 2D canvas, as in the tests. */
export function paint(canvas: HTMLCanvasElement, commands: PaintCommand[]): boolean {
  if (typeof CanvasRenderingContext2D === "undefined") return false;
  const context = canvas.getContext("2d");
  if (!context) return false;
  const { width, height } = canvas;
  for (const command of commands) {
    context.fillStyle = command.fill;
    if (command.kind === "rect") {
      // Half a pixel over, so that neighbours leave no seam.
      context.fillRect(
        command.x * width,
        command.y * height,
        command.w * width + 0.5,
        command.h * height + 0.5,
      );
    } else {
      context.font = `bold ${command.size * height}px system-ui, sans-serif`;
      context.textAlign = "center";
      context.textBaseline = "middle";
      context.fillText(command.text, command.x * width, command.y * height);
    }
  }
  return true;
}
