// Mirrors app/schemas.py (protocol 2) and app/web_models.py exactly. Fixtures in
// tests/fixtures/web/*.json are checked against these in api.test.ts.

export type SourceType = "train" | "task" | "step" | "hazard";
export type Severity = "high" | "medium" | "low";
export type Status = "open" | "answered" | "approved";
export type Role = "technician" | "lead";
export type Mode = "team" | "session";
export type ErrorCode =
  | "invalid_input"
  | "unauthorized"
  | "busy"
  | "configuration_required"
  | "not_available"
  | "cancelled"
  | "internal_error";

export interface ErrorDetail {
  code: ErrorCode;
  message: string;
}
export interface ErrorResponse {
  error: ErrorDetail;
}
export interface WebErrorDetail extends ErrorDetail {
  detail?: "not_in_script" | null;
}
export interface WebErrorResponse {
  error: WebErrorDetail;
}

export interface AskRequest {
  request_id: string;
  text: string;
  vehicle?: string | null;
  job?: string | null;
}
export interface CancelRequest {
  request_id: string;
}
export interface CancelResponse {
  request_id: string;
  cancelled: boolean;
}

export interface Source {
  chunk_id: string;
  document: string;
  section: string;
  type: SourceType;
  text: string;
  synthetic: boolean;
  provenance?: string | null;
  vehicle: string;
  system: string;
  section_body: string;
  citation_offset: number;
}

export interface Candidate {
  doc: string;
  title: string;
  vehicle: string;
  section: string;
  chunk_id: string;
}

export interface BoardPointer {
  post_id: number;
  severity: Severity;
  status: Status;
  identical: boolean;
}

export interface StageCost {
  stage: string;
  cost_usd: number | null;
}

export interface DebugInfo {
  probabilities: Record<string, Record<string, number>>;
  shortlist_size: number;
  pick: string | null;
  reasons: string[];
  timings_ms: Record<string, number>;
  costs: StageCost[];
  total_cost_usd: number | null;
  prompt_hash: string;
  config_hash: string;
  corpus_hash: string;
}

export interface Citation {
  type: "char_location";
  source_id: string;
  document_index: number;
  document_title?: string | null;
  start_char_index: number;
  end_char_index: number;
  cited_text: string;
}

export interface UsageEntry {
  stage: string;
  provider: string;
  requested_model: string;
  served_model?: string | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
  cost_usd?: number | null;
  cost_estimated: boolean;
}

export interface AskResponse {
  request_id: string;
  heard: string;
  type: SourceType | "other" | null;
  verdict: "PASS" | "RERUN_PASS" | "QUOTED" | "FAIL" | "NONE" | "ERROR";
  answer: string;
  warnings: string[];
  sources: Source[];
  citations: Citation[];
  timings_ms: Record<string, number>;
  usage: UsageEntry[];
  cancelled: boolean;
  error?: ErrorDetail | null;
  severity?: Severity | null;
  vehicle?: string | null;
  job?: string | null;
  candidates: Candidate[];
  board?: BoardPointer | null;
  debug?: DebugInfo | null;
}

export interface TranscriptionResponse {
  request_id: string;
  heard: string;
  timings_ms: Record<string, number>;
  cancelled: boolean;
}

export interface ProviderStatus {
  provider: "typesafe" | "anthropic" | "openrouter";
  configured: boolean;
  supported: boolean;
}
export interface HealthResponse {
  protocol_version: 2;
  index_ready: boolean;
  providers: { jev: ProviderStatus; claude: ProviderStatus };
  voice: {
    available: boolean;
    model_present: boolean;
    reason: "not_implemented" | "model_missing" | "load_failed" | "ready";
  };
  operations: { ask: boolean; transcribe: boolean };
}

// --- web_models.py: requests -------------------------------------------------------------

export interface SigninRequest {
  id: string;
}
/** No severity: the server sets it at post time. */
export interface PostRequest {
  question: string;
  vehicle?: string | null;
  job?: string | null;
  system?: string | null;
  idempotency_key: string;
}
/** A worker's own knowledge for the board; no severity (stored high, unclassified). Team mode only. */
export interface TipRequest {
  text: string;
  vehicle?: string | null;
  job?: string | null;
  system?: string | null;
  idempotency_key: string;
}
export interface AnswerRequest {
  text: string;
}
export interface Scope {
  vehicle: string;
  system: string;
  job?: string | null;
}
export interface NoteRequest {
  target_doc: string;
  confirmed_scope: Scope;
}

// --- web_models.py: responses ------------------------------------------------------------

export interface ModeResponse {
  mode: Mode;
}
export interface VehiclesResponse {
  vehicles: string[];
}
export interface VocabularyResponse {
  parts: string[];
}
export interface ScriptLine {
  id: string;
  /** The canonical line: the choice shown and the text sent. */
  text: string;
  /** Approved re-say forms; the device maps any of them to this line. */
  variants: string[];
}
export interface ScriptResponse {
  questions: ScriptLine[];
  board_questions: ScriptLine[];
  board_replies: ScriptLine[];
}
export interface WebTranscriptionResponse {
  request_id: string;
  heard: string;
  no_speech: boolean;
  timings_ms: Record<string, number>;
}

export interface DocSummary {
  doc: string;
  title: string;
  vehicle: string;
  system: string;
  synthetic: boolean;
  steps: number;
  hazards: number;
}
export interface DocsResponse {
  documents: DocSummary[];
}
export interface DocSection {
  chunk_id: string;
  type: SourceType;
  section: string;
  body: string;
}
/** role is null when the id is no longer on the roster. */
export interface Person {
  id: string;
  name: string;
  role: Role | null;
}
export interface Note {
  note_id: number;
  post_id: number;
  answer_id: number;
  target_doc: string;
  text: string;
  author: Person;
  approver: Person;
  publisher: Person;
  published_at: string;
  /** The lead who changed the answer's text as they approved it; null when it is as written. */
  edited_by?: Person | null;
  simulated: true;
}
export interface DocDetail {
  doc: string;
  title: string;
  vehicle: string;
  system: string;
  synthetic: boolean;
  sections: DocSection[];
  notes: Note[];
}
export interface SearchHit {
  chunk_id: string;
  doc: string;
  section: string;
  snippet: string;
  synthetic: boolean;
}
export interface CrewWord {
  term: string;
  means: string[];
}
export interface SearchResponse {
  results: SearchHit[];
  related: SearchHit[];
  nothing_matched: boolean;
  searched_for: CrewWord[];
}
export interface Employee {
  id: string;
  name: string;
  role: Role;
  bay: string;
}
/** The fictional roster for role-play sign-in. */
export interface RosterResponse {
  roster: Employee[];
}
export type PostKind = "question" | "tip";
export interface Post {
  id: number;
  kind: PostKind;
  author: Person;
  question: string;
  severity: Severity;
  severity_classified: boolean;
  vehicle: string | null;
  job: string | null;
  system: string | null;
  created_at: string;
  answer_count: number;
  latest_answer_at: string | null;
  /** The newest answer not by the post's author, or null (a tip's own answer is not a reply). */
  latest_reply_at: string | null;
  approved: boolean;
  status: Status;
}
export interface PostsResponse {
  posts: Post[];
}
export interface Answer {
  id: number;
  post_id: number;
  author: Person;
  text: string;
  votes: number;
  approved: boolean;
  created_at: string;
  /** The lead who changed this text as they approved it; null when it is as written. */
  edited_by?: Person | null;
  edited_at?: string | null;
}
export interface Approval {
  answer_id: number;
  lead: Person;
  approved_at: string;
}
export interface Thread extends Post {
  answers: Answer[];
  approval: Approval | null;
  /** This post's notes in Docs. */
  notes: Note[];
}
export interface VoteResponse {
  answer_id: number;
  votes: number;
}
export interface ApproveResponse {
  post_id: number;
  answer_id: number;
  approver: Person;
  approved_at: string;
}
export interface NoteRemoved {
  note_id: number;
  removed: true;
}
export interface RejectResponse {
  post_id: number;
  answer_id: number;
  rejected_at: string;
}
export type ActivityKind =
  | "question" | "tip" | "answer" | "approve" | "reject" | "note_added" | "note_removed" | "restore" | "undo";
/** Why an entry can no longer be undone. */
export type Blocked = "undone" | "undo" | "answered" | "approved" | "rejected" | "changed";
/** One change a person made, and whether they can still undo it. */
export interface ActivityEntry {
  id: number;
  kind: ActivityKind;
  created_at: string;
  post_id: number | null;
  answer_id: number | null;
  note_id: number | null;
  doc: string | null;
  question: string | null;
  /** The post's status now; null when there is no post or it was withdrawn. */
  status: Status | null;
  text: string | null;
  edited: boolean;
  undone: boolean;
  undo_of: number | null;
  undoable: boolean;
  blocked: Blocked | null;
}
export interface ActivityResponse {
  entries: ActivityEntry[];
}
/** A document's whole note list as it stood after one change. */
export interface DocVersion {
  id: number;
  doc: string;
  created_at: string;
  actor: Person;
  change: "note_added" | "note_removed" | "restored";
  restored_from: number | null;
  notes: Note[];
}
export interface DocHistoryResponse {
  doc: string;
  versions: DocVersion[];
}

export interface PostFilter {
  status?: Status;
  author_id?: string;
  vehicle?: string;
  system?: string;
}
export interface Contact {
  id: string;
  name: string;
  kind: string;
  phone: string;
  hours: string;
  systems: string[];
  vehicle: string;
  owner: string;
  note: string;
}
export interface ContactsResponse {
  contacts: Contact[];
  synthetic: true;
}
export interface ContactFilter {
  system?: string;
  vehicle?: string;
}
export interface DocFilter {
  vehicle?: string;
  system?: string;
}
