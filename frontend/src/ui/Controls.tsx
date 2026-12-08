/** One panel per module, one control per field of the parts catalog. The module
 * tabs show one panel at a time; the others stay on the page, hidden.
 */
import { useState } from "preact/hooks";

import type { CarSpec, Part } from "../api/types";
import { fieldCost } from "../designer/budget";
import { type Field, type Module, readValue } from "../designer/catalog";
import { fieldLabel, OPTION_LABELS } from "../designer/labels";
import { describeValue, shownUnit, shownValue, storedValue, tidy } from "../designer/units";
import { HelpNote } from "./Help";
import { ColorField, NumberField } from "./Livery";

type Change = (path: string, raw: string) => void;

interface ControlProps {
  field: Field;
  car: CarSpec;
  base: CarSpec | null;
  cost: number;
  invalid: boolean;
  onChange: Change;
}

type Range = Extract<Field, { kind: "range" }>;

/** The slider with a step down and up beside it. Its value stays in SI. */
function Slider({ field, car, onChange, id }: ControlProps & { field: Range; id: string }) {
  const { path, min, max } = field;
  const { label, step = (max - min) / 200 } = fieldLabel(path);
  const value = Number(readValue(car, path));
  const move = (by: number) =>
    onChange(path, String(Math.min(max, Math.max(min, tidy(value + by)))));
  return (
    <span class="range">
      <button type="button" aria-label={`${label} 減少`} disabled={value <= min} onClick={() => move(-step)}>
        −
      </button>
      <input
        id={id}
        type="range"
        min={min}
        max={max}
        step={step}
        value={String(value)}
        onInput={(e) => onChange(path, (e.target as HTMLInputElement).value)}
      />
      <button type="button" aria-label={`${label} 增加`} disabled={value >= max} onClick={() => move(step)}>
        ＋
      </button>
    </span>
  );
}

function Control(props: ControlProps) {
  const { field, car, base, cost, invalid, onChange } = props;
  const { path } = field;
  const { label } = fieldLabel(path);
  const id = `field-${path}`;
  const value = readValue(car, path);
  const before = base ? readValue(base, path) : value;
  const changed = before !== value;
  const unit = shownUnit(path);

  return (
    <div class="field" data-path={path} data-invalid={invalid} data-changed={changed}>
      <div class="field-head">
        <label for={id}>{label}</label>
        {field.kind === "range" && (
          <span class="value">
            <input
              type="number"
              aria-label={`${label} 數值`}
              min={Number(shownValue(path, field.min))}
              max={Number(shownValue(path, field.max))}
              step="any"
              value={shownValue(path, Number(value))}
              onChange={(e) =>
                onChange(path, storedValue(path, (e.target as HTMLInputElement).value))
              }
            />
            <span class="unit">{unit}</span>
          </span>
        )}
      </div>
      {field.kind === "options" && (
        <select
          id={id}
          value={String(value)}
          onChange={(e) => onChange(path, (e.target as HTMLSelectElement).value)}
        >
          {field.options.map((option) => (
            <option key={option.value} value={option.value}>
              {OPTION_LABELS[option.value] ?? option.value}（{option.cost}）
            </option>
          ))}
          {!field.options.some((option) => option.value === String(value)) && (
            <option value={String(value)}>{String(value)}（目錄沒有）</option>
          )}
        </select>
      )}
      {field.kind === "range" && <Slider {...props} field={field} id={id} />}
      {field.kind === "free" && (
        <input
          id={id}
          type="color"
          value={String(value)}
          onInput={(e) => onChange(path, (e.target as HTMLInputElement).value)}
        />
      )}
      <div class="field-foot">
        {cost > 0 && <small>花費 {Number(cost.toFixed(1))}</small>}
        {changed && (
          <small class="baseline">
            基準 {describeValue(path, before)}
            <button
              type="button"
              aria-label={`${label} 還原基準`}
              onClick={() => onChange(path, String(before))}
            >
              還原
            </button>
          </small>
        )}
      </div>
      {invalid && <small class="invalid">超出零件目錄，不能存檔</small>}
      <HelpNote path={path} />
    </div>
  );
}

interface PanelsProps {
  modules: Module[];
  parts: Part[];
  car: CarSpec;
  base: CarSpec | null;
  invalid: string[];
  onChange: Change;
}

/** The livery fields that have an editor of their own (ui/Livery). */
const COLORS = ["livery.primary_color", "livery.secondary_color"];
const NUMBER = "livery.number";

export function Panels({ modules, parts, car, base, invalid, onChange }: PanelsProps) {
  const [chosen, setChosen] = useState(modules[0]?.id);
  const shared = (path: string) => ({
    key: path,
    car,
    invalid: invalid.includes(path),
    onChange,
  });
  const controls = (fields: Field[]) =>
    fields.map((field) => (
      <Control
        {...shared(field.path)}
        field={field}
        base={base}
        cost={fieldCost(parts, car, field.path)}
      />
    ));
  const differs = (field: Field) =>
    base !== null && readValue(base, field.path) !== readValue(car, field.path);

  return (
    <div class="parts">
      <nav class="tabs" aria-label="零件分類">
        {modules.map((module) => (
          <button
            type="button"
            key={module.id}
            aria-pressed={module.id === chosen}
            data-changed={module.fields.some(differs)}
            data-invalid={module.fields.some((f) => invalid.includes(f.path))}
            onClick={() => setChosen(module.id)}
          >
            {module.title}
          </button>
        ))}
      </nav>
      {modules.map((module) => (
        <section class={`panel module${module.id === chosen ? " active" : ""}`} key={module.id}>
          <h2>{module.title}</h2>
          <div class="fields">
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
          </div>
        </section>
      ))}
    </div>
  );
}
