import { describe, expect, it, vi } from "vitest";
import { ApiError, createApi } from "./api";
import type { AskResponse, Thread, WebErrorResponse } from "./types";

// The backend's own response fixtures (tests/fixtures/web), read as raw text.
const FIXTURES = import.meta.glob("../../../tests/fixtures/web/*.json", {
  query: "?raw",
  import: "default",
  eager: true,
}) as Record<string, string>;
const fx = <T = unknown>(name: string): T => {
  const raw = FIXTURES[`../../../tests/fixtures/web/${name}.json`];
  if (raw === undefined) throw new Error(`no fixture ${name}`);
  return JSON.parse(raw);
};

const TOKEN = "a".repeat(64);
const doc = () => {
  const d = document.implementation.createHTMLDocument("t");
  const m = d.createElement("meta");
  m.setAttribute("name", "shoptalk-token");
  m.setAttribute("content", TOKEN);
  d.head.appendChild(m);
  return d;
};
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

function setup(body: unknown = {}, status = 200) {
  const fetchImpl = vi.fn(async (_u: RequestInfo | URL, _i?: RequestInit) => json(body, status));
  return { api: createApi(fetchImpl as unknown as typeof fetch, doc()), fetchImpl };
}
const call = (f: ReturnType<typeof vi.fn>, i = 0) => {
  const [url, init] = f.mock.calls[i] as [string, RequestInit];
  return { url, init, headers: new Headers(init.headers) };
};

// Top-level keys of each fixture must be exactly the keys types.ts declares for that model.
const KEYS: Record<string, string[]> = {
  health: ["protocol_version", "index_ready", "providers", "voice", "operations"],
  mode: ["mode"],
  vehicles: ["vehicles"],
  contacts: ["contacts", "synthetic"],
  vocabulary: ["parts"],
  script: ["questions", "board_questions", "board_replies"],
  transcribe: ["request_id", "heard", "no_speech", "timings_ms"],
  cancel: ["request_id", "cancelled"],
  docs: ["documents"],
  doc: ["doc", "title", "vehicle", "system", "synthetic", "sections", "notes"],
  search: ["results", "related", "nothing_matched", "searched_for"],
  signin: ["id", "name", "role", "bay"],
  post: ["id", "kind", "author", "question", "severity", "severity_classified", "vehicle", "job",
    "system", "created_at", "answer_count", "latest_answer_at", "latest_reply_at", "approved", "status"],
  posts: ["posts"],
  answer: ["id", "post_id", "author", "text", "votes", "approved", "created_at", "edited_by", "edited_at"],
  vote: ["answer_id", "votes"],
  approve: ["post_id", "answer_id", "approver", "approved_at"],
  roster: ["roster"],
  note: ["note_id", "post_id", "answer_id", "target_doc", "text", "author", "approver", "publisher", "published_at", "edited_by", "simulated"],
  "note-removed": ["note_id", "removed"],
  reject: ["post_id", "answer_id", "rejected_at"],
  activity: ["entries"],
  undo: ["id", "kind", "created_at", "post_id", "answer_id", "note_id", "doc", "question", "status", "text",
    "edited", "undone", "undo_of", "undoable", "blocked"],
  "doc-history": ["doc", "versions"],
  restore: ["id", "doc", "created_at", "actor", "change", "restored_from", "notes"],
  error: ["error"],
};

describe("fixtures match types.ts", () => {
  for (const [name, keys] of Object.entries(KEYS)) {
    it(name, () => {
      expect(Object.keys(fx<object>(name)).sort()).toEqual([...keys].sort());
    });
  }
  it("ask responses carry the AskResponse keys", () => {
    const keys = ["request_id", "heard", "type", "verdict", "answer", "warnings", "sources", "citations",
      "timings_ms", "usage", "cancelled", "error", "severity", "vehicle", "job", "candidates", "board", "debug"];
    for (const n of ["ask-pass", "ask-candidates", "ask-none-board"]) {
      expect(Object.keys(fx<object>(n)).sort()).toEqual([...keys].sort());
    }
  });
  it("posts and a tip carry the post keys", () => {
    for (const p of fx<{ posts: object[] }>("posts").posts) {
      expect(Object.keys(p).sort()).toEqual([...KEYS.post].sort());
    }
    expect(Object.keys(fx<object>("tip")).sort()).toEqual([...KEYS.post].sort());
    expect(fx<{ kind: string }>("tip").kind).toBe("tip");
  });
  it("activity entries and doc versions carry their keys", () => {
    for (const e of fx<{ entries: object[] }>("activity").entries) {
      expect(Object.keys(e).sort()).toEqual([...KEYS.undo].sort());
    }
    for (const v of fx<{ versions: { notes: object[] }[] }>("doc-history").versions) {
      expect(Object.keys(v).sort()).toEqual([...KEYS.restore].sort());
      for (const n of v.notes) expect(Object.keys(n).sort()).toEqual([...KEYS.note].sort());
    }
  });
  it("thread is a post plus answers, approval and its notes", () => {
    const t = fx<Thread>("thread");
    expect(Object.keys(t).sort()).toEqual([...KEYS.post, "answers", "approval", "notes"].sort());
    expect(Object.keys(t.notes[0]).sort()).toEqual([...KEYS.note].sort());
  });
});

describe("headers", () => {
  it("every call sends Authorization and X-ShopTalk", async () => {
    const { api, fetchImpl } = setup(fx("health"));
    await api.health();
    const { url, headers } = call(fetchImpl);
    expect(url).toBe("/api/health");
    expect(headers.get("Authorization")).toBe(`Bearer ${TOKEN}`);
    expect(headers.get("X-ShopTalk")).toBe("1");
    expect(headers.get("X-Employee-Id")).toBeNull();
  });

  it("sends X-Employee-Id once the person is set, and only then; a lookup alone sets nothing", async () => {
    const { api, fetchImpl } = setup(fx("signin"));
    const emp = await api.signin("u1");
    expect(call(fetchImpl).headers.get("X-Employee-Id")).toBeNull();
    expect(JSON.parse(String(call(fetchImpl).init.body))).toEqual({ id: "u1" });
    expect(emp.id).toBe(fx<{ id: string }>("signin").id);
    fetchImpl.mockImplementation(async () => json(fx("posts")));
    await api.posts();
    expect(call(fetchImpl, 1).headers.get("X-Employee-Id")).toBeNull();
    api.setEmployee(emp.id);
    await api.posts();
    expect(call(fetchImpl, 2).headers.get("X-Employee-Id")).toBe(emp.id);
    api.signout();
    await api.posts();
    expect(call(fetchImpl, 3).headers.get("X-Employee-Id")).toBeNull();
  });

  it("a late lookup never changes who the next write is sent as", async () => {
    // signin(A) is still pending when the person switches and B signs in; A then resolves.
    const pending: ((r: Response) => void)[] = [];
    const fetchImpl = vi.fn((_u: RequestInfo | URL, init?: RequestInit) => {
      const who = init?.body ? (JSON.parse(String(init.body)) as { id?: string }).id : undefined;
      if (who === "A") return new Promise<Response>((r) => pending.push(r));
      if (who === "B") return Promise.resolve(json({ id: "B", name: "B", role: "lead", bay: "Bay 1" }));
      return Promise.resolve(json(fx("post")));
    });
    const api = createApi(fetchImpl as unknown as typeof fetch, doc());
    const a = api.signin("A");
    api.signout();
    const b = await api.signin("B");
    api.setEmployee(b.id);
    pending[0](json({ id: "A", name: "A", role: "technician", bay: "Bay 3" }));
    expect((await a).id).toBe("A");
    await api.createPost({ question: "q", idempotency_key: "k" });
    const last = fetchImpl.mock.calls.length - 1;
    expect(call(fetchImpl, last).url).toBe("/api/board/posts");
    expect(call(fetchImpl, last).headers.get("X-Employee-Id")).toBe("B");
  });

  it("JSON posts set content-type", async () => {
    const { api, fetchImpl } = setup(fx("cancel"));
    await api.cancel("r1");
    const c = call(fetchImpl);
    expect(c.init.method).toBe("POST");
    expect(c.headers.get("Content-Type")).toBe("application/json");
    expect(JSON.parse(String(c.init.body))).toEqual({ request_id: "r1" });
  });
});

describe("errors", () => {
  it("throws ApiError with code, message, status", async () => {
    const { api } = setup(fx<WebErrorResponse>("error"), 422);
    const e = await api.health().catch((x) => x);
    const want = fx<WebErrorResponse>("error").error;
    expect(e).toBeInstanceOf(ApiError);
    expect(e).toMatchObject({ code: want.code, message: want.message, status: 422 });
  });

  it("keeps the not_in_script detail", async () => {
    const { api } = setup(fx("error-not-in-script"), 422);
    const e = (await api.ask({ request_id: "r", text: "x" }).catch((x) => x)) as ApiError;
    expect(e.detail).toBe("not_in_script");
  });

  it("a non-JSON failure still throws ApiError", async () => {
    const fetchImpl = vi.fn(async () => new Response("<html>bad gateway</html>", { status: 502 }));
    const api = createApi(fetchImpl as unknown as typeof fetch, doc());
    const e = await api.health().catch((x) => x);
    expect(e).toBeInstanceOf(ApiError);
    expect(e.status).toBe(502);
    expect(e.code).toBe("internal_error");
  });

  it("a network failure surfaces as ApiError status 0", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("failed");
    });
    const api = createApi(fetchImpl as unknown as typeof fetch, doc());
    const e = await api.health().catch((x) => x);
    expect(e).toBeInstanceOf(ApiError);
    expect(e.status).toBe(0);
  });

  it("a missing token meta throws on first call", async () => {
    const fetchImpl = vi.fn();
    const api = createApi(fetchImpl as unknown as typeof fetch, document.implementation.createHTMLDocument("x"));
    await expect(api.health()).rejects.toBeInstanceOf(ApiError);
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});

describe("transcribe", () => {
  it("sends one request_id field and one WAV file part, with no content-type header", async () => {
    const { api, fetchImpl } = setup(fx("transcribe"));
    const wav = new Blob([new Uint8Array([82, 73, 70, 70])], { type: "audio/wav" });
    const out = await api.transcribe("rid-1", wav);
    const { url, init, headers } = call(fetchImpl);
    expect(url).toBe("/api/transcribe");
    expect(init.method).toBe("POST");
    expect(headers.get("Content-Type")).toBeNull();
    expect(headers.get("Authorization")).toBe(`Bearer ${TOKEN}`);
    const form = init.body as FormData;
    expect(form).toBeInstanceOf(FormData);
    expect([...form.keys()].sort()).toEqual(["file", "request_id"]);
    expect(form.getAll("request_id")).toEqual(["rid-1"]);
    const file = form.get("file") as File;
    expect(file).toBeInstanceOf(File);
    expect(file.type).toBe("audio/wav");
    expect(out.no_speech).toBe(false);
  });
});

describe("routes", () => {
  it("ask posts the request and returns the response", async () => {
    const body = fx<AskResponse>("ask-pass");
    const { api, fetchImpl } = setup(body);
    const req = { request_id: body.request_id, text: "torque?", vehicle: "Tarn sedan" };
    expect(await api.ask(req)).toEqual(body);
    const c = call(fetchImpl);
    expect(c.url).toBe("/api/ask");
    expect(JSON.parse(String(c.init.body))).toEqual(req);
  });

  it("query strings are encoded and empty filters dropped", async () => {
    const { api, fetchImpl } = setup(fx("docs"));
    await api.docs({ vehicle: "Tarn sedan", system: undefined });
    expect(call(fetchImpl).url).toBe("/api/docs?vehicle=Tarn+sedan");
    fetchImpl.mockImplementation(async () => json(fx("search")));
    await api.search("brake & pad", "Tarn sedan");
    expect(call(fetchImpl, 1).url).toBe("/api/search?q=brake+%26+pad&vehicle=Tarn+sedan");
    await api.search("x");
    expect(call(fetchImpl, 2).url).toBe("/api/search?q=x");
    fetchImpl.mockImplementation(async () => json(fx("posts")));
    await api.posts({ status: "open", author_id: "u1" });
    expect(call(fetchImpl, 3).url).toBe("/api/board/posts?status=open&author_id=u1");
    await api.posts();
    expect(call(fetchImpl, 4).url).toBe("/api/board/posts");
  });

  it("path ids are encoded", async () => {
    const { api, fetchImpl } = setup(fx("doc"));
    await api.doc("a b/c");
    expect(call(fetchImpl).url).toBe("/api/docs/a%20b%2Fc");
  });

  it("board writes use the documented paths and verbs", async () => {
    const { api, fetchImpl } = setup({});
    await api.createPost({ question: "q", idempotency_key: "k1" });
    await api.post(3);
    await api.answer(3, "reply");
    await api.vote(9);
    await api.approve(9);
    await api.addNote(9, { target_doc: "d", confirmed_scope: { vehicle: "v", system: "s" } });
    await api.removeNote(4);
    await api.script();
    await api.mode();
    await api.vehicles();
    await api.vocabulary();
    await api.roster();
    const seen = fetchImpl.mock.calls.map((c) => `${(c[1] as RequestInit).method ?? "GET"} ${c[0]}`);
    expect(seen).toEqual([
      "POST /api/board/posts",
      "GET /api/board/posts/3",
      "POST /api/board/posts/3/answers",
      "POST /api/board/answers/9/vote",
      "POST /api/board/answers/9/approve",
      "POST /api/board/answers/9/note",
      "DELETE /api/board/notes/4",
      "GET /api/script",
      "GET /api/mode",
      "GET /api/vehicles",
      "GET /api/vocabulary",
      "GET /api/roster",
    ]);
    expect(JSON.parse(String(call(fetchImpl, 2).init.body))).toEqual({ text: "reply" });
    expect(call(fetchImpl, 4).init.body).toBeUndefined();
    expect(JSON.parse(String(call(fetchImpl, 5).init.body))).toEqual({
      target_doc: "d",
      confirmed_scope: { vehicle: "v", system: "s" },
    });
  });

  it("reject, edit on approve, activity, undo, history and restore use their paths", async () => {
    const { api, fetchImpl } = setup({});
    await api.approve(9, "Edited text");
    await api.reject(9);
    await api.activity();
    await api.undo(12);
    await api.docHistory("oil change");
    await api.restore("oil change", 3);
    const seen = fetchImpl.mock.calls.map((c) => `${(c[1] as RequestInit).method ?? "GET"} ${c[0]}`);
    expect(seen).toEqual([
      "POST /api/board/answers/9/approve",
      "POST /api/board/answers/9/reject",
      "GET /api/activity",
      "POST /api/activity/12/undo",
      "GET /api/docs/oil%20change/history",
      "POST /api/docs/oil%20change/restore",
    ]);
    expect(JSON.parse(String(call(fetchImpl, 0).init.body))).toEqual({ text: "Edited text" });
    expect(JSON.parse(String(call(fetchImpl, 5).init.body))).toEqual({ version_id: 3 });
  });
});
