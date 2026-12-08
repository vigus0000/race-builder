/** Canvas colors for the light and dark page. */

export interface Theme {
  surface: string;
  text: string;
  textSecondary: string;
  grid: string;
  track: string;
  /** The line of the design in the charts, and the ghost in charts and on the track. */
  car: string;
  ghost: string;
  /** The second and third ghost, on the map only. */
  others: [string, string];
  /** Indexed by drive_state: coast, accelerate, brake, limit (contract A.4). */
  states: [string, string, string, string];
}

export const THEMES: { light: Theme; dark: Theme } = {
  light: {
    surface: "#ffffff",
    text: "#191919",
    textSecondary: "#666666",
    grid: "#e7e7e7",
    track: "#d6d6d6",
    car: "#257de0",
    ghost: "#f47230",
    others: ["#008f8c", "#7a2f6e"],
    states: ["#7a7a7a", "#0aac23", "#dc3c3d", "#fbb315"],
  },
  dark: {
    surface: "#121212",
    text: "#efefef",
    textSecondary: "#9c9c9c",
    grid: "#303030",
    track: "#3a3a3a",
    car: "#338ced",
    ghost: "#e76624",
    others: ["#1baf7a", "#c2468f"],
    states: ["#9c9c9c", "#0aac23", "#dc3c3d", "#fbb315"],
  },
};
