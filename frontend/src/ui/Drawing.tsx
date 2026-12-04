/** A canvas that shows a list of drawing commands. */
import type { JSX } from "preact";
import { useEffect, useLayoutEffect, useRef, useState } from "preact/hooks";

import type { Command } from "../playback/commands";
import { render } from "../playback/render";
import { type Theme, THEMES } from "../playback/theme";

const DARK = "(prefers-color-scheme: dark)";

export function useTheme(): Theme {
  const media = typeof matchMedia === "function" ? matchMedia(DARK) : null;
  const [dark, setDark] = useState(media?.matches ?? false);
  useEffect(() => {
    if (!media) return;
    const changed = () => setDark(media.matches);
    media.addEventListener("change", changed);
    return () => media.removeEventListener("change", changed);
  }, []);
  return dark ? THEMES.dark : THEMES.light;
}

/** The width an element has on the page; the fallback where there is no layout. */
export function useWidth(fallback: number) {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(fallback);
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element) return;
    const measure = () => setWidth(element.clientWidth || fallback);
    measure();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(measure);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

type Props = Omit<JSX.IntrinsicElements["canvas"], "width" | "height" | "label"> & {
  label: string;
  width: number;
  height: number;
  commands: Command[];
};

export function Drawing({ label, width, height, commands, ...rest }: Props) {
  const ref = useRef<HTMLCanvasElement>(null);
  useLayoutEffect(() => {
    if (ref.current) render(ref.current, commands, width, height, window.devicePixelRatio || 1);
  });
  return (
    <canvas
      {...rest}
      ref={ref}
      role="img"
      aria-label={label}
      style={{ width: "100%", height: `${height}px` }}
    />
  );
}
