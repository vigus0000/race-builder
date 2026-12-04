/** Redraws a component whenever a store, a replay or a clock changes. */
import { useEffect, useState } from "preact/hooks";

export interface Source<T> {
  getState(): T;
  subscribe(listener: () => void): () => void;
}

export function useStore<T>(source: Source<T>): T {
  const [state, setState] = useState(source.getState);
  useEffect(() => {
    const leave = source.subscribe(() => setState(() => source.getState()));
    // It may have changed between the first render and this effect.
    setState(() => source.getState());
    return leave;
  }, [source]);
  return state;
}
