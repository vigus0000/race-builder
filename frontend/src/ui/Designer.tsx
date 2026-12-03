/** The car designer: module panels on the left, results on the right. */
import { useEffect, useState } from "preact/hooks";

import { createApi } from "../api/client";
import { createStore, type Store } from "../designer/store";
import { Panels } from "./Controls";
import { FailureNote, Sidebar } from "./Sidebar";
import "./designer.css";

function useStore(store: Store) {
  const [state, setState] = useState(store.getState);
  useEffect(() => {
    const leave = store.subscribe(() => setState(store.getState()));
    // It may have changed between the first render and this effect.
    setState(store.getState());
    return leave;
  }, [store]);
  return state;
}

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
    <div class="designer">
      <Panels
        modules={state.modules}
        car={state.car}
        invalid={state.quote.invalid}
        onChange={store.setValue}
      />
      <Sidebar state={state} store={store} />
    </div>
  );
}
