/** The scene on a canvas with a camera that orbits the car. It draws only when
 * the design, the size or the camera changes.
 */
import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

import type { CarSpec } from "../api/types";
import { buildCarGeometry } from "./geometry";
import { createCarScene } from "./scene";

export interface Renderer {
  render(scene: THREE.Scene, camera: THREE.Camera): void;
  setSize(width: number, height: number, updateStyle: boolean): void;
  setPixelRatio(ratio: number): void;
  dispose(): void;
}

export interface ViewerOptions {
  createRenderer?: (canvas: HTMLCanvasElement) => Renderer;
}

const webgl = (canvas: HTMLCanvasElement): Renderer =>
  new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });

export function createViewer(canvas: HTMLCanvasElement, options: ViewerOptions = {}) {
  // Throws where WebGL cannot be had; nothing else is made before it.
  const renderer = (options.createRenderer ?? webgl)(canvas);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));

  const view = createCarScene();
  const camera = new THREE.PerspectiveCamera(35, 16 / 9, 0.1, 100);
  camera.up.set(0, 0, 1);
  camera.position.set(5.1, 4.3, 2.6);
  const controls = new OrbitControls(camera, canvas);
  controls.target.set(0, 0, 0.35);
  controls.enablePan = false;
  controls.minDistance = 3;
  controls.maxDistance = 18;
  // Not under the ground.
  controls.maxPolarAngle = Math.PI / 2 - 0.02;

  const draw = () => renderer.render(view.scene, camera);
  controls.update();
  controls.addEventListener("change", draw);

  return {
    update(car: CarSpec): void {
      view.update(buildCarGeometry(car), car.livery);
      draw();
    },
    resize(width: number, height: number): void {
      if (width <= 0 || height <= 0) return;
      renderer.setSize(width, height, false);
      camera.aspect = width / height;
      camera.updateProjectionMatrix();
      draw();
    },
    dispose(): void {
      controls.removeEventListener("change", draw);
      controls.dispose();
      view.dispose();
      renderer.dispose();
    },
  };
}

export type Viewer = ReturnType<typeof createViewer>;
