/** What the drawing functions return. Coordinates are pixels of the view;
 * role says what a command shows, for tests and for reading the list.
 */

export type Point = [number, number];

export interface PathCommand {
  kind: "path";
  role: string;
  points: Point[];
  stroke: string;
  width: number;
  closed?: boolean;
  alpha?: number;
}

export interface CircleCommand {
  kind: "circle";
  role: string;
  x: number;
  y: number;
  r: number;
  fill: string | null;
  stroke: string | null;
  width: number;
}

export interface RectCommand {
  kind: "rect";
  role: string;
  x: number;
  y: number;
  w: number;
  h: number;
  fill: string;
  alpha: number;
}

export interface TextCommand {
  kind: "text";
  role: string;
  x: number;
  y: number;
  text: string;
  fill: string;
  align: "left" | "center" | "right";
  baseline: "top" | "middle" | "bottom";
}

export type Command = PathCommand | CircleCommand | RectCommand | TextCommand;
