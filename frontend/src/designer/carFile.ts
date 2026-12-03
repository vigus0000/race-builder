/** The car file players keep instead of logging in (docs/contract.md section 9.5). */
import type { CarSpec } from "../api/types";

const FORMAT = "racebuilder.car";
const FORMAT_VERSION = 1;
const UNNAMED = "賽車";

export interface ExportFile {
  filename: string;
  text: string;
}

export function exportCarFile(name: string, car: CarSpec): ExportFile {
  const shown = name.trim() || UNNAMED;
  const record = { format: FORMAT, format_version: FORMAT_VERSION, name: shown, car };
  return {
    filename: `${shown.replace(/[\\/:*?"<>|\u0000-\u001f]/g, "_")}.json`,
    text: JSON.stringify(record, null, 2),
  };
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Whether value has the fields and types of the template, so the page can show
 * it. Ranges, rules and the budget are for the server.
 */
function sameShape(value: unknown, template: unknown): boolean {
  if (Array.isArray(template)) {
    return (
      Array.isArray(value) &&
      value.every((item) => template.length === 0 || sameShape(item, template[0]))
    );
  }
  if (isObject(template)) {
    if (!isObject(value)) return false;
    const names = Object.keys(template);
    return (
      Object.keys(value).length === names.length &&
      names.every((name) => name in value && sameShape(value[name], template[name]))
    );
  }
  return typeof value === typeof template;
}

/** Reads a car file; throws an Error with a message for the player. */
export function parseCarFile(text: string, template: CarSpec): { name: string; car: CarSpec } {
  let record: unknown;
  try {
    record = JSON.parse(text);
  } catch {
    throw new Error("匯入失敗：這不是 JSON 檔");
  }
  if (
    !isObject(record) ||
    record.format !== FORMAT ||
    record.format_version !== FORMAT_VERSION ||
    typeof record.name !== "string" ||
    !sameShape(record.car, template)
  ) {
    throw new Error("匯入失敗：這不是這個版本的車輛設定檔");
  }
  return { name: record.name, car: record.car as CarSpec };
}
