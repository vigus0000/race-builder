/** One panel per module, one control per field of the parts catalog. */
import type { CarSpec } from "../api/types";
import { type Field, type Module, readValue } from "../designer/catalog";
import { fieldLabel, OPTION_LABELS } from "../designer/labels";
import { ColorField, NumberField } from "./Livery";

type Change = (path: string, raw: string) => void;

interface ControlProps {
  field: Field;
  car: CarSpec;
  invalid: boolean;
  onChange: Change;
}

function Control({ field, car, invalid, onChange }: ControlProps) {
  const { path } = field;
  const { label, unit, step } = fieldLabel(path);
  const id = `field-${path}`;
  const value = String(readValue(car, path));
  const read = (event: Event) => onChange(path, (event.target as HTMLInputElement).value);

  return (
    <div class="field" data-path={path} data-invalid={invalid}>
      <label for={id}>
        {label}
        {unit ? `（${unit}）` : ""}
        {field.kind === "range" && field.cost > 0 && <small>　滿值花費 {field.cost}</small>}
      </label>
      {field.kind === "options" && (
        <select id={id} value={value} onChange={read}>
          {field.options.map((option) => (
            <option key={option.value} value={option.value}>
              {OPTION_LABELS[option.value] ?? option.value}（{option.cost}）
            </option>
          ))}
          {!field.options.some((option) => option.value === value) && (
            <option value={value}>{value}（目錄沒有）</option>
          )}
        </select>
      )}
      {field.kind === "range" && (
        <span class="range">
          <input
            id={id}
            type="range"
            min={field.min}
            max={field.max}
            step={step ?? (field.max - field.min) / 200}
            value={value}
            onInput={read}
          />
          <input
            type="number"
            aria-label={`${label} 數值`}
            min={field.min}
            max={field.max}
            step="any"
            value={value}
            onChange={read}
          />
        </span>
      )}
      {field.kind === "free" && <input id={id} type="color" value={value} onInput={read} />}
      {invalid && <small class="invalid">超出零件目錄，不能存檔</small>}
    </div>
  );
}

interface PanelsProps {
  modules: Module[];
  car: CarSpec;
  invalid: string[];
  onChange: Change;
}

/** The livery fields that have an editor of their own (ui/Livery). */
const COLORS = ["livery.primary_color", "livery.secondary_color"];
const NUMBER = "livery.number";

export function Panels({ modules, car, invalid, onChange }: PanelsProps) {
  const shared = (path: string) => ({
    key: path,
    car,
    invalid: invalid.includes(path),
    onChange,
  });
  const controls = (fields: Field[]) =>
    fields.map((field) => <Control {...shared(field.path)} field={field} />);
  return (
    <div class="panels">
      {modules.map((module) => (
        <section class="panel" key={module.id}>
          <h2>{module.title}</h2>
          {module.id === "livery" ? (
            <>
              {COLORS.map((path) => (
                <ColorField {...shared(path)} path={path} />
              ))}
              {controls(module.fields.filter((f) => ![...COLORS, NUMBER].includes(f.path)))}
              <NumberField {...shared(NUMBER)} path={NUMBER} />
            </>
          ) : (
            controls(module.fields)
          )}
        </section>
      ))}
    </div>
  );
}
