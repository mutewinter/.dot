// Opens a clicked Instrument link in the app. An instrument.work/open link is
// rewritten to the app link its page would hand over, following
// apps/web/src/app/open/open-link.ts in the instrument repo; a link it can't
// read opens in the browser as usual.
// `node open-link.mjs <url>` prints the app link instead of opening it.
import { spawnSync } from "node:child_process";

const PROTOCOL = "instrument";
const WEB_OPEN = /^https:\/\/(?:www\.)?instrument\.work\/open#/i;
const APP_ADDRESS = /^(?:app|screen|settings|skill)\/[\w.:-]+$/;
const TAB_VALUE = /^(?:\/|~(?:\/|$)|https?:\/\/|instrument:\/\/)/i;
// A path from the home folder: `~` alone or followed by `/`. `~user` is not one.
const FROM_HOME = /^~(?:\/|$)/;
const isPath = (value) => value.startsWith("/") || FROM_HOME.test(value);

function decodeFormValue(value) {
  try {
    return decodeURIComponent(value.replaceAll("+", " "));
  } catch {
    return undefined;
  }
}

function decodeSegments(path) {
  try {
    return path.split("/").map(decodeURIComponent).join("/");
  } catch {
    return undefined;
  }
}

// A path from home takes the slash an absolute one starts with: `file/~/…`.
const encodePath = (path) =>
  (FROM_HOME.test(path) ? `/${path}` : path).split("/").map(encodeURIComponent).join("/");

/** The app link an instrument.work/open fragment names, or undefined. */
export function appLinkForFragment(fragment) {
  if (APP_ADDRESS.test(fragment)) return `${PROTOCOL}://${fragment}`;
  if (isPath(fragment)) {
    const path = decodeSegments(fragment);
    return path === undefined ? undefined : `${PROTOCOL}://file${encodePath(path)}`;
  }
  const tabs = [];
  const pages = [];
  const place = {};
  let token;
  for (const pair of fragment.split("&")) {
    const separator = pair.indexOf("=");
    if (separator <= 0) continue;
    const key = pair.slice(0, separator);
    const value = decodeFormValue(pair.slice(separator + 1));
    if (value === undefined) continue;
    if (key === "f" || key === "left" || key === "right") {
      const side = key === "f" ? "path" : key;
      if (TAB_VALUE.test(value) && !tabs.some((tab) => tab.side === side && tab.value === value)) {
        tabs.push({ side, value });
      }
    } else if (key === "page") {
      pages.push(value);
    } else if (key === "token") {
      token = value;
    } else if (key === "group" || key === "project" || key === "cwd") {
      const trimmed = value.trim();
      if (trimmed) place[key] = trimmed;
    }
  }
  if (pages.length === 1 && tabs.length === 0) {
    return `${PROTOCOL}://page/${pages[0]}${token ? `/${token}` : ""}`;
  }
  if (pages.length > 0 || tabs.length === 0) return undefined;
  const [only] = tabs;
  if (tabs.length === 1 && only.side === "path" && isPath(only.value) && Object.keys(place).length === 0) {
    return `${PROTOCOL}://file${encodePath(only.value)}`;
  }
  const query = [
    ...tabs.map(({ side, value }) => `${side}=${encodeURIComponent(value)}`),
    ...["group", "project", "cwd"]
      .filter((key) => place[key] !== undefined)
      .map((key) => `${key}=${encodeURIComponent(place[key])}`),
  ].join("&");
  return `${PROTOCOL}://files?${query}`;
}

export function appLinkFor(url) {
  if (url.toLowerCase().startsWith(`${PROTOCOL}://`)) return url;
  const match = WEB_OPEN.exec(url);
  return match ? appLinkForFragment(url.slice(match[0].length)) : undefined;
}

const printOnly = process.argv[2];
const url = printOnly ?? process.env.HERDR_PLUGIN_CLICKED_URL ?? "";
const link = appLinkFor(url);
if (printOnly !== undefined) {
  console.log(link ?? "(opens in the browser)");
} else if (url) {
  const opened = link !== undefined && spawnSync("open", [link]).status === 0;
  if (!opened) spawnSync("open", [url]);
}
