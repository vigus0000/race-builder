/** The design in 3D. Three.js is loaded only where WebGL can be had; without it
 * the panel says so and the rest of the page works as before.
 */
import { useEffect, useRef, useState } from "preact/hooks";

import type { CarSpec } from "../api/types";
import type { Viewer } from "../render3d/viewer";
import "./carview.css";

export function CarView({ car }: { car: CarSpec }) {
  const [failed, setFailed] = useState(() => typeof WebGL2RenderingContext === "undefined");
  const stage = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const viewer = useRef<Viewer | null>(null);
  const latest = useRef(car);
  latest.current = car;

  useEffect(() => {
    if (failed) return;
    let gone = false;
    let observer: ResizeObserver | null = null;
    import("../render3d/viewer")
      .then(({ createViewer }) => {
        if (gone || !canvas.current || !stage.current) return;
        const made = createViewer(canvas.current);
        const element = stage.current;
        const fit = () => made.resize(element.clientWidth, element.clientHeight);
        viewer.current = made;
        made.update(latest.current);
        fit();
        observer = new ResizeObserver(fit);
        observer.observe(element);
      })
      .catch(() => {
        if (!gone) setFailed(true);
      });
    return () => {
      gone = true;
      observer?.disconnect();
      viewer.current?.dispose();
      viewer.current = null;
    };
  }, [failed]);

  useEffect(() => viewer.current?.update(car), [car]);

  return (
    <section class="panel carview">
      <h2>3D 車體</h2>
      {failed ? (
        <p>這個瀏覽器無法顯示 3D（需要 WebGL）。其他功能不受影響。</p>
      ) : (
        <>
          <div class="carview-stage" ref={stage}>
            <canvas ref={canvas} aria-label="3D 車體預覽" />
          </div>
          <p class="carview-note">拖曳旋轉，滾輪縮放。部分造型只供外觀，不影響模擬。</p>
        </>
      )}
    </section>
  );
}
