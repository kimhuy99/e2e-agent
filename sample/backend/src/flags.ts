import { config } from "./config.ts";

const ALL = ["B1", "B2", "B3", "B4", "B5"];

function loadFlags(): Set<string> {
  const raw = config.bugFlags.toLowerCase();
  if (raw === "on" || raw === "all") return new Set(ALL);
  return new Set(
    raw
      .split(",")
      .map((flag) => flag.trim().toUpperCase())
      .filter((flag) => ALL.includes(flag)),
  );
}

const enabled = loadFlags();

export const has = (id: string): boolean => enabled.has(id);
