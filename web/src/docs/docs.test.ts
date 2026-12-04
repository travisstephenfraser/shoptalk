import { describe, expect, it } from "vitest";
import { STOPWORDS, citedRanges, contentWords, segments } from "./docs";
import RETRIEVE from "../../../app/retrieve.py?raw";
import type { AskResponse } from "../lib/types";

const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", { query: "?raw", import: "default", eager: true }) as Record<string, string>;
const fx = <T>(name: string): T => JSON.parse(FIXTURES[`../../../tests/fixtures/web/${name}.json`]);

const PASS = fx<AskResponse>("ask-pass");

describe("citations", () => {
  const body = PASS.sources[0].section_body;
  const cite = PASS.citations[0];
  const off = PASS.sources[0].citation_offset;

  it("citation_highlight_maps_offset", () => {
    expect(off).toBe(70);
    const r = citedRanges(body, [cite], "front-brake-pads#6", off);
    expect(r.length).toBe(1);
    expect(body.slice(r[0][0], r[0][1])).toBe(cite.cited_text);
    expect(r[0][0]).toBe(cite.start_char_index - off);
  });

  it("falls back to searching for the quoted text when the offset is off", () => {
    const r = citedRanges(body, [cite], "front-brake-pads#6", off + 9);
    expect(r.length).toBe(1);
    expect(body.slice(r[0][0], r[0][1])).toBe(cite.cited_text);
  });

  it("never highlights a wrong span: unverifiable text gives no range", () => {
    expect(citedRanges(body, [{ ...cite, cited_text: "Tighten to 99 ft-lb." }], "front-brake-pads#6", off)).toEqual([]);
    expect(citedRanges(body, [{ ...cite, cited_text: "" }], "front-brake-pads#6", off)).toEqual([]);
    // another chunk's citation is ignored
    expect(citedRanges(body, [{ ...cite, source_id: "other#1" }], "front-brake-pads#6", off)).toEqual([]);
  });

  it("overlapping and nested citations never change the passage text", () => {
    // Codex frontend review P0: four valid spans kept [52, 97] and [95, 97] and rendered
    // "7979 ft-lb" for the synthetic 79 ft-lb.
    const at = (text: string) => {
      const s = body.indexOf(text);
      expect(s).toBeGreaterThanOrEqual(0);
      return { ...cite, start_char_index: s + off, end_char_index: s + off + text.length, cited_text: text };
    };
    const sentence = "Tighten the front caliper bracket bolts to 79 ft-lb.";
    const spans = [
      at(sentence),
      at("bracket bolts"),
      at("79 ft-lb"),
      at("79 ft-lb. Tighten the front slide pin"),
      at("lb."),
    ];
    for (const order of [spans, [...spans].reverse()]) {
      const r = citedRanges(body, order, "front-brake-pads#6", off);
      expect(segments(body, r).map((x) => x.text).join("")).toBe(body);
      r.forEach((x, i) => i > 0 && expect(x[0]).toBeGreaterThanOrEqual(r[i - 1][1]));
      // The union is marked: the whole sentence and the overlap past it.
      const marked = segments(body, r).filter((x) => x.marked).map((x) => x.text).join("|");
      expect(marked).toContain(sentence);
      expect(marked).toContain("Tighten the front slide pin");
    }
  });
});

describe("content words", () => {
  it("uses exactly the backend's stopword list (app/retrieve.py)", () => {
    const block = /STOPWORDS = frozenset\(\s*"""([\s\S]*?)"""/.exec(RETRIEVE)![1];
    expect([...STOPWORDS].sort()).toEqual([...new Set(block.split(/\s+/).filter(Boolean))].sort());
  });

  it("drops question filler and keeps the part words", () => {
    expect(contentWords("how tight do the front caliper bracket bolts go")).toBe("tight front caliper bracket bolts");
    expect(contentWords("rear wheel bearing nut torque")).toBe("rear wheel bearing nut torque");
    expect(contentWords("What's the torque?")).toBe("torque");
  });
});
