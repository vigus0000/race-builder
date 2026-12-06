/** The car as plain data: sizes, vertices and triangles. No drawing library.
 *
 * The ground is z = 0 and the middle of the wheelbase is x = 0. Wheelbase,
 * tracks, tyre size, wing areas, angles and element counts, ride heights,
 * diffuser angle and frontal area come from the design; the other shapes are
 * only for show and have no part in the simulation (docs/decisions/0011).
 */
import type { CarSpec } from "../api/types";
import { box, hexahedron, type Part, part, plank, type Vec } from "./mesh";

export type { Material, Part } from "./mesh";

export interface WingDimensions {
  /** Width and depth of the main element; span times chord is the wing area. */
  span_m: number;
  chord_m: number;
  /** Pitch of the main element. */
  angle_deg: number;
  elements: number;
}

export interface Dimensions {
  wheelbase_m: number;
  track_front_m: number;
  track_rear_m: number;
  length_m: number;
  width_m: number;
  height_m: number;
  front_wing: WingDimensions;
  rear_wing: WingDimensions;
}

export interface CarGeometry {
  parts: Part[];
  dimensions: Dimensions;
}

/** Span squared over area, before the width of the car limits the span. */
const FRONT_ASPECT = 8;
const REAR_ASPECT = 4;
const MAX_ELEMENTS = 10;
const FLOOR_THICKNESS = 0.025;
const WHEEL_SEGMENTS = 32;
const RING_POINTS = 24;
/** How far a number plate stands off the body. */
const PLATE_GAP = 0.006;

const radians = (degrees: number) => (degrees * Math.PI) / 180;
/** An imported design may hold anything; keep sizes drawable. */
const positive = (value: number) => Math.max(value, 0.01);

// ---- wheels -----------------------------------------------------------------

interface Axle {
  end: "front" | "rear";
  x: number;
  track: number;
}

function ring(x: number, y: number, z: number, radius: number): Vec[] {
  return Array.from({ length: WHEEL_SEGMENTS }, (_, i): Vec => {
    const angle = (i / WHEEL_SEGMENTS) * 2 * Math.PI;
    return [x + radius * Math.cos(angle), y, z + radius * Math.sin(angle)];
  });
}

/** Triangles between two rings of the same size; the normal is (b - a) x (next a - a). */
function band(a: number, b: number): number[] {
  const out: number[] = [];
  for (let i = 0; i < WHEEL_SEGMENTS; i++) {
    const j = (i + 1) % WHEEL_SEGMENTS;
    out.push(a + i, b + i, b + j, a + i, b + j, a + j);
  }
  return out;
}

function tyre(name: string, x: number, y: number, radius: number, width: number): Part {
  const left = y + width / 2;
  const right = y - width / 2;
  const inner = radius * 0.62;
  // Rings repeated, so that the tread and the walls are shaded on their own.
  const rings = [
    ring(x, right, radius, radius),
    ring(x, left, radius, radius),
    ring(x, left, radius, radius),
    ring(x, left, radius, inner),
    ring(x, right, radius, inner),
    ring(x, right, radius, radius),
  ];
  const n = WHEEL_SEGMENTS;
  return part(name, "tyre", rings.flat(), [...band(0, n), ...band(2 * n, 3 * n), ...band(4 * n, 5 * n)]);
}

/** The wheel inside the tyre: a barrel and a disc set back on each side. */
function rim(name: string, x: number, y: number, radius: number, width: number): Part {
  const inner = radius * 0.62;
  const set = width / 2 - 0.03;
  const rings = [
    ring(x, y - width / 2, radius, inner),
    ring(x, y + width / 2, radius, inner),
    ring(x, y + set, radius, inner),
    ring(x, y - set, radius, inner),
  ];
  const vertices = [...rings.flat(), [x, y + set, radius] as Vec, [x, y - set, radius] as Vec];
  const indices = band(WHEEL_SEGMENTS, 0);
  const hubLeft = 4 * WHEEL_SEGMENTS;
  for (let i = 0; i < WHEEL_SEGMENTS; i++) {
    const j = (i + 1) % WHEEL_SEGMENTS;
    indices.push(hubLeft, 2 * WHEEL_SEGMENTS + j, 2 * WHEEL_SEGMENTS + i);
    indices.push(hubLeft + 1, 3 * WHEEL_SEGMENTS + i, 3 * WHEEL_SEGMENTS + j);
  }
  return part(name, "rim", vertices, indices);
}

function wheels(axle: Axle, radius: number, width: number): Part[] {
  return (["left", "right"] as const).flatMap((side) => {
    const sign = side === "left" ? 1 : -1;
    const y = (sign * axle.track) / 2;
    const inner = (sign * (axle.track - width)) / 2;
    return [
      tyre(`wheel-${axle.end}-${side}`, axle.x, y, radius, width),
      rim(`rim-${axle.end}-${side}`, axle.x, y, radius, width),
      box(
        `arm-${axle.end}-${side}`,
        "carbon",
        [axle.x - 0.015, axle.x + 0.015],
        side === "left" ? [0.05, inner] : [inner, -0.05],
        [radius - 0.012, radius + 0.012],
      ),
    ];
  });
}

// ---- wings ------------------------------------------------------------------

function wingSize(
  spec: CarSpec["aero"]["front_wing"],
  aspect: number,
  widest: number,
): WingDimensions {
  const area = positive(spec.area_m2);
  const span = Math.min(Math.sqrt(area * aspect), widest);
  return {
    span_m: span,
    chord_m: area / span,
    angle_deg: spec.angle_deg,
    elements: Math.max(1, Math.min(MAX_ELEMENTS, Math.round(spec.elements))),
  };
}

/** The elements and their end plates. The main element's middle is at x and its
 * lowest edge, the leading one, at about height z.
 */
function wing(end: "front" | "rear", size: WingDimensions, x: number, z: number) {
  const { span_m, chord_m, angle_deg, elements } = size;
  const angle = radians(angle_deg);
  const thickness = chord_m * 0.08;
  const middle = z + (chord_m / 2) * Math.sin(angle) + (thickness / 2) * Math.cos(angle);
  const halfWidth = span_m / 2;
  const planks = [
    plank(`${end}-wing-1`, "accent", {
      x,
      z: middle,
      chord: chord_m,
      thickness,
      halfWidth,
      angle_rad: angle,
    }),
  ];
  // The further elements are flaps above the rear half of the main one.
  for (let i = 1; i < elements; i++) {
    const chord = chord_m * 0.45;
    const pitch = radians(Math.min(angle_deg + 8 * i, 70));
    const low = middle + (chord_m / 4) * Math.sin(angle) + 0.03 + 0.05 * (i - 1);
    planks.push(
      plank(`${end}-wing-${i + 1}`, "accent", {
        x: x - chord_m * (0.3 + 0.08 * (i - 1)),
        z: low + (chord / 2) * Math.sin(pitch),
        chord,
        thickness: chord * 0.08,
        halfWidth,
        angle_rad: pitch,
      }),
    );
  }
  const along = (axis: number) =>
    planks.flatMap((p) => p.positions.filter((_, i) => i % 3 === axis));
  const xs = along(0);
  const zs = along(2);
  const xRange: [number, number] = [Math.min(...xs), Math.max(...xs)];
  const zRange: [number, number] = [Math.max(0.005, Math.min(...zs) - 0.02), Math.max(...zs) + 0.02];
  return [
    ...planks,
    box(`${end}-wing-endplate-left`, "primary", xRange, [halfWidth, halfWidth + 0.012], zRange),
    box(`${end}-wing-endplate-right`, "primary", xRange, [-halfWidth - 0.012, -halfWidth], zRange),
  ];
}

// ---- body -------------------------------------------------------------------

/** A cross section of the body. */
interface Station {
  x: number;
  halfWidth: number;
  bottom: number;
  top: number;
}

const rounded = (value: number) => Math.sign(value) * Math.abs(value) ** 0.6;

/** A smooth shell through the cross sections, tail first. The texture runs along
 * it from the tail (u = 0) to the nose and around it with v = 0.5 on top.
 */
function shell(stations: Station[]): Part {
  const tail = stations[0].x;
  const length = stations[stations.length - 1].x - tail;
  const u = (x: number) => (x - tail) / length;
  const vertices: Vec[] = [];
  const uvs: number[] = [];
  for (const s of stations) {
    for (let i = 0; i <= RING_POINTS; i++) {
      // From the bottom, up the left side, over the top and down the right.
      const angle = (i / RING_POINTS) * 2 * Math.PI - Math.PI / 2;
      vertices.push([
        s.x,
        i <= RING_POINTS / 2
          ? (s.halfWidth * Math.abs(rounded(Math.cos(angle))))
          : -(s.halfWidth * Math.abs(rounded(Math.cos(angle)))),
        (s.bottom + s.top) / 2 + ((s.top - s.bottom) / 2) * rounded(Math.sin(angle)),
      ]);
      uvs.push(u(s.x), i / RING_POINTS);
    }
  }
  const indices: number[] = [];
  const size = RING_POINTS + 1;
  for (let k = 0; k + 1 < stations.length; k++) {
    for (let i = 0; i < RING_POINTS; i++) {
      const a = k * size + i;
      const b = a + size;
      indices.push(a, a + 1, b + 1, a, b + 1, b);
    }
  }
  for (const [k, outward] of [
    [0, false],
    [stations.length - 1, true],
  ] as const) {
    const s = stations[k];
    const centre = vertices.length;
    vertices.push([s.x, 0, (s.bottom + s.top) / 2]);
    uvs.push(u(s.x), 0.5);
    for (let i = 0; i < RING_POINTS; i++) {
      const a = k * size + i;
      indices.push(centre, outward ? a : a + 1, outward ? a + 1 : a);
    }
  }
  // Rounding can put u a hair outside the square.
  return part("body", "body", vertices, indices, uvs.map((v) => Math.min(1, Math.max(0, v))));
}

/** Four corners in the order of the texture: (0,0), (1,0), (0,1), (1,1). */
function plate(name: string, corners: [Vec, Vec, Vec, Vec]): Part {
  return part(name, "number", corners, [0, 1, 3, 0, 3, 2], [0, 0, 1, 0, 0, 1, 1, 1]);
}

const mix = (a: number, b: number, t: number) => a + (b - a) * t;

function body(h: number, noseTip: number, halfWidth: number, floorTop: (x: number) => number) {
  const tail: Station = { x: -h - 0.5, halfWidth: 0.08, bottom: 0.3, top: 0.45 };
  const rearAxle: Station = { x: -h, halfWidth: 0.2, bottom: floorTop(-h) + 0.05, top: 0.62 };
  const airbox: Station = {
    x: -0.55 * h,
    halfWidth: halfWidth * 0.8,
    bottom: floorTop(-0.55 * h),
    top: 0.95,
  };
  const podRear: Station = { x: -0.3 * h, halfWidth, bottom: floorTop(-0.3 * h), top: 0.66 };
  const podFront: Station = { x: 0.25 * h, halfWidth, bottom: floorTop(0.25 * h), top: 0.64 };
  const frontBulk: Station = {
    x: 0.75 * h,
    halfWidth: 0.24,
    bottom: Math.max(floorTop(0.75 * h), 0.18),
    top: 0.6,
  };
  const noseRear: Station = { x: h + 0.1, halfWidth: 0.18, bottom: 0.22, top: 0.52 };
  const noseFront: Station = { x: h + 0.7, halfWidth: 0.12, bottom: 0.22, top: 0.38 };
  const tip: Station = { x: noseTip, halfWidth: 0.05, bottom: 0.22, top: 0.3 };

  const sideX = (podRear.x + podFront.x) / 2;
  const sideLength = Math.min(0.42, (podFront.x - podRear.x) * 0.9);
  const sideZ = (podRear.bottom + podRear.top + podFront.bottom + podFront.top) / 4;
  const side = (name: string, sign: 1 | -1) => {
    const y = sign * (halfWidth + PLATE_GAP);
    // Seen from outside, the texture's right is the rear on the left side.
    const x0 = sideX + (sign * sideLength) / 2;
    const x1 = sideX - (sign * sideLength) / 2;
    return plate(name, [
      [x0, y, sideZ - 0.15],
      [x1, y, sideZ - 0.15],
      [x0, y, sideZ + 0.15],
      [x1, y, sideZ + 0.15],
    ]);
  };
  const onNose = (x: number, y: number): Vec => {
    const t = (x - noseRear.x) / (noseFront.x - noseRear.x);
    return [x, y, mix(noseRear.top, noseFront.top, t) + PLATE_GAP];
  };
  return [
    shell([tail, rearAxle, airbox, podRear, podFront, frontBulk, noseRear, noseFront, tip]),
    // Read from in front of the car: the top of the digits points to the tail.
    plate("number-nose", [
      onNose(h + 0.5, -0.12),
      onNose(h + 0.5, 0.12),
      onNose(h + 0.18, -0.12),
      onNose(h + 0.18, 0.12),
    ]),
    side("number-left", 1),
    side("number-right", -1),
  ];
}

// ---- the whole car ----------------------------------------------------------

function extents(parts: Part[]) {
  return [0, 1, 2].map((axis) => {
    let min = Infinity;
    let max = -Infinity;
    for (const p of parts) {
      for (let i = axis; i < p.positions.length; i += 3) {
        min = Math.min(min, p.positions[i]);
        max = Math.max(max, p.positions[i]);
      }
    }
    return max - min;
  });
}

export function buildCarGeometry(car: CarSpec): CarGeometry {
  const { aero, chassis, tires } = car;
  const h = positive(chassis.wheelbase_m) / 2;
  const radius = positive(tires.rolling_radius_m);
  const tyreWidth = Math.max(tires.width_m, 0.08);
  const front = wingSize(aero.front_wing, FRONT_ASPECT, chassis.track_front_m + tyreWidth);
  const rear = wingSize(aero.rear_wing, REAR_ASPECT, chassis.track_rear_m + tyreWidth);
  const frontWingX = h + radius + 0.12 + front.chord_m / 2;
  const frontWingZ = positive(aero.ride_height_front_m) + 0.04;
  const rearWingX = -h - 0.45;
  const rearWingZ = Math.max(0.85, 2 * radius + 0.12);

  // The floor lies between the wheels, its ends at the two ride heights.
  const floorFront = Math.max(h - radius - 0.08, 0.1);
  const floorRear = -floorFront;
  const floorHalf = (Math.min(chassis.track_front_m, chassis.track_rear_m) / 2) * 0.85;
  const rideFront = positive(aero.ride_height_front_m);
  const rideRear = positive(aero.ride_height_rear_m);
  const floorTop = (x: number) => {
    const t = Math.min(1, Math.max(0, (x - floorRear) / (floorFront - floorRear)));
    return mix(rideRear, rideFront, t) + FLOOR_THICKNESS;
  };
  const floor = hexahedron("floor", "carbon", (isFront, left, top) => [
    isFront ? floorFront : floorRear,
    left ? floorHalf : -floorHalf,
    (isFront ? rideFront : rideRear) + (top ? FLOOR_THICKNESS : 0),
  ]);

  const diffuserLength = 0.45;
  const diffuserAngle = radians(aero.diffuser_angle_deg);
  const diffuser = plank("diffuser", "carbon", {
    x: floorRear - (diffuserLength / 2) * Math.cos(diffuserAngle),
    z: rideRear + 0.01 + (diffuserLength / 2) * Math.sin(diffuserAngle),
    chord: diffuserLength,
    thickness: 0.02,
    halfWidth: floorHalf * 0.8,
    angle_rad: diffuserAngle,
  });

  // The frontal area widens or narrows the side pods.
  const halfWidth = Math.min(0.7, Math.max(0.3, 0.5 * Math.sqrt(positive(aero.frontal_area_m2) / 1.4)));
  const frontWing = wing("front", front, frontWingX, frontWingZ);
  const rearWing = wing("rear", rear, rearWingX, rearWingZ);
  const mount = frontWing[0].positions.filter((_, i) => i % 3 === 2);
  const mountZ = (Math.min(...mount) + Math.max(...mount)) / 2;
  const noseZ = 0.24;
  const pylons = [
    ...([1, -1] as const).map((sign) =>
      box(
        `front-wing-pylon-${sign > 0 ? "left" : "right"}`,
        "carbon",
        [frontWingX - 0.03, frontWingX + 0.01],
        sign > 0 ? [0.03, 0.045] : [-0.045, -0.03],
        [Math.min(mountZ, noseZ), Math.max(mountZ, noseZ) + 0.02],
      ),
    ),
    box("rear-wing-pylon", "carbon", [rearWingX - 0.05, rearWingX + 0.05], [-0.02, 0.02], [0.38, rearWingZ]),
  ];

  const parts = [
    ...body(h, Math.max(h + 0.85, frontWingX), halfWidth, floorTop),
    floor,
    diffuser,
    ...frontWing,
    ...rearWing,
    ...pylons,
    ...wheels({ end: "front", x: h, track: chassis.track_front_m }, radius, tyreWidth),
    ...wheels({ end: "rear", x: -h, track: chassis.track_rear_m }, radius, tyreWidth),
  ];
  const [length_m, width_m, height_m] = extents(parts);
  return {
    parts,
    dimensions: {
      wheelbase_m: chassis.wheelbase_m,
      track_front_m: chassis.track_front_m,
      track_rear_m: chassis.track_rear_m,
      length_m,
      width_m,
      height_m,
      front_wing: front,
      rear_wing: rear,
    },
  };
}
