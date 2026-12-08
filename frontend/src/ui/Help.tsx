/** The explanation of one setting, closed until the player opens it. */
import { HELP } from "../designer/help";

export function HelpNote({ path }: { path: string }) {
  const help = HELP[path];
  if (!help) return null;
  const lines: [string, string | undefined][] = [
    ["調高", help.up],
    ["調低", help.down],
    ["選擇", help.choices],
    ["注意", help.note],
  ];
  return (
    <details class="help">
      <summary>說明</summary>
      <p>{help.what}</p>
      <p class="effect" data-effect={help.effect}>
        對圈速的影響：<strong>{help.effect}</strong>
      </p>
      <dl>
        {lines.map(
          ([name, text]) =>
            text && (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{text}</dd>
              </div>
            ),
        )}
      </dl>
    </details>
  );
}
