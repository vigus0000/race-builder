/** The livery editor: both colors as a swatch and a code, and the car number.
 * The pattern is an ordinary choice from the catalog.
 */
import { useEffect, useState } from "preact/hooks";

import type { CarSpec } from "../api/types";
import { readValue } from "../designer/catalog";
import { fieldLabel } from "../designer/labels";
import { readColor, readNumber } from "../render3d/livery";
import { HelpNote } from "./Help";

type Change = (path: string, raw: string) => void;

interface TypedProps {
  id: string;
  value: string;
  label?: string;
  read: (raw: string) => string | number | null;
  complaint: string;
  onAccept: (value: string) => void;
  inputMode?: "numeric" | "text";
}

/** A text box that applies only what it can read, and keeps the rest to be
 * corrected.
 */
function Typed({ id, value, label, read, complaint, onAccept, inputMode }: TypedProps) {
  const [refused, setRefused] = useState<string | null>(null);
  useEffect(() => setRefused(null), [value]);
  const commit = (event: Event) => {
    const raw = (event.target as HTMLInputElement).value;
    const accepted = read(raw);
    if (accepted === null) {
      setRefused(raw);
      return;
    }
    setRefused(null);
    // The box shows the accepted form, also when the design does not change.
    (event.target as HTMLInputElement).value = String(accepted);
    onAccept(String(accepted));
  };
  return (
    <>
      <input
        id={id}
        type="text"
        inputMode={inputMode}
        aria-label={label}
        aria-invalid={refused !== null}
        value={refused ?? value}
        onChange={commit}
      />
      {refused !== null && <small class="invalid">{complaint}</small>}
    </>
  );
}

interface FieldProps {
  path: string;
  car: CarSpec;
  invalid: boolean;
  onChange: Change;
}

export function ColorField({ path, car, invalid, onChange }: FieldProps) {
  const { label } = fieldLabel(path);
  const value = String(readValue(car, path));
  const id = `field-${path}`;
  return (
    <div class="field" data-path={path} data-invalid={invalid}>
      <label for={id}>{label}</label>
      <span class="color">
        <input
          id={id}
          type="color"
          value={value}
          onInput={(e) => onChange(path, (e.target as HTMLInputElement).value)}
        />
        <Typed
          id={`${id}-code`}
          label={`${label}色碼`}
          value={value}
          read={readColor}
          complaint="色碼要像 #1a2b3c（# 加六個十六進位字元）"
          onAccept={(color) => onChange(path, color)}
        />
      </span>
      <HelpNote path={path} />
    </div>
  );
}

export function NumberField({ path, car, invalid, onChange }: FieldProps) {
  const { label } = fieldLabel(path);
  const id = `field-${path}`;
  return (
    <div class="field" data-path={path} data-invalid={invalid}>
      <label for={id}>{label}</label>
      <Typed
        id={id}
        inputMode="numeric"
        value={String(readValue(car, path))}
        read={readNumber}
        complaint="車號要是 0 到 99 的整數"
        onAccept={(number) => onChange(path, number)}
      />
      <HelpNote path={path} />
    </div>
  );
}
