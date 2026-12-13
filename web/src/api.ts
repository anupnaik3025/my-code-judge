import type {
  AuthResponse,
  HealthInfo,
  LeaderboardEntry,
  ProblemDetail,
  ProblemSummary,
  RoomResponse,
  SubmissionMode,
  SubmissionResponse,
  SupportedLanguage,
  UserPublic,
} from "./types";

const API_BASE = "/api/v1";

function authHeaders(token: string | null): Record<string, string> {
  return token ? { Authorization: `Bearer ${token}` } : {};
}

async function requestJson<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, options);
  const contentType = res.headers.get("content-type") || "";
  const body = contentType.includes("application/json") ? await res.json() : await res.text();
  if (!res.ok) {
    const detail = typeof body === "object" && body && "detail" in body ? String(body.detail) : String(body);
    throw new Error(detail || `HTTP ${res.status}`);
  }
  return body as T;
}

export function getHealth(): Promise<HealthInfo> {
  return requestJson<HealthInfo>("/health");
}

export function registerAccount(username: string, email: string, password: string): Promise<AuthResponse> {
  return requestJson<AuthResponse>("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, email, password }),
  });
}

export function loginAccount(identifier: string, password: string): Promise<AuthResponse> {
  return requestJson<AuthResponse>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ identifier, password }),
  });
}

export function fetchMe(token: string): Promise<UserPublic> {
  return requestJson<UserPublic>("/auth/me", { headers: authHeaders(token) });
}

export function fetchProblems(
  token: string | null,
  filters?: { difficulty?: string; search?: string }
): Promise<ProblemSummary[]> {
  const params = new URLSearchParams();
  if (filters?.difficulty && filters.difficulty !== "All") params.set("difficulty", filters.difficulty);
  if (filters?.search?.trim()) params.set("search", filters.search.trim());
  const suffix = params.toString() ? `?${params.toString()}` : "";
  return requestJson<ProblemSummary[]>(`/problems${suffix}`, { headers: authHeaders(token) });
}

export function fetchProblemDetail(slug: string, token: string | null): Promise<ProblemDetail> {
  return requestJson<ProblemDetail>(`/problems/${encodeURIComponent(slug)}`, { headers: authHeaders(token) });
}

export function submitCode(
  payload: {
    problem_slug: string;
    language: SupportedLanguage;
    source_code: string;
    mode: SubmissionMode;
    room_code?: string;
  },
  token: string | null
): Promise<SubmissionResponse> {
  return requestJson<SubmissionResponse>("/submissions", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify(payload),
  });
}

export function fetchSubmission(id: number): Promise<SubmissionResponse> {
  return requestJson<SubmissionResponse>(`/submissions/${id}`);
}

export function fetchSubmissions(token: string | null, problemSlug?: string): Promise<SubmissionResponse[]> {
  const q = problemSlug ? `?problem_slug=${encodeURIComponent(problemSlug)}` : "";
  return requestJson<SubmissionResponse[]>(`/submissions${q}`, { headers: authHeaders(token) });
}

export function fetchLeaderboard(): Promise<LeaderboardEntry[]> {
  return requestJson<LeaderboardEntry[]>("/leaderboard");
}

export function createRoom(
  payload: { title: string; problem_slug: string; language: SupportedLanguage },
  token: string | null
): Promise<RoomResponse> {
  return requestJson<RoomResponse>("/rooms", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(token) },
    body: JSON.stringify(payload),
  });
}

export function fetchRoom(roomCode: string): Promise<RoomResponse> {
  return requestJson<RoomResponse>(`/rooms/${encodeURIComponent(roomCode)}`);
}

export function wsUrl(path: string): string {
  const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${window.location.host}/api/v1${path}`;
}
