/** The car as a Three.js scene. An update moves and repaints the meshes that are
 * there; only a changed element count adds or removes any.
 */
import * as THREE from "three";

import type { CarGeometry, Material, Part } from "./geometry";
import { bodyPaint, type Livery, numberPaint, type PaintCommand } from "./paint";
import { paint } from "./texture";

const SURFACES: Record<Material, THREE.MeshStandardMaterialParameters> = {
  body: { roughness: 0.35, metalness: 0.2 },
  primary: { roughness: 0.4, metalness: 0.2, flatShading: true },
  accent: { roughness: 0.4, metalness: 0.2, flatShading: true },
  number: { roughness: 0.6 },
  tyre: { color: "#1b1b1d", roughness: 0.9 },
  rim: { color: "#8d9096", roughness: 0.35, metalness: 0.7 },
  carbon: { color: "#2b2d31", roughness: 0.6, metalness: 0.3, flatShading: true },
};

/** A material shown with a painted picture, or with one color without a canvas. */
function painter(material: THREE.MeshStandardMaterial, width: number, height: number) {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  let texture: THREE.CanvasTexture | null = null;
  return {
    paint(commands: PaintCommand[], plain: string): void {
      if (!paint(canvas, commands)) {
        material.color.set(plain);
        return;
      }
      if (!texture) {
        texture = new THREE.CanvasTexture(canvas);
        texture.colorSpace = THREE.SRGBColorSpace;
        texture.anisotropy = 4;
        material.map = texture;
        material.color.set("#ffffff");
        material.needsUpdate = true;
      }
      texture.needsUpdate = true;
    },
    dispose: () => texture?.dispose(),
  };
}

function shapeOf(part: Part): THREE.BufferGeometry {
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(part.positions, 3));
  if (part.uvs) geometry.setAttribute("uv", new THREE.Float32BufferAttribute(part.uvs, 2));
  geometry.setIndex(part.indices);
  return geometry;
}

function refresh(geometry: THREE.BufferGeometry): void {
  geometry.computeVertexNormals();
  geometry.computeBoundingBox();
  geometry.computeBoundingSphere();
}

/** Writes the part into the mesh, keeping its buffers when the counts agree. */
function reshape(mesh: THREE.Mesh, part: Part): void {
  const geometry = mesh.geometry;
  const position = geometry.getAttribute("position");
  if (position?.array.length !== part.positions.length || geometry.index?.count !== part.indices.length) {
    geometry.dispose();
    mesh.geometry = shapeOf(part);
  } else {
    position.array.set(part.positions);
    position.needsUpdate = true;
    const uv = geometry.getAttribute("uv");
    if (uv && part.uvs) {
      uv.array.set(part.uvs);
      uv.needsUpdate = true;
    }
  }
  refresh(mesh.geometry);
}

export function createCarScene() {
  const scene = new THREE.Scene();

  const sky = new THREE.HemisphereLight("#ffffff", "#50545c", 2.2);
  sky.position.set(0, 0, 1);
  const sun = new THREE.DirectionalLight("#ffffff", 1.6);
  sun.position.set(4, 3, 6);
  const ground = new THREE.GridHelper(12, 24, "#808488", "#808488");
  // The helper lies in x-z; the car's ground is x-y.
  ground.rotation.x = Math.PI / 2;
  (ground.material as THREE.Material).transparent = true;
  (ground.material as THREE.Material).opacity = 0.35;
  scene.add(sky, sun, ground);

  const materials = Object.fromEntries(
    Object.entries(SURFACES).map(([name, parameters]) => [
      name,
      new THREE.MeshStandardMaterial({ ...parameters, side: THREE.DoubleSide }),
    ]),
  ) as Record<Material, THREE.MeshStandardMaterial>;
  const bodyPainter = painter(materials.body, 1024, 512);
  const numberPainter = painter(materials.number, 128, 128);
  const meshes = new Map<string, THREE.Mesh>();
  let painted = "";

  function repaint(livery: Livery): void {
    const key = JSON.stringify(livery);
    if (key === painted) return;
    painted = key;
    materials.primary.color.set(livery.primary_color);
    materials.accent.color.set(livery.secondary_color);
    bodyPainter.paint(bodyPaint(livery), livery.primary_color);
    numberPainter.paint(numberPaint(livery), livery.secondary_color);
  }

  function remove(name: string): void {
    const mesh = meshes.get(name)!;
    scene.remove(mesh);
    mesh.geometry.dispose();
    meshes.delete(name);
  }

  return {
    scene,
    update(geometry: CarGeometry, livery: Livery): void {
      repaint(livery);
      const wanted = new Set(geometry.parts.map((p) => p.name));
      for (const name of [...meshes.keys()]) if (!wanted.has(name)) remove(name);
      for (const part of geometry.parts) {
        let mesh = meshes.get(part.name);
        if (mesh) {
          reshape(mesh, part);
          continue;
        }
        mesh = new THREE.Mesh(shapeOf(part), materials[part.material]);
        mesh.userData.part = part.name;
        refresh(mesh.geometry);
        meshes.set(part.name, mesh);
        scene.add(mesh);
      }
    },
    dispose(): void {
      for (const name of [...meshes.keys()]) remove(name);
      Object.values(materials).forEach((material) => material.dispose());
      bodyPainter.dispose();
      numberPainter.dispose();
      ground.dispose();
      scene.clear();
    },
  };
}
