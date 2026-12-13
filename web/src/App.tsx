import { useEffect, useRef, useState } from "react";
import {
  CheckCircle2,
  Code2,
  Cpu,
  History,
  LogIn,
  LogOut,
  Moon,
  Play,
  RotateCcw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Sun,
  Terminal,
  Trophy,
  Users,
} from "lucide-react";

import {
  createRoom,
  fetchLeaderboard,
  fetchMe,
  fetchProblemDetail,
  fetchProblems,
  fetchRoom,
  fetchSubmission,
  fetchSubmissions,
  getHealth,
  submitCode,
  wsUrl,
} from "./api";
import { AuthModal } from "./components/AuthModal";
import { CodeEditor } from "./components/CodeEditor";
import { SAMPLE_SOLUTIONS } from "./sampleSolutions";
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

type ActiveTab = "ide" | "submissions" | "leaderboard" | "room";

const STORAGE_TOKEN_KEY = "mcj_token";

function verdictBadgeClass(status: string): string {
  if (status === "ACCEPTED") return "badge badge-easy";
  if (status === "QUEUED" || status === "RUNNING") return "badge badge-info";
  if (status === "WRONG_ANSWER") return "badge badge-medium";
  return "badge badge-error";
}

function difficultyBadgeClass(diff: string): string {
  if (diff === "Easy") return "badge badge-easy";
  if (diff === "Medium") return "badge badge-medium";
  return "badge badge-hard";
}

function readStoredToken(): string | null {
  try {
    return typeof window !== "undefined" && typeof window.localStorage?.getItem === "function"
      ? window.localStorage.getItem(STORAGE_TOKEN_KEY)
      : null;
  } catch {
    return null;
  }
}

function writeStoredToken(value: string | null) {
  try {
    if (typeof window === "undefined") return;
    if (value === null && typeof window.localStorage?.removeItem === "function") {
      window.localStorage.removeItem(STORAGE_TOKEN_KEY);
    } else if (value !== null && typeof window.localStorage?.setItem === "function") {
      window.localStorage.setItem(STORAGE_TOKEN_KEY, value);
    }
  } catch {
    // Ignore storage failures in strict privacy environments.
  }
}

export function App() {
  const [theme, setTheme] = useState<"dark" | "light">("dark");
  const [tab, setTab] = useState<ActiveTab>("ide");
  const [token, setToken] = useState<string | null>(readStoredToken);
  const [user, setUser] = useState<UserPublic | null>(null);
  const [showAuthModal, setShowAuthModal] = useState(false);

  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [problems, setProblems] = useState<ProblemSummary[]>([]);
  const [difficultyFilter, setDifficultyFilter] = useState("All");
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedSlug, setSelectedSlug] = useState("two-sum");
  const [problemDetail, setProblemDetail] = useState<ProblemDetail | null>(null);

  const [language, setLanguage] = useState<SupportedLanguage>("python");
  const [code, setCode] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submissionError, setSubmissionError] = useState("");
  const [activeVerdict, setActiveVerdict] = useState<SubmissionResponse | null>(null);

  const [recentSubmissions, setRecentSubmissions] = useState<SubmissionResponse[]>([]);
  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([]);

  const [roomTitle, setRoomTitle] = useState("Mock SDE Interview");
  const [joinCode, setJoinCode] = useState("");
  const [room, setRoom] = useState<RoomResponse | null>(null);
  const [roomMessages, setRoomMessages] = useState<Array<{ sender: string; text: string }>>([]);
  const [chatInput, setChatInput] = useState("");
  const roomWsRef = useRef<WebSocket | null>(null);
  const syncTimerRef = useRef<number | null>(null);
  const suppressSyncRef = useRef(false);

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
  }, [theme]);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => {});
  }, []);

  useEffect(() => {
    if (!token) {
      setUser(null);
      return;
    }
    fetchMe(token)
      .then(setUser)
      .catch(() => {
        writeStoredToken(null);
        setToken(null);
        setUser(null);
      });
  }, [token]);

  useEffect(() => {
    fetchProblems(token, { difficulty: difficultyFilter, search: searchQuery })
      .then(setProblems)
      .catch(() => {});
  }, [token, difficultyFilter, searchQuery]);

  useEffect(() => {
    fetchProblemDetail(selectedSlug, token)
      .then((detail) => {
        setProblemDetail(detail);
        setCode(detail.starter_code[language] ?? "");
        setActiveVerdict(null);
        setSubmissionError("");
      })
      .catch(() => {});
  }, [selectedSlug]);

  useEffect(() => {
    if (tab === "submissions") {
      fetchSubmissions(token).then(setRecentSubmissions).catch(() => {});
    } else if (tab === "leaderboard") {
      fetchLeaderboard().then(setLeaderboard).catch(() => {});
    }
  }, [tab, token]);

  useEffect(() => {
    if (!room) {
      roomWsRef.current?.close();
      roomWsRef.current = null;
      return;
    }
    const ws = new WebSocket(wsUrl(`/ws/rooms/${room.room_code}`));
    roomWsRef.current = ws;

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg.type === "code_update" && typeof msg.code === "string") {
          suppressSyncRef.current = true;
          setRoom((prev) => (prev ? { ...prev, code: msg.code } : prev));
        } else if (msg.type === "language_update" && msg.language) {
          setRoom((prev) => (prev ? { ...prev, language: msg.language } : prev));
        } else if (msg.type === "chat_message" && msg.text) {
          setRoomMessages((prev) => [...prev, { sender: msg.sender || "Peer", text: msg.text }]);
        }
      } catch {
        // Ignore malformed messages on broadcast channel.
      }
    };

    return () => {
      ws.close();
    };
  }, [room?.room_code]);

  function handleLanguageChange(nextLang: SupportedLanguage) {
    setLanguage(nextLang);
    if (problemDetail) {
      setCode(problemDetail.starter_code[nextLang] ?? "");
    }
  }

  function handleAuthSuccess(auth: AuthResponse) {
    writeStoredToken(auth.access_token);
    setToken(auth.access_token);
    setUser(auth.user);
  }

  function handleLogout() {
    writeStoredToken(null);
    setToken(null);
    setUser(null);
  }

  async function waitForVerdict(submissionId: number) {
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl(`/ws/submissions/${submissionId}`));
      ws.onmessage = () => {
        fetchSubmission(submissionId).then(setActiveVerdict).catch(() => {});
      };
    } catch {
      // Polling fallback below ensures verdict always resolves.
    }

    for (let attempt = 0; attempt < 60; attempt++) {
      const latest = await fetchSubmission(submissionId);
      setActiveVerdict(latest);
      if (latest.status !== "QUEUED" && latest.status !== "RUNNING") {
        ws?.close();
        if (token) {
          fetchMe(token).then(setUser).catch(() => {});
          fetchProblems(token, { difficulty: difficultyFilter, search: searchQuery })
            .then(setProblems)
            .catch(() => {});
        }
        return;
      }
      await new Promise((r) => setTimeout(r, 200));
    }
    ws?.close();
  }

  async function handleRunOrSubmit(mode: SubmissionMode, sourceOverride?: string, langOverride?: SupportedLanguage, roomCode?: string) {
    setSubmitting(true);
    setSubmissionError("");
    try {
      const created = await submitCode(
        {
          problem_slug: room ? room.problem_slug : selectedSlug,
          language: langOverride ?? language,
          source_code: sourceOverride ?? code,
          mode,
          room_code: roomCode,
        },
        token
      );
      setActiveVerdict(created);
      await waitForVerdict(created.id);
    } catch (err) {
      setSubmissionError(err instanceof Error ? err.message : "Failed to submit code.");
    } finally {
      setSubmitting(false);
    }
  }

  function loadSampleSolution() {
    const snippet = SAMPLE_SOLUTIONS[selectedSlug]?.[language];
    if (snippet) {
      setCode(snippet);
      setSubmissionError("");
    }
  }

  async function handleCreateRoom() {
    const created = await createRoom(
      { title: roomTitle || "Live Coding Session", problem_slug: selectedSlug, language },
      token
    );
    setRoom(created);
    setRoomMessages([{ sender: "System", text: `Room ${created.room_code} ready. Share this code with your interviewer.` }]);
  }

  async function handleJoinRoom() {
    if (!joinCode.trim()) return;
    const loaded = await fetchRoom(joinCode.trim().toUpperCase());
    setRoom(loaded);
    setRoomMessages([{ sender: "System", text: `Joined room ${loaded.room_code}.` }]);
  }

  function handleRoomCodeEdit(next: string) {
    setRoom((prev) => (prev ? { ...prev, code: next } : prev));
    if (suppressSyncRef.current) {
      suppressSyncRef.current = false;
      return;
    }
    if (syncTimerRef.current) window.clearTimeout(syncTimerRef.current);
    syncTimerRef.current = window.setTimeout(() => {
      if (roomWsRef.current?.readyState === WebSocket.OPEN) {
        roomWsRef.current.send(JSON.stringify({ type: "code_update", code: next, language: room?.language }));
      }
    }, 200);
  }

  function sendRoomChat() {
    if (!chatInput.trim() || roomWsRef.current?.readyState !== WebSocket.OPEN) return;
    roomWsRef.current.send(
      JSON.stringify({
        type: "chat_message",
        sender: user?.username || "Guest",
        text: chatInput.trim(),
      })
    );
    setChatInput("");
  }

  const hasSample = Boolean(SAMPLE_SOLUTIONS[selectedSlug]?.[language]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-group">
          <div className="brand-logo">
            <Terminal size={20} className="brand-icon" />
            <span>My Code Judge</span>
          </div>
          {health && (
            <span className="engine-badge" title="Sandbox backend & active per-minute limiter">
              <ShieldCheck size={14} />
              <span>{health.execution_backend === "docker" ? "Docker Sandbox" : "Local Sandbox"}</span>
              <span>• {health.rate_limit_per_minute}/min</span>
            </span>
          )}
        </div>

        <nav className="nav-tabs" aria-label="Primary sections">
          <button type="button" className={tab === "ide" ? "active" : ""} onClick={() => setTab("ide")}>
            <Code2 size={15} /> Practice IDE
          </button>
          <button type="button" className={tab === "submissions" ? "active" : ""} onClick={() => setTab("submissions")}>
            <History size={15} /> Submissions
          </button>
          <button type="button" className={tab === "leaderboard" ? "active" : ""} onClick={() => setTab("leaderboard")}>
            <Trophy size={15} /> Leaderboard
          </button>
          <button type="button" className={tab === "room" ? "active" : ""} onClick={() => setTab("room")}>
            <Users size={15} /> Interview Room
          </button>
        </nav>

        <div className="topbar-right">
          <button
            type="button"
            className="icon-btn"
            aria-label="Toggle light or dark theme"
            onClick={() => setTheme((prev) => (prev === "dark" ? "light" : "dark"))}
          >
            {theme === "dark" ? <Sun size={16} /> : <Moon size={16} />}
          </button>

          {user ? (
            <div className="user-pill">
              <span>{user.username}</span>
              <span className="muted-text">{user.score} pts</span>
              <button type="button" className="icon-btn" onClick={handleLogout} aria-label="Sign out">
                <LogOut size={14} />
              </button>
            </div>
          ) : (
            <button type="button" className="btn-primary" onClick={() => setShowAuthModal(true)}>
              <LogIn size={15} /> Sign In
            </button>
          )}
        </div>
      </header>

      {tab === "ide" && (
        <main className="workspace-grid">
          <aside className="panel" aria-label="Problem catalog">
            <div className="panel-header">
              <strong>DSA Problems ({problems.length})</strong>
            </div>
            <div className="panel-body">
              <div className="search-box">
                <Search size={14} className="muted-text" />
                <input
                  type="text"
                  aria-label="Search problems"
                  placeholder="Search problems..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                />
              </div>

              <div className="filter-row">
                {["All", "Easy", "Medium"].map((level) => (
                  <button
                    key={level}
                    type="button"
                    className={`filter-chip ${difficultyFilter === level ? "active" : ""}`}
                    onClick={() => setDifficultyFilter(level)}
                  >
                    {level}
                  </button>
                ))}
              </div>

              <div className="problem-list">
                {problems.map((p) => (
                  <button
                    key={p.slug}
                    type="button"
                    className={`problem-item ${selectedSlug === p.slug ? "selected" : ""}`}
                    onClick={() => setSelectedSlug(p.slug)}
                  >
                    <div className="problem-item-top">
                      <span>{p.title}</span>
                      {p.solved_by_me && <CheckCircle2 size={15} style={{ color: "var(--green)" }} />}
                    </div>
                    <div className="problem-item-meta">
                      <span className={difficultyBadgeClass(p.difficulty)}>{p.difficulty}</span>
                      <span>{p.category}</span>
                    </div>
                  </button>
                ))}
              </div>
            </div>
          </aside>

          <section className="panel" aria-label="Problem description">
            {problemDetail ? (
              <>
                <div className="panel-header">
                  <div>
                    <strong style={{ fontSize: "16px" }}>{problemDetail.title}</strong>
                    <div style={{ display: "flex", gap: "8px", marginTop: "6px", flexWrap: "wrap" }}>
                      <span className={difficultyBadgeClass(problemDetail.difficulty)}>{problemDetail.difficulty}</span>
                      <span className="badge badge-info">{problemDetail.category}</span>
                      <span className="muted-text">Acceptance: {problemDetail.acceptance_rate}%</span>
                    </div>
                  </div>
                  <span className="muted-text">
                    {problemDetail.time_limit_ms}ms / {problemDetail.memory_limit_mb}MB
                  </span>
                </div>

                <div className="panel-body">
                  <div className="statement-text">{problemDetail.statement}</div>

                  <h4>Examples</h4>
                  {problemDetail.examples.map((ex, idx) => (
                    <div key={idx} className="example-card">
                      <strong>Input:</strong>
                      <pre>{ex.input}</pre>
                      <strong>Output:</strong>
                      <pre>{ex.output}</pre>
                      {ex.explanation && <div className="muted-text">{ex.explanation}</div>}
                    </div>
                  ))}

                  <h4>Constraints</h4>
                  <p className="muted-text mono">{problemDetail.constraints}</p>
                </div>
              </>
            ) : (
              <div className="panel-body muted-text">Loading problem...</div>
            )}
          </section>

          <section className="panel" aria-label="Code workspace">
            <div className="panel-header">
              <div className="editor-controls">
                <select
                  aria-label="Select programming language"
                  value={language}
                  onChange={(e) => handleLanguageChange(e.target.value as SupportedLanguage)}
                >
                  <option value="python">Python 3.12</option>
                  <option value="javascript">JavaScript (Node)</option>
                  <option value="java">Java 21</option>
                </select>
                <button
                  type="button"
                  className="btn-secondary"
                  onClick={() => problemDetail && setCode(problemDetail.starter_code[language] ?? "")}
                >
                  <RotateCcw size={14} /> Reset
                </button>
                {hasSample && (
                  <button type="button" className="btn-secondary" onClick={loadSampleSolution}>
                    <Sparkles size={14} /> Load Sample Solution
                  </button>
                )}
              </div>

              <div className="editor-controls">
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={submitting}
                  onClick={() => handleRunOrSubmit("run")}
                >
                  <Play size={14} /> Run Sample
                </button>
                <button
                  type="button"
                  className="btn-success"
                  disabled={submitting}
                  onClick={() => handleRunOrSubmit("submit")}
                >
                  <Send size={14} /> {submitting ? "Judging..." : "Submit"}
                </button>
              </div>
            </div>

            <div className="editor-wrap">
              <CodeEditor value={code} language={language} theme={theme} onChange={setCode} height="360px" />
            </div>

            <div className="verdict-drawer">
              {submissionError && <div className="error-banner">{submissionError}</div>}

              {!activeVerdict && !submissionError && (
                <div className="muted-text">
                  Click <strong>Run Sample</strong> to verify sample cases or <strong>Submit</strong> to grade all hidden tests asynchronously.
                </div>
              )}

              {activeVerdict && (
                <div>
                  <div className="verdict-top">
                    <div style={{ display: "flex", alignItems: "center", gap: "10px", flexWrap: "wrap" }}>
                      <span className={verdictBadgeClass(activeVerdict.status)}>{activeVerdict.status}</span>
                      <span className="muted-text">
                        {activeVerdict.passed_count}/{activeVerdict.total_count} passed
                      </span>
                      <span className="muted-text">{activeVerdict.runtime_ms} ms</span>
                      <span className="muted-text">{Math.round(activeVerdict.memory_kb / 1024)} MB</span>
                    </div>
                    {activeVerdict.estimated_complexity && (
                      <span className="engine-badge">
                        <Cpu size={13} /> {activeVerdict.estimated_complexity}
                      </span>
                    )}
                  </div>

                  {activeVerdict.error_output && (
                    <div className="error-banner" style={{ marginBottom: "10px" }}>
                      <pre style={{ margin: 0, whiteSpace: "pre-wrap" }}>{activeVerdict.error_output}</pre>
                    </div>
                  )}

                  <div className="case-grid">
                    {activeVerdict.testcase_results.map((tc) => (
                      <div key={tc.index} className="case-card">
                        <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "4px" }}>
                          <strong>
                            {tc.is_sample ? `Sample #${tc.index}` : `Hidden #${tc.index}`}
                          </strong>
                          <span className={verdictBadgeClass(tc.status)}>{tc.status}</span>
                        </div>
                        {tc.is_sample && (
                          <>
                            <span className="muted-text">Expected:</span>
                            <pre>{tc.expected_preview}</pre>
                            <span className="muted-text">Actual:</span>
                            <pre>{tc.actual_preview ?? "(empty)"}</pre>
                          </>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </section>
        </main>
      )}

      {tab === "submissions" && (
        <main className="page-container">
          <div className="panel">
            <div className="panel-header">
              <strong>Recent Submissions</strong>
              <button type="button" className="btn-secondary" onClick={() => fetchSubmissions(token).then(setRecentSubmissions)}>
                Refresh
              </button>
            </div>
            <div className="panel-body table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Problem</th>
                    <th>Language</th>
                    <th>Mode</th>
                    <th>Verdict</th>
                    <th>Tests</th>
                    <th>Runtime</th>
                    <th>Complexity</th>
                  </tr>
                </thead>
                <tbody>
                  {recentSubmissions.map((sub) => (
                    <tr key={sub.id}>
                      <td>#{sub.id}</td>
                      <td>{sub.problem_title}</td>
                      <td className="mono">{sub.language}</td>
                      <td>{sub.mode}</td>
                      <td>
                        <span className={verdictBadgeClass(sub.status)}>{sub.status}</span>
                      </td>
                      <td>
                        {sub.passed_count}/{sub.total_count}
                      </td>
                      <td>{sub.runtime_ms} ms</td>
                      <td className="muted-text">{sub.estimated_complexity}</td>
                    </tr>
                  ))}
                  {recentSubmissions.length === 0 && (
                    <tr>
                      <td colSpan={8} className="muted-text">
                        No submissions yet. Run or submit a solution in the Practice IDE!
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </main>
      )}

      {tab === "leaderboard" && (
        <main className="page-container">
          <div className="panel">
            <div className="panel-header">
              <strong>Candidate Leaderboard</strong>
              <span className="muted-text">Easy: +100 pts • Medium: +200 pts • Idempotent scoring</span>
            </div>
            <div className="panel-body table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Candidate</th>
                    <th>Solved</th>
                    <th>Score</th>
                  </tr>
                </thead>
                <tbody>
                  {leaderboard.map((row) => (
                    <tr key={row.username}>
                      <td>#{row.rank}</td>
                      <td>
                        <strong>{row.username}</strong>
                      </td>
                      <td>{row.solved_count}</td>
                      <td>{row.score}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </main>
      )}

      {tab === "room" && (
        <main className="page-container" style={{ display: "flex", flexDirection: "column", flex: 1 }}>
          {!room ? (
            <div className="panel" style={{ maxWidth: "620px", margin: "24px auto", width: "100%" }}>
              <div className="panel-header">
                <strong>Real-Time Collaborative Interview Room</strong>
              </div>
              <div className="panel-body" style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
                <div>
                  <h4>Create New Room</h4>
                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                    <input
                      type="text"
                      value={roomTitle}
                      onChange={(e) => setRoomTitle(e.target.value)}
                      placeholder="Session title"
                      style={{ flex: 1 }}
                    />
                    <button type="button" className="btn-primary" onClick={handleCreateRoom}>
                      Create Room
                    </button>
                  </div>
                </div>
                <div>
                  <h4>Join Existing Room</h4>
                  <div style={{ display: "flex", gap: "8px", flexWrap: "wrap" }}>
                    <input
                      type="text"
                      value={joinCode}
                      onChange={(e) => setJoinCode(e.target.value)}
                      placeholder="Enter code (e.g. MCJ-A1B2C3)"
                      style={{ flex: 1 }}
                    />
                    <button type="button" className="btn-secondary" onClick={handleJoinRoom}>
                      Join Room
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ) : (
            <div className="room-layout">
              <section className="panel">
                <div className="panel-header">
                  <div>
                    <strong>{room.title}</strong>{" "}
                    <span className="badge badge-info mono">{room.room_code}</span>
                  </div>
                  <div className="editor-controls">
                    <button
                      type="button"
                      className="btn-success"
                      disabled={submitting}
                      onClick={() => handleRunOrSubmit("run", room.code, room.language, room.room_code)}
                    >
                      <Play size={14} /> Run Sample in Room
                    </button>
                    <button type="button" className="btn-secondary" onClick={() => setRoom(null)}>
                      Leave Room
                    </button>
                  </div>
                </div>
                <CodeEditor value={room.code} language={room.language} theme={theme} onChange={handleRoomCodeEdit} height="430px" />
                {activeVerdict && (
                  <div className="verdict-drawer">
                    <span className={verdictBadgeClass(activeVerdict.status)}>{activeVerdict.status}</span>{" "}
                    <span className="muted-text">
                      {activeVerdict.passed_count}/{activeVerdict.total_count} passed ({activeVerdict.runtime_ms} ms)
                    </span>
                  </div>
                )}
              </section>

              <aside className="panel">
                <div className="panel-header">
                  <strong>Live Session Chat</strong>
                </div>
                <div className="panel-body" style={{ display: "flex", flexDirection: "column" }}>
                  <div className="chat-feed">
                    {roomMessages.map((m, idx) => (
                      <div key={idx} className="chat-msg">
                        <strong>{m.sender}: </strong>
                        <span>{m.text}</span>
                      </div>
                    ))}
                  </div>
                  <div style={{ display: "flex", gap: "8px" }}>
                    <input
                      type="text"
                      style={{ flex: 1 }}
                      value={chatInput}
                      onChange={(e) => setChatInput(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && sendRoomChat()}
                      placeholder="Message peer..."
                    />
                    <button type="button" className="btn-primary" onClick={sendRoomChat}>
                      Send
                    </button>
                  </div>
                </div>
              </aside>
            </div>
          )}
        </main>
      )}

      {showAuthModal && <AuthModal onClose={() => setShowAuthModal(false)} onSuccess={handleAuthSuccess} />}
    </div>
  );
}
