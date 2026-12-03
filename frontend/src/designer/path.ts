/** CarSpec fields addressed by dotted paths, as the parts catalog names them. */

/** The field a catalog key belongs to: `tires.compound=soft` is `tires.compound`. */
export function fieldPath(key: string): string {
  return key.split("=", 1)[0];
}

export function readValue(car: object, path: string): any {
  return path.split(".").reduce<any>((node, name) => node?.[name], car);
}

/** A copy of the car with one field replaced. */
export function writeValue<T extends object>(car: T, path: string, value: unknown): T {
  const copy = structuredClone(car);
  const names = path.split(".");
  const last = names.pop()!;
  readValue(copy, names.join("."))[last] = value;
  return copy;
}
