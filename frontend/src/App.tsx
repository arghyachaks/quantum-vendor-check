import { useCallback, useEffect, useRef, useState } from "react";
import { Box, Button, ButtonBase, Chip, IconButton, InputBase, Stack, Tooltip, Typography } from "@mui/material";
import AddRoundedIcon from "@mui/icons-material/AddRounded";
import ArrowUpwardRoundedIcon from "@mui/icons-material/ArrowUpwardRounded";
import ArrowForwardRoundedIcon from "@mui/icons-material/ArrowForwardRounded";
import AttachFileRoundedIcon from "@mui/icons-material/AttachFileRounded";
import StopRoundedIcon from "@mui/icons-material/StopRounded";
import RefreshRoundedIcon from "@mui/icons-material/RefreshRounded";
import TuneRoundedIcon from "@mui/icons-material/TuneRounded";
import DescriptionOutlinedIcon from "@mui/icons-material/DescriptionOutlined";
import { api } from "./api";
import { AgentWork, answerText, applyEvent, emptyWork, type Work } from "./AgentWork";
import { EmailCard, FindingsCard, QuestionsCard, ScanCard, ScoreCard } from "./cards";
import { SettingsDialog } from "./SettingsDialog";
import type { Assessment, Ev, Message, Status, Thread, ThreadItem } from "./types";

const ACCEPT = ".pdf,.docx,.pptx,.xlsx,.xlsm,.xls,.csv,.tsv,.txt,.md,.html,.htm";
const QUIET = new Set(["attached"]);

type Msg = Message & { pending?: boolean };

const IDEAS = [
  ["Run the sample assessment", "Run the large multi-format sample", "Assess cloudflare.com", "What should I ask my vendors?"],
  ["Run the large multi-format sample", "Assess microsoft.com", "Why does 'harvest now, decrypt later' matter?", "Assess google.com and gmail.com"],
];

function tidy(t: string) {
  return t.replace(/\*\*(.+?)\*\*/g, "$1").replace(/^#+\s*/gm, "").replace(/^\s*[*-]\s+/gm, "• ");
}
const workOf = (events: Ev[] = []): Work => events.reduce((w, e) => applyEvent(w, e), emptyWork());
const snapOf = (events: Ev[] = []): Assessment | null => {
  for (let i = events.length - 1; i >= 0; i--) if (events[i].type === "assessment") return events[i].data as Assessment;
  return null;
};

function ModelChip({ status, onClick }: { status: Status | null; onClick: () => void }) {
  const ok = status?.mode === "agent";
  return (
    <Tooltip title={!status ? "Connecting" : ok ? `Deep Agent on ${status.label} · ${status.model}${status.local ? ". Runs on this computer." : ""}` : `Built-in rules: ${status.reason}. Click to choose a model.`}>
      <ButtonBase onClick={onClick} sx={{ gap: 0.75, px: 1.25, py: 0.6, borderRadius: 99, fontSize: 12.5, fontWeight: 600,
        bgcolor: ok ? "var(--accent-soft)" : "var(--warn-soft)", color: ok ? "var(--accent-ink)" : "var(--warn)", maxWidth: 260 }}>
        <Box className={ok ? "status-dot" : undefined} sx={{ width: 7, height: 7, borderRadius: "50%", bgcolor: "currentColor", flexShrink: 0 }} />
        <span style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
          {!status ? "Connecting…" : ok ? `${status.label.split(" (")[0]} · ${status.model}` : "Built-in rules · choose a model"}
        </span>
      </ButtonBase>
    </Tooltip>
  );
}

export default function App() {
  const [status, setStatus] = useState<Status | null>(null);
  const [list, setList] = useState<ThreadItem[]>([]);
  const [tid, setTid] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [assessment, setAssessment] = useState<Assessment | null>(null);
  const [pending, setPending] = useState(false);
  const [uploads, setUploads] = useState<string[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [ideas, setIdeas] = useState(0);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [uploading, setUploading] = useState("");
  const abort = useRef<AbortController | null>(null);
  const end = useRef<HTMLDivElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const loadStatus = useCallback(() => api.status().then(setStatus).catch(() => setStatus(null)), []);
  const refreshList = useCallback(() => api.threads().then(setList).catch(() => undefined), []);
  useEffect(() => {
    loadStatus();
    refreshList();
    const t = setInterval(loadStatus, 30_000);
    return () => clearInterval(t);
  }, [loadStatus, refreshList]);
  useEffect(() => { if (msgs.length) end.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [msgs]);

  async function open(id: string) {
    abort.current?.abort();
    const t = await api.thread(id);
    setTid(t.id); setMsgs(t.messages); setAssessment(t.assessment); setPending(Boolean(t.pending)); setUploads(t.uploads); setError("");
    setBusy(false);
    if (t.run) void reattach(t);
  }
  /** The run keeps working on the server without the browser: pick it up where this screen left off. */
  async function reattach(t: Thread) {
    const last = t.messages[t.messages.length - 1];
    if (!t.run || !last) return;
    const seen = (last.events ?? []).reduce((n, e) => Math.max(n, typeof e.seq === "number" ? e.seq + 1 : n), 0);
    setBusy(true);
    setMsgs((m) => [...m.slice(0, -1), { ...m[m.length - 1], pending: true }]);
    const ctrl = new AbortController();
    abort.current = ctrl;
    try { await api.follow(t.id, t.run.id, seen, onEvent, ctrl.signal); } catch (err) { if (!ctrl.signal.aborted) setError((err as Error).message); }
    if (ctrl.signal.aborted) return;
    const fresh = await api.thread(t.id).catch(() => null);
    if (fresh) { setMsgs(fresh.messages); setAssessment(fresh.assessment); setPending(Boolean(fresh.pending)); }
    setBusy(false);
    refreshList();
  }
  // a run can outlive a dropped connection: if the stream ends while the server is still working, re-attach
  async function settle(id: string) {
    const t = await api.thread(id).catch(() => null);
    if (t?.run) return reattach(t);
    if (t) { setMsgs(t.messages); setAssessment(t.assessment); setPending(Boolean(t.pending)); }
  }
  async function stop() {
    if (tid) await api.stop(tid).catch(() => undefined);
  }
  function reset() {
    abort.current?.abort();
    setBusy(false);
    setTid(null); setMsgs([]); setAssessment(null); setPending(false); setUploads([]); setError(""); setInput("");
  }
  async function ensureThread() {
    if (tid) return tid;
    const { id } = await api.newThread();
    setTid(id);
    return id;
  }
  const onEvent = (e: Ev) => {
    if (QUIET.has(e.type)) return;
    if (e.type === "assessment") setAssessment(e.data as Assessment);
    if (e.type === "approval") setPending(true);
    if (e.type === "decision") setPending(false);
    setMsgs((m) => {
      const last = m[m.length - 1];
      return [...m.slice(0, -1), { ...last, events: [...(last.events ?? []), e] }];
    });
  };
  async function send(text?: string) {
    const prompt = (text ?? input).trim();
    if (!prompt || busy || pending) return;
    setError(""); setInput(""); setBusy(true);
    setMsgs((m) => [...m, { role: "user", text: prompt }, { role: "assistant", text: "", events: [], pending: true }]);
    const ctrl = new AbortController();
    abort.current = ctrl;
    let id = tid;
    try {
      id = await ensureThread();
      await api.chat(id, prompt, onEvent, ctrl.signal);
    } catch (err) {
      if (!ctrl.signal.aborted) setError((err as Error).message);
    }
    if (ctrl.signal.aborted) return;
    setMsgs((m) => [...m.slice(0, -1), { ...m[m.length - 1], pending: false }]);
    setBusy(false);
    refreshList();
    if (id) void settle(id);
  }
  async function decide(d: { decision: string; subject?: string; body?: string; comment?: string }) {
    if (!tid) return;
    setBusy(true); setPending(false);
    setMsgs((m) => [...m.slice(0, -1), { ...m[m.length - 1], pending: true }]);
    try { await api.decide(tid, d, onEvent); } catch (err) { setError((err as Error).message); } finally {
      setMsgs((m) => [...m.slice(0, -1), { ...m[m.length - 1], pending: false }]);
      setBusy(false);
      refreshList();
      void settle(tid);
    }
  }
  async function attach(files: FileList | null) {
    if (!files?.length) return;
    try {
      const id = await ensureThread();
      const list = Array.from(files);
      const r = await api.upload(id, list, (name, i) => setUploading(`Uploading ${name}${list.length > 1 ? ` (${i + 1} of ${list.length})` : ""}…`));
      setUploads(r.uploads);
    } catch (err) { setError((err as Error).message); }
    setUploading("");
    if (fileRef.current) fileRef.current.value = "";
  }

  const lastWithAssessment = (() => { for (let i = msgs.length - 1; i >= 0; i--) if (snapOf(msgs[i].events)) return i; return -1; })();
  const home = msgs.length === 0;

  const fileInput = <input ref={fileRef} type="file" multiple hidden accept={ACCEPT} onChange={(e) => attach(e.target.files)} />;
  const uploadChips = (uploads.length > 0 || uploading) && (
    <Stack direction="row" spacing={0.75} sx={{ flexWrap: "wrap", rowGap: 0.75 }}>
      {uploads.map((u) => <Chip key={u} size="small" icon={<DescriptionOutlinedIcon sx={{ fontSize: 15 }} />} label={u} sx={{ bgcolor: "var(--bg-pill)" }} />)}
      {uploading && <Chip size="small" label={uploading} sx={{ bgcolor: "var(--accent-soft)", color: "var(--accent-ink)" }} />}
    </Stack>
  );

  return (
    <Stack sx={{ height: "100%" }}>
      {/* ---------------- top bar ---------------- */}
      <Stack direction="row" alignItems="center" spacing={2} sx={{ height: 64, px: { xs: 2, md: 3 }, bgcolor: "var(--bg-surface)", borderBottom: "1px solid var(--border-subtle)", flexShrink: 0, zIndex: 2 }}>
        <ButtonBase onClick={reset} sx={{ gap: 1.25, borderRadius: 2 }}>
          <Box sx={{ width: 30, height: 30, bgcolor: "var(--accent)", color: "#fff", display: "grid", placeItems: "center", fontWeight: 800, borderRadius: "9px", fontSize: 16 }}>Q</Box>
          <Typography sx={{ fontWeight: 700, fontSize: 16.5, letterSpacing: "-0.02em" }}>Quantum Vendor Check</Typography>
        </ButtonBase>
        <Box sx={{ flex: 1 }} />
        <ModelChip status={status} onClick={() => setSettingsOpen(true)} />
        <Tooltip title="AI model settings"><IconButton onClick={() => setSettingsOpen(true)} aria-label="AI model settings"><TuneRoundedIcon fontSize="small" /></IconButton></Tooltip>
        {!home && <Button variant="contained" size="small" startIcon={<AddRoundedIcon />} onClick={reset} disabled={busy}>New</Button>}
      </Stack>

      <Stack direction="row" sx={{ flex: 1, minHeight: 0 }}>
        {/* ---------------- history ---------------- */}
        <Box sx={{ width: 260, flexShrink: 0, borderRight: "1px solid var(--border-subtle)", bgcolor: "var(--bg-surface)", display: { xs: "none", md: "flex" }, flexDirection: "column" }}>
          <Typography sx={{ fontSize: 12, fontWeight: 700, color: "var(--text-muted)", px: 2.25, pt: 2, pb: 1, letterSpacing: "0.02em" }}>Your assessments</Typography>
          <Box sx={{ flex: 1, overflow: "auto", px: 1.25 }}>
            {list.length === 0 && <Typography sx={{ fontSize: 13, color: "var(--text-muted)", px: 1 }}>None yet. Start one on the right.</Typography>}
            {list.map((t) => (
              <ButtonBase key={t.id} onClick={() => open(t.id)} sx={{ width: "100%", justifyContent: "space-between", textAlign: "left", px: 1.25, py: 1, borderRadius: "10px", gap: 1, mb: 0.25,
                bgcolor: t.id === tid ? "var(--accent-soft)" : "transparent", "&:hover": { bgcolor: t.id === tid ? "var(--accent-soft)" : "var(--bg-muted)" } }}>
                <Typography sx={{ fontSize: 13.5, fontWeight: t.id === tid ? 600 : 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", flex: 1 }}>{t.title}</Typography>
                {t.running && <Tooltip title="Still working in the background"><Box className="status-dot" sx={{ width: 7, height: 7, borderRadius: "50%", bgcolor: "var(--accent)", color: "var(--accent)", flexShrink: 0 }} /></Tooltip>}
                {t.score != null && <Box sx={{ fontSize: 11.5, fontWeight: 700, px: 0.9, py: 0.2, borderRadius: 99, bgcolor: "var(--bg-pill)", color: "var(--text-secondary)" }}>{t.score} · {t.grade}</Box>}
              </ButtonBase>
            ))}
          </Box>
        </Box>

        {/* ---------------- main ---------------- */}
        <Stack sx={{ flex: 1, minWidth: 0, position: "relative" }}>
          {home ? (
            <Box sx={{ flex: 1, overflow: "auto", position: "relative" }}>
              <div className="beams"><i /><i /><i /><i /></div>
              <Box sx={{ position: "relative", maxWidth: 820, mx: "auto", px: { xs: 2, sm: 3 }, pt: { xs: 6, md: 11 }, pb: 6, textAlign: "center" }}>
                <Box sx={{ display: "inline-flex", alignItems: "center", gap: 1, px: 1.5, py: 0.5, borderRadius: 99, bgcolor: "var(--bg-surface)", boxShadow: "var(--shadow-card)", fontSize: 13, fontWeight: 600, color: "var(--accent-ink)" }}>
                  <Box sx={{ width: 7, height: 7, borderRadius: "50%", bgcolor: "var(--accent)" }} /> NSA, Dec 2026: “immediately accelerate” the move to post-quantum
                </Box>
                <Typography variant="h3" sx={{ mt: 2.5, fontSize: { xs: 36, md: 52 } }}>Name a vendor. Agents check its<br />post-quantum readiness.</Typography>
                <Typography sx={{ mt: 2, color: "text.secondary", fontSize: 17, maxWidth: 620, mx: "auto" }}>
                  Live scan of its websites and mail, the 31 official NSA · CISA · ASD questions answered from its documents, contradictions flagged, and a follow-up you approve.
                </Typography>

                <Box sx={{ mt: 4.5, textAlign: "left", bgcolor: "var(--bg-surface)", borderRadius: "20px", boxShadow: "var(--shadow-prompt)", border: "1px solid var(--border-subtle)", p: 2,
                  "&:focus-within": { borderColor: "var(--accent)" } }}>
                  <InputBase fullWidth multiline minRows={3} maxRows={8} value={input} onChange={(e) => setInput(e.target.value)} autoFocus
                    placeholder="Describe the vendor to assess, e.g. “Assess acme.com and api.acme.com. Their PQC statement is attached.”"
                    onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }}
                    sx={{ fontSize: 16.5, px: 0.5 }} inputProps={{ "aria-label": "Describe the vendor to assess" }} />
                  {uploadChips && <Box sx={{ mt: 1 }}>{uploadChips}</Box>}
                  <Stack direction="row" alignItems="center" spacing={1} sx={{ mt: 1.5 }}>
                    <Button size="small" startIcon={<AttachFileRoundedIcon sx={{ fontSize: 17 }} />} onClick={() => fileRef.current?.click()} sx={{ bgcolor: "var(--bg-pill)", "&:hover": { bgcolor: "var(--border-subtle)" } }}>
                      Attach documents
                    </Button>
                    {fileInput}
                    <Box sx={{ flex: 1 }} />
                    <Button variant="contained" endIcon={<ArrowForwardRoundedIcon />} disabled={!input.trim() || busy} onClick={() => send()} sx={{ minHeight: 44, px: 2.5, fontSize: 15 }}>
                      Assess vendor
                    </Button>
                  </Stack>
                </Box>
                {error && <Typography sx={{ fontSize: 13, color: "var(--bad)", mt: 1.5 }}>{error}</Typography>}
                <Typography sx={{ fontSize: 12, color: "var(--text-muted)", mt: 1.25 }}>
                  Reads PDF, Word, PowerPoint, Excel (every sheet), CSV and text, including very large files. AI can make mistakes: check important information.
                </Typography>

                <Stack direction="row" spacing={1} justifyContent="center" sx={{ mt: 2.5, flexWrap: "wrap", rowGap: 1 }}>
                  {IDEAS[ideas].map((q) => (
                    <ButtonBase key={q} onClick={() => send(q === "What should I ask my vendors?" ? "What do the official post-quantum vendor questions cover, and why do they matter?" : q)}
                      sx={{ px: 1.75, py: 0.9, borderRadius: 99, bgcolor: "var(--bg-pill)", fontSize: 13.5, fontWeight: 500, "&:hover": { bgcolor: "var(--accent-soft)", color: "var(--accent-ink)" } }}>
                      {q}
                    </ButtonBase>
                  ))}
                  <IconButton aria-label="More ideas" onClick={() => setIdeas((i) => (i + 1) % IDEAS.length)} sx={{ bgcolor: "var(--bg-pill)", borderRadius: 99 }}><RefreshRoundedIcon fontSize="small" /></IconButton>
                </Stack>
              </Box>
            </Box>
          ) : (
            <>
              <Box sx={{ flex: 1, overflow: "auto" }}>
                <Box sx={{ maxWidth: 880, mx: "auto", px: { xs: 2, sm: 3 }, py: 3 }}>
                  <Stack spacing={2.5}>
                    {msgs.map((m, i) => {
                      if (m.role === "user")
                        return (
                          <Box key={i} className="msg-in" sx={{ alignSelf: "flex-end", maxWidth: "80%", bgcolor: "var(--accent)", color: "#fff", borderRadius: "18px 18px 4px 18px", px: 2, py: 1.25, fontSize: 14.5, whiteSpace: "pre-wrap", fontWeight: 500 }}>
                            {m.text}
                          </Box>
                        );
                      const w = workOf(m.events);
                      const shown = answerText(w) || m.text;
                      const a = i === lastWithAssessment ? assessment ?? snapOf(m.events) : snapOf(m.events);
                      return (
                        <Box key={i} className="msg-in">
                          <AgentWork w={w} />
                          {shown && (
                            <Box sx={{ bgcolor: "var(--bg-surface)", borderRadius: "4px 18px 18px 18px", boxShadow: "var(--shadow-card)", border: "1px solid var(--border-subtle)", px: 2, py: 1.5, mt: 1 }}>
                              <Typography sx={{ fontSize: 14.5, lineHeight: 1.65, whiteSpace: "pre-wrap" }}>{tidy(shown)}{m.pending && <span className="caret" />}</Typography>
                            </Box>
                          )}
                          {m.pending && !shown && !w.runId && <Box className="typing"><i /><i /><i /></Box>}
                          {a && tid && (
                            <>
                              {a.score && <ScoreCard a={a} threadId={tid} />}
                              {a.email && <EmailCard a={a} threadId={tid} pending={pending && i === msgs.length - 1} onDecide={decide} />}
                              {a.findings && <FindingsCard findings={a.findings} />}
                              {a.scan && <ScanCard a={a} />}
                              {Object.keys(a.answers).length > 0 && <QuestionsCard a={a} />}
                            </>
                          )}
                        </Box>
                      );
                    })}
                    <div ref={end} />
                  </Stack>
                </Box>
              </Box>
              <Box sx={{ px: { xs: 2, sm: 3 }, pb: 2, pt: 1, flexShrink: 0 }}>
                <Box sx={{ maxWidth: 880, mx: "auto" }}>
                  {error && <Typography sx={{ fontSize: 13, color: "var(--bad)", mb: 1 }}>{error}</Typography>}
                  {uploadChips && <Box sx={{ mb: 1 }}>{uploadChips}</Box>}
                  <Stack direction="row" alignItems="flex-end" sx={{ bgcolor: "var(--bg-surface)", borderRadius: "16px", border: "1px solid var(--border-subtle)", boxShadow: "var(--shadow-card)", pl: 0.75, pr: 0.75, py: 0.75,
                    "&:focus-within": { borderColor: "var(--accent)", boxShadow: "var(--shadow-prompt)" } }}>
                    <Tooltip title="Attach vendor documents"><IconButton onClick={() => fileRef.current?.click()} aria-label="Attach documents" disabled={busy}><AttachFileRoundedIcon fontSize="small" /></IconButton></Tooltip>
                    {fileInput}
                    <InputBase fullWidth multiline maxRows={6} value={input} onChange={(e) => setInput(e.target.value)} disabled={pending}
                      placeholder={pending ? "Decide on the follow-up email above to continue…" : "Ask about this vendor, or assess another one"}
                      onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(); } }}
                      sx={{ fontSize: 15, py: 0.9, px: 0.75 }} inputProps={{ "aria-label": "Message" }} />
                    <IconButton aria-label={busy ? "Stop the agent" : "Send"} title={busy ? "Stop the agent (work done so far is kept)" : undefined} onClick={() => (busy ? void stop() : void send())} disabled={!busy && (!input.trim() || pending)}
                      sx={{ bgcolor: "var(--accent)", color: "#fff", width: 40, height: 40, borderRadius: "12px", "&:hover": { bgcolor: "var(--accent-ink)" }, "&.Mui-disabled": { bgcolor: "var(--bg-pill)", color: "var(--text-muted)" } }}>
                      {busy ? <StopRoundedIcon fontSize="small" /> : <ArrowUpwardRoundedIcon fontSize="small" />}
                    </IconButton>
                  </Stack>
                  <Typography sx={{ fontSize: 11.5, color: "var(--text-muted)", mt: 0.75, textAlign: "center" }}>
                    Quantum Vendor Check is AI and can make mistakes. Check important information. Nothing is ever sent to a vendor automatically.
                    {busy && " Long runs keep going if you close this page."}
                  </Typography>
                </Box>
              </Box>
            </>
          )}
        </Stack>
      </Stack>
      <SettingsDialog open={settingsOpen} onClose={() => setSettingsOpen(false)} onSaved={loadStatus} />
    </Stack>
  );
}
