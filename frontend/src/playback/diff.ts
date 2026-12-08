/** Which settings differ between two designs. Paint does not count. */
import type { CarSpec } from "../api/types";
import { FIELD_LABELS } from "../designer/labels";
import { readValue } from "../designer/path";
import { describeValue } from "../designer/units";

export interface Difference {
  path: string;
  label: string;
  from: string;
  to: string;
}

export function specDiff(from: CarSpec, to: CarSpec): Difference[] {
  return Object.entries(FIELD_LABELS)
    .filter(([path]) => !path.startsWith("livery."))
    .filter(([path]) => readValue(from, path) !== readValue(to, path))
    .map(([path, { label }]) => ({
      path,
      label,
      from: describeValue(path, readValue(from, path)),
      to: describeValue(path, readValue(to, path)),
    }));
}
