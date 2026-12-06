/** Triangle meshes as plain data. Axes: x forward, y left, z up, in metres.
 * Triangles run counterclockwise seen from outside.
 */

export type Material = "body" | "primary" | "accent" | "number" | "tyre" | "rim" | "carbon";

export interface Part {
  name: string;
  material: Material;
  /** x, y, z of each vertex. */
  positions: number[];
  indices: number[];
  /** u, v of each vertex, for the parts that are painted with a picture. */
  uvs?: number[];
}

export type Vec = [number, number, number];

export function part(
  name: string,
  material: Material,
  vertices: Vec[],
  indices: number[],
  uvs?: number[],
): Part {
  // Adding 0 turns -0 into 0, so the data survives a trip through JSON.
  const positions = vertices.flatMap((v) => v.map((value) => value + 0));
  return uvs ? { name, material, positions, indices, uvs } : { name, material, positions, indices };
}

// Corner ix * 4 + iy * 2 + iz: ix 0 rear, 1 front; iy 0 right, 1 left; iz 0 bottom, 1 top.
const FACES = [
  [4, 6, 7, 5], // front
  [0, 1, 3, 2], // rear
  [2, 3, 7, 6], // left
  [0, 4, 5, 1], // right
  [1, 5, 7, 3], // top
  [0, 2, 6, 4], // bottom
];

/** A solid with eight corners and six flat sides. */
export function hexahedron(
  name: string,
  material: Material,
  corner: (front: boolean, left: boolean, top: boolean) => Vec,
): Part {
  const vertices: Vec[] = [];
  for (let i = 0; i < 8; i++) vertices.push(corner(i >= 4, (i & 2) !== 0, (i & 1) !== 0));
  const indices = FACES.flatMap(([a, b, c, d]) => [a, b, c, a, c, d]);
  return part(name, material, vertices, indices);
}

export function box(
  name: string,
  material: Material,
  x: [number, number],
  y: [number, number],
  z: [number, number],
): Part {
  return hexahedron(name, material, (front, left, top) => [x[+front], y[+left], z[+top]]);
}

/** A flat box across the car, pitched so that its rear edge is the higher one. */
export function plank(
  name: string,
  material: Material,
  shape: {
    x: number;
    z: number;
    chord: number;
    thickness: number;
    halfWidth: number;
    angle_rad: number;
  },
): Part {
  const { x, z, chord, thickness, halfWidth, angle_rad } = shape;
  const cos = Math.cos(angle_rad);
  const sin = Math.sin(angle_rad);
  return hexahedron(name, material, (front, left, top) => {
    const along = ((front ? 1 : -1) * chord) / 2;
    const up = ((top ? 1 : -1) * thickness) / 2;
    return [x + along * cos + up * sin, left ? halfWidth : -halfWidth, z - along * sin + up * cos];
  });
}
