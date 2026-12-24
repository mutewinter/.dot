// Opens a clicked Instrument link in the app. An instrument.work/open link is
// rewritten to the app link its page would hand over, following
// apps/web/src/app/open/open-link.ts in the instrument repo; a link it can't
// read opens in the browser as usual.
// `node open-link.mjs <url>` prints the app link instead of opening it.
import { spawn, spawnSync } from "node:child_process";
import { appendFileSync, mkdirSync, readFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";

const PROTOCOL = "instrument";
// tryinstrument.com is the site's older domain, which redirects to instrument.work.
const WEB_OPEN = /^https:\/\/(?:www\.)?(?:instrument\.work|tryinstrument\.com)\/open#/i;
const APP_ADDRESS = /^(?:app|screen|settings|skill)\/[\w.:-]+$/;
// The app opens no chat from a link with more words than this.
const NEW_CHAT_WORDS_MAX = 2000;
const RELEASE_VERSION = /^\d+\.\d+\.\d+(?:-[0-9A-Za-z.]+)?$/;
// A published page's host label: its id, after the words of its title if any.
const PAGE_LABEL = /^(?=.{12,63}$)(?:[a-z0-9][a-z0-9-]*-)?([a-z2-7]{12})$/;
const PAGE_TOKEN = /^[a-z2-7]{16}$/;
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

/** The link that opens a new chat with the words of a `new?text=…` query typed and not sent. */
function newChatLink(query) {
  const text = query.split("&").find((pair) => pair.startsWith("text="));
  const words = text && decodeFormValue(text.slice("text=".length))?.trim();
  if (!words || words.length > NEW_CHAT_WORDS_MAX) return undefined;
  return `${PROTOCOL}://new?text=${encodeURIComponent(words)}`;
}

/** The app link an instrument.work/open fragment names, or undefined. */
export function appLinkForFragment(fragment) {
  if (fragment.startsWith("new?")) return newChatLink(fragment.slice("new?".length));
  if (fragment === "update") return `${PROTOCOL}://update`;
  if (fragment.startsWith("update=")) {
    const version = fragment.slice("update=".length);
    return RELEASE_VERSION.test(version) ? `${PROTOCOL}://update?version=${version}` : undefined;
  }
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
    // The app fetches the page from its id's host, so the title's words are left off.
    const id = PAGE_LABEL.exec(pages[0])?.[1];
    return id && PAGE_TOKEN.test(token ?? "") ? `${PROTOCOL}://page/${id}/${token}` : undefined;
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

// Herdr runs this on the machine that owns the pane, even when the click came
// from a client attached over SSH, and doesn't say which client clicked. A
// click at this Mac resets its keyboard and mouse idle time, so an idle Mac
// means the click came from elsewhere: the link opens on the SSH host named in
// `remote-host` in the plugin's config directory, when that file exists.
const IDLE_SECONDS = 3;

function idleSeconds() {
  const out = spawnSync("ioreg", ["-c", "IOHIDSystem", "-d", "4"], { encoding: "utf8" }).stdout ?? "";
  const match = /"HIDIdleTime" = (\d+)/.exec(out);
  return match ? Number(match[1]) / 1e9 : 0;
}

function remoteHost() {
  const dir = process.env.HERDR_PLUGIN_CONFIG_DIR;
  if (!dir) return undefined;
  try {
    return readFileSync(join(dir, "remote-host"), "utf8").trim() || undefined;
  } catch {
    return undefined;
  }
}

const shellQuote = (value) => `'${value.replaceAll("'", `'\\''`)}'`;

function open(target, host) {
  const command = host
    ? ["ssh", ["-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host, `/usr/bin/open ${shellQuote(target)}`]]
    : ["open", [target]];
  return spawnSync(...command).status === 0;
}

// The agent-tabs plugin marks a chat whose links have not been opened, so it reads
// each click here (../agent-tabs/artifacts.py) and runs again to clear the mark.
function recordOpened(url) {
  try {
    const opened = join(homedir(), ".local/state/agent-tabs/opened");
    mkdirSync(dirname(opened), { recursive: true });
    appendFileSync(opened, `${Date.now()} ${url}\n`);
    spawn(join(import.meta.dirname, "../agent-tabs/name-tabs.py"), { detached: true, stdio: "ignore" })
      .on("error", () => {})
      .unref();
  } catch {
    // The link opens either way.
  }
}

const printOnly = process.argv[2];
const url = printOnly ?? process.env.HERDR_PLUGIN_CLICKED_URL ?? "";
const link = appLinkFor(url);
if (printOnly !== undefined) {
  console.log(link ?? "(opens in the browser)");
} else if (url) {
  const host = idleSeconds() > IDLE_SECONDS ? remoteHost() : undefined;
  const target = link ?? url;
  if (!(host && open(target, host)) && !open(target)) open(url);
  recordOpened(url);
}
