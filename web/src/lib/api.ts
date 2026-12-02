import type {
  ActivityEntry, ActivityResponse, DocHistoryResponse, DocVersion, RejectResponse,
  Answer, AnswerRequest, ApproveResponse, AskRequest, AskResponse, CancelResponse, ContactFilter, ContactsResponse, DocDetail, DocFilter,
  DocsResponse, Employee, ErrorCode, HealthResponse, ModeResponse, Note, NoteRemoved, NoteRequest, Post,
  PostFilter, PostRequest, PostsResponse, RosterResponse, ScriptResponse, SearchResponse, Thread, TipRequest, VehiclesResponse,
  VocabularyResponse, VoteResponse, WebTranscriptionResponse,
} from "./types";

export class ApiError extends Error {
  readonly code: ErrorCode;
  readonly status: number;
  readonly detail: string | null;
  constructor(code: ErrorCode, message: string, status: number, detail: string | null = null) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
    this.detail = detail;
  }
}

type Query = Record<string, string | undefined>;

function qs(params: Query): string {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") q.set(k, v);
  const s = q.toString();
  return s ? `?${s}` : "";
}

export function createApi(fetchImpl: typeof fetch = (...a) => fetch(...a), doc: Document = document) {
  let employeeId: string | null = null;

  function token(): string {
    const t = doc.querySelector('meta[name="shoptalk-token"]')?.getAttribute("content");
    if (!t) throw new ApiError("unauthorized", "The page has no session token.", 0);
    return t;
  }

  async function request<T>(method: string, path: string, body?: unknown, form?: FormData): Promise<T> {
    const headers: Record<string, string> = { Authorization: `Bearer ${token()}`, "X-ShopTalk": "1" };
    if (employeeId) headers["X-Employee-Id"] = employeeId;
    const init: RequestInit = { method, headers };
    if (form) init.body = form; // the browser sets the multipart boundary
    else if (body !== undefined) {
      headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    let res: Response;
    try {
      res = await fetchImpl(path, init);
    } catch {
      throw new ApiError("internal_error", "Could not reach the ShopTalk backend.", 0);
    }
    if (!res.ok) {
      let parsed: { error?: { code?: ErrorCode; message?: string; detail?: string | null } } = {};
      try {
        parsed = await res.json();
      } catch {
        /* not the error envelope */
      }
      const e = parsed.error;
      throw new ApiError(e?.code ?? "internal_error", e?.message ?? `Request failed (${res.status}).`, res.status, e?.detail ?? null);
    }
    return (await res.json()) as T;
  }

  const get = <T>(path: string, params: Query = {}) => request<T>("GET", path + qs(params));
  const post = <T>(path: string, body?: unknown) => request<T>("POST", path, body ?? undefined);
  const id = (v: string | number) => encodeURIComponent(String(v));

  return {
    health: () => get<HealthResponse>("/api/health"),
    vehicles: () => get<VehiclesResponse>("/api/vehicles"),
    vocabulary: () => get<VocabularyResponse>("/api/vocabulary"),
    script: () => get<ScriptResponse>("/api/script"),
    mode: () => get<ModeResponse>("/api/mode"),
    ask: (req: AskRequest) => post<AskResponse>("/api/ask", req),
    transcribe(requestId: string, wav: Blob) {
      const form = new FormData();
      form.append("request_id", requestId);
      form.append("file", new File([wav], "question.wav", { type: "audio/wav" }));
      return request<WebTranscriptionResponse>("POST", "/api/transcribe", undefined, form);
    },
    cancel: (requestId: string) => post<CancelResponse>("/api/cancel", { request_id: requestId }),
    docs: (f: DocFilter = {}) => get<DocsResponse>("/api/docs", { ...f }),
    doc: (docId: string) => get<DocDetail>(`/api/docs/${id(docId)}`),
    search: (q: string, vehicle?: string) => get<SearchResponse>("/api/search", { q, vehicle }),
    contacts: (f: ContactFilter = {}) => get<ContactsResponse>("/api/contacts", { ...f }),
    roster: () => get<RosterResponse>("/api/roster"),
    /** Looks a person up on the roster. Side-effect free: the caller commits the person with
     * `setEmployee`, and only for the sign-in attempt that is still current, so a lookup that
     * resolves late can never change who later writes are sent as. */
    signin: (who: string) => post<Employee>("/api/signin", { id: who }),
    /** Sends `X-Employee-Id` as this person from the next request on. */
    setEmployee(who: string) {
      employeeId = who;
    },
    signout() {
      employeeId = null;
    },
    createPost: (b: PostRequest) => post<Post>("/api/board/posts", b),
    /** A worker's tip (team mode only): stored with its author's own answer; no severity call. */
    createTip: (b: TipRequest) => post<Post>("/api/board/tips", b),
    posts: (f: PostFilter = {}) => get<PostsResponse>("/api/board/posts", { ...f }),
    post: (postId: number) => get<Thread>(`/api/board/posts/${id(postId)}`),
    answer: (postId: number, text: string) =>
      post<Answer>(`/api/board/posts/${id(postId)}/answers`, { text } satisfies AnswerRequest),
    vote: (answerId: number) => post<VoteResponse>(`/api/board/answers/${id(answerId)}/vote`),
    /** Approve an answer; a lead may pass edited text (team mode only). */
    approve: (answerId: number, text?: string) =>
      post<ApproveResponse>(`/api/board/answers/${id(answerId)}/approve`, text === undefined ? undefined : { text }),
    /** A lead sends an answer back: it leaves the thread and the post reopens. */
    reject: (answerId: number) => post<RejectResponse>(`/api/board/answers/${id(answerId)}/reject`),
    addNote: (answerId: number, b: NoteRequest) => post<Note>(`/api/board/answers/${id(answerId)}/note`, b),
    removeNote: (noteId: number) => request<NoteRemoved>("DELETE", `/api/board/notes/${id(noteId)}`),
    /** The signed-in person's own changes, newest first. */
    activity: () => get<ActivityResponse>("/api/activity"),
    /** Revert one of my changes; the server records the undo as a new entry. */
    undo: (entryId: number) => post<ActivityEntry>(`/api/activity/${id(entryId)}/undo`),
    docHistory: (docId: string) => get<DocHistoryResponse>(`/api/docs/${id(docId)}/history`),
    /** A lead restores an older version of a document's notes, as a new version. */
    restore: (docId: string, versionId: number) =>
      post<DocVersion>(`/api/docs/${id(docId)}/restore`, { version_id: versionId }),
  };
}

export type Api = ReturnType<typeof createApi>;
