// The Three.js scene: only that it can be built and updated in place. There is
// no WebGL here, so nothing is looked at.
import { expect, test, vi } from "vitest";

import { exampleCar, load } from "./designer_helpers";

async function setup() {
  const { createCarScene } = await load("../src/render3d/scene");
  const { buildCarGeometry } = await load("../src/render3d/geometry");
  const car = await exampleCar();
  const view = createCarScene();
  view.update(buildCarGeometry(car), car.livery);
  const meshes = () => {
    const found: any[] = [];
    view.scene.traverse((o: any) => o.isMesh && o.userData.part && found.push(o));
    return new Map(found.map((m) => [m.userData.part, m]));
  };
  const change = (edit: (c: any) => void) => {
    edit(car);
    view.update(buildCarGeometry(car), car.livery);
  };
  return { view, car, meshes, change, geometry: () => buildCarGeometry(car) };
}

test("a scene can be built with one mesh per part", async () => {
  const { meshes, geometry } = await setup();

  expect([...meshes().keys()].sort()).toEqual(geometry().parts.map((p: any) => p.name).sort());
});

test("a changed size moves the existing meshes", async () => {
  const { meshes, change } = await setup();
  const before = meshes();
  const wheel = before.get("wheel-front-left");
  wheel.geometry.computeBoundingBox();
  const x = wheel.geometry.boundingBox.max.x;

  change((car) => (car.chassis.wheelbase_m += 0.4));

  const after = meshes();
  for (const [name, mesh] of after) expect(mesh, name).toBe(before.get(name));
  wheel.geometry.computeBoundingBox();
  expect(wheel.geometry.boundingBox.max.x).toBeCloseTo(x + 0.2, 5);
});

test("a changed element count adds and removes only wing meshes", async () => {
  const { meshes, change } = await setup();
  const before = meshes();

  change((car) => (car.aero.front_wing.elements = 5));
  const more = meshes();
  change((car) => (car.aero.front_wing.elements = 1));
  const fewer = meshes();

  expect(more.size).toBe(before.size + 2);
  expect(fewer.size).toBe(before.size - 2);
  expect(fewer.get("body")).toBe(before.get("body"));
  expect(fewer.get("front-wing-1")).toBe(before.get("front-wing-1"));
  expect(fewer.has("front-wing-2")).toBe(false);
});

test("new colors repaint the existing materials", async () => {
  const { meshes, change } = await setup();
  const body = meshes().get("body").material;
  const accent = meshes().get("front-wing-1").material;

  change((car) => {
    car.livery.primary_color = "#00ff00";
    car.livery.secondary_color = "#0000ff";
  });

  expect(meshes().get("body").material).toBe(body);
  expect(meshes().get("front-wing-1").material).toBe(accent);
  expect(accent.color.getHexString()).toBe("0000ff");
});

test("disposing empties the scene", async () => {
  const { view, meshes } = await setup();

  view.dispose();

  expect(meshes().size).toBe(0);
});

function fakeRenderer() {
  return {
    render: vi.fn(),
    setSize: vi.fn(),
    setPixelRatio: vi.fn(),
    dispose: vi.fn(),
  };
}

test("a viewer draws with its renderer and lets go of it", async () => {
  const { createViewer } = await load("../src/render3d/viewer");
  const car = await exampleCar();
  const renderer = fakeRenderer();

  const viewer = createViewer(document.createElement("canvas"), { createRenderer: () => renderer });
  viewer.update(car);
  viewer.resize(640, 360);
  const drawn = renderer.render.mock.calls.length;
  viewer.dispose();

  expect(drawn).toBeGreaterThanOrEqual(2);
  expect(renderer.setSize).toHaveBeenCalledWith(640, 360, false);
  expect(renderer.dispose).toHaveBeenCalled();
});
