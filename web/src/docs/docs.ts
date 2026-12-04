// Pure rules behind the Docs screens: system tiles, section labels, citation mapping, search words.

import type { Session } from "../lib/session";
import type { Citation, DocSummary, SourceType } from "../lib/types";

export const SHOP_SAFETY = "Shop safety";
export const ALL_VEHICLES = "all vehicles";
export const SYNTHETIC_CONTACTS = "Synthetic contacts";
export const SYNTHETIC_BANNER = "Synthetic test document with invented values";

/** Where the Docs tab is. The shell owns it so Ask can open a passage or a search directly. */
export type DocsView =
  | { kind: "home" }
  | { kind: "system"; system: string }
  | { kind: "outline"; doc: string }
  | { kind: "passage"; doc: string; chunk: string; highlight?: Highlight }
  | { kind: "contacts" }
  | { kind: "search"; q: string; vehicle: string | null };

/** The citations of one Ask answer, with the offset that maps them into the section body. */
export interface Highlight {
  offset: number;
  citations: Citation[];
}

export const isAll = (vehicle: string | null | undefined) => (vehicle ?? "").toLowerCase() === ALL_VEHICLES;
const same = (a: string | null | undefined, b: string | null | undefined) => (a ?? "").toLowerCase() === (b ?? "").toLowerCase();

/** Labels shown for a section type. "Explainer" is called Background: the why, never an instruction. */
export const TYPE_LABEL: Record<SourceType, string> = { task: "Overview", step: "Step", hazard: "Hazard", train: "Background" };
export const typeClass = (t: SourceType) => (t === "hazard" ? "is-hazard" : t === "train" ? "is-background" : "");

/** A document is shown for a vehicle when it is for that vehicle or for every vehicle; no vehicle shows all. */
export function docFits(d: Pick<DocSummary, "vehicle">, vehicle: string | null): boolean {
  return vehicle === null || isAll(d.vehicle) || same(d.vehicle, vehicle);
}

const SYSTEM_ORDER = ["Brakes", "Fluids & filters", "Electrical"];

export interface SystemTile {
  system: string;
  count: number;
  safety: boolean;
}

/** One tile per system in the documents, Shop safety last and always present (it covers every vehicle). */
export function systemTiles(docs: DocSummary[], vehicle: string | null): SystemTile[] {
  const fit = docs.filter((d) => docFits(d, vehicle));
  const rank = (s: string) => (SYSTEM_ORDER.includes(s) ? SYSTEM_ORDER.indexOf(s) : SYSTEM_ORDER.length);
  const names = [...new Set(fit.map((d) => d.system))]
    .filter((s) => s !== SHOP_SAFETY)
    .sort((a, b) => rank(a) - rank(b) || a.localeCompare(b));
  return [
    ...names.map((system) => ({ system, count: fit.filter((d) => d.system === system).length, safety: false })),
    { system: SHOP_SAFETY, count: fit.filter((d) => d.system === SHOP_SAFETY).length, safety: true },
  ];
}

export const plural = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
export const docCounts = (d: DocSummary) => `${plural(d.steps, "step")}, ${plural(d.hazards, "hazard")}`;

/** The vehicle a hand-off from this document uses: its own, or the current one for an all-vehicles document. */
export function handoffVehicle(docVehicle: string, current: string | null): string | null {
  return isAll(docVehicle) ? current : docVehicle;
}

/** "Ask about this": the document's vehicle (the current one for an all-vehicles document) and job. */
export function askAbout(session: Session, d: { doc: string; vehicle: string }) {
  session.setVehicle(handoffVehicle(d.vehicle, session.get().vehicle));
  session.setJob(d.doc, d.vehicle);
}

// --- citations -----------------------------------------------------------------------------

/** Where a citation falls in `body` as [start, end), or null. The offsets map through `offset`
 * (Claude's offsets index the source text, whose header precedes the body); the span is used only
 * when it reads exactly as the quoted text, otherwise the quoted text is looked up in the body. A
 * span that cannot be verified is never highlighted. */
export function locate(body: string, c: Pick<Citation, "start_char_index" | "end_char_index" | "cited_text">, offset: number): [number, number] | null {
  const quote = c.cited_text;
  if (!quote) return null;
  const start = c.start_char_index - offset;
  const end = c.end_char_index - offset;
  if (start >= 0 && end <= body.length && end > start && body.slice(start, end) === quote) return [start, end];
  const at = body.indexOf(quote);
  return at >= 0 ? [at, at + quote.length] : null;
}

/** The verified ranges for one chunk's citations, merged into disjoint ranges in order.
 * Overlapping or touching spans become their union, so rendering the segments always reproduces
 * the body exactly (a dropped-then-kept nested span once turned "79 ft-lb" into "7979 ft-lb"). */
export function citedRanges(body: string, citations: Citation[], chunkId: string, offset: number): [number, number][] {
  const found: [number, number][] = [];
  for (const c of citations) {
    if (c.source_id !== chunkId) continue;
    const r = locate(body, c, offset);
    if (r) found.push(r);
  }
  found.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const out: [number, number][] = [];
  for (const [s, e] of found) {
    const last = out[out.length - 1];
    if (last && s <= last[1]) last[1] = Math.max(last[1], e);
    else out.push([s, e]);
  }
  return out;
}

export interface Segment {
  text: string;
  marked: boolean;
}
export function segments(body: string, ranges: [number, number][]): Segment[] {
  const out: Segment[] = [];
  let at = 0;
  for (const [rs, e] of ranges) {
    // Never emit text twice, whatever ranges arrive: a range is clipped to what is left.
    const s = Math.max(rs, at);
    if (e <= s) continue;
    if (s > at) out.push({ text: body.slice(at, s), marked: false });
    out.push({ text: body.slice(s, e), marked: true });
    at = e;
  }
  if (at < body.length) out.push({ text: body.slice(at), marked: false });
  return out;
}

// --- search --------------------------------------------------------------------------------

/** The backend's stopwords, word for word (app/retrieve.py STOPWORDS; a test compares the two). */
export const STOPWORDS = new Set(
  (`a an the this that these those it its i me my we us our you your he she his her they them their
    is are was were be been am do does did done can could should would will shall may might must have has had
    what which who whom whose when where why how to of on in at for from with by as about into than then there here
    and or but if so not no yes just go going gonna s t d m re ll ve`).split(/\s+/),
);

/** The question's content words: filler dropped, the order and spelling of the rest kept. */
export function contentWords(question: string): string {
  const words = question.toLowerCase().replace(/[’']s\b/g, "").split(/[^a-z0-9.-]+/).map((w) => w.replace(/^[.-]+|[.-]+$/g, "")).filter((w) => w && !STOPWORDS.has(w));
  return words.join(" ");
}
