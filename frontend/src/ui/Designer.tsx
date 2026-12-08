/** The car designer: module panels on the left, results on the right, and the
 * replay of a lap below them.
 */
import { useEffect, useState } from "preact/hooks";

import { createApi } from "../api/client";
import { createStore } from "../designer/store";
import { CarView } from "./CarView";
import { Panels } from "./Controls";
import { Replay } from "./Replay";
import { FailureNote, Sidebar } from "./Sidebar";
import { useStore } from "./useStore";
import "./designer.css";

export function Designer() {
  const [store] = useState(() => createStore({ api: createApi(), storage: localStorage }));
  const state = useStore(store);

  useEffect(() => {
    store.init();
    return () => store.dispose();
  }, [store]);

  if (state.status === "error") {
    return state.error && <FailureNote failure={state.error} />;
  }
  if (!state.car) return <p>設計器載入中…</p>;
  return (
    <>
      <div class="designer">
        <div class="workbench">
          <CarView car={state.car} />
          <Panels
            modules={state.modules}
            parts={state.parts}
            car={state.car}
            base={state.baseCar}
            invalid={state.quote.invalid}
            onChange={store.setValue}
          />
        </div>
        <Sidebar state={state} store={store} />
      </div>
      <Replay state={state} />
    </>
  );
}
