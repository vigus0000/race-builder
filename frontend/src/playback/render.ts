/** The only part that touches a canvas: it does what the commands say. */
import type { Command } from "./commands";

const FONT = '12px system-ui, "Microsoft JhengHei", sans-serif';

function draw(context: CanvasRenderingContext2D, command: Command): void {
  context.save();
  switch (command.kind) {
    case "path":
      context.globalAlpha = command.alpha ?? 1;
      context.strokeStyle = command.stroke;
      context.lineWidth = command.width;
      context.lineJoin = "round";
      context.lineCap = "round";
      context.beginPath();
      command.points.forEach(([x, y], i) =>
        i === 0 ? context.moveTo(x, y) : context.lineTo(x, y),
      );
      if (command.closed) context.closePath();
      context.stroke();
      break;
    case "circle":
      context.beginPath();
      context.arc(command.x, command.y, command.r, 0, 2 * Math.PI);
      if (command.fill) {
        context.fillStyle = command.fill;
        context.fill();
      }
      if (command.stroke) {
        context.strokeStyle = command.stroke;
        context.lineWidth = command.width;
        context.stroke();
      }
      break;
    case "rect":
      context.globalAlpha = command.alpha;
      context.fillStyle = command.fill;
      context.fillRect(command.x, command.y, command.w, command.h);
      break;
    case "text":
      context.font = FONT;
      context.fillStyle = command.fill;
      context.textAlign = command.align;
      context.textBaseline = command.baseline;
      context.fillText(command.text, command.x, command.y);
      break;
  }
  context.restore();
}

/** Draws a view of width by height CSS pixels, sharp on dense screens. */
export function render(
  canvas: HTMLCanvasElement,
  commands: Command[],
  width: number,
  height: number,
  density = 1,
): void {
  const context = canvas.getContext("2d");
  if (!context) return;
  const w = Math.round(width * density);
  const h = Math.round(height * density);
  // Setting a size clears the canvas and is slow, so only when it changes.
  if (canvas.width !== w) canvas.width = w;
  if (canvas.height !== h) canvas.height = h;
  context.setTransform(density, 0, 0, density, 0, 0);
  context.clearRect(0, 0, width, height);
  commands.forEach((command) => draw(context, command));
}
