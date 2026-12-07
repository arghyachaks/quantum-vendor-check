import { useEffect, useState, type ReactNode } from "react";
import { Box, Button, Chip, Stack, Table, TableBody, TableCell, TableHead, TableRow, TextField, Typography } from "@mui/material";
import CheckRoundedIcon from "@mui/icons-material/CheckRounded";
import CloseRoundedIcon from "@mui/icons-material/CloseRounded";
import RemoveRoundedIcon from "@mui/icons-material/RemoveRounded";
import ExpandMoreRoundedIcon from "@mui/icons-material/ExpandMoreRounded";
import DownloadRoundedIcon from "@mui/icons-material/DownloadRounded";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import type { Answer, Assessment, Finding } from "./types";

const mono = { fontSize: 13, fontWeight: 700, letterSpacing: "-0.005em", color: "var(--text-primary)" } as const;

export function Card({ title, right, children }: { title: string; right?: ReactNode; children: ReactNode }) {
  return (
    <Box className="msg-in" sx={{ border: "1px solid var(--border-subtle)", borderRadius: "16px", bgcolor: "var(--bg-surface)", mt: 1.5, boxShadow: "var(--shadow-card)", overflow: "hidden" }}>
      <Stack direction="row" alignItems="center" justifyContent="space-between" sx={{ px: 2, py: 1.1, borderBottom: "1px solid var(--border-subtle)" }}>
        <Typography sx={mono}>{title}</Typography>
        {right}
      </Stack>
      <Box sx={{ px: 2, py: 1.75 }}>{children}</Box>
    </Box>
  );
}

/** Shown on every result and in every PDF: the work is AI-generated and must be checked. */
export function AiNotice({ text }: { text?: string }) {
  return (
    <Stack direction="row" spacing={0.75} alignItems="center" sx={{ mt: 1.5, pt: 1.25, borderTop: "1px dashed var(--border-subtle)" }}>
      <InfoOutlinedIcon sx={{ fontSize: 14, color: "var(--warn)" }} />
      <Typography sx={{ fontSize: 11.5, color: "text.secondary" }}>
        {text ?? "AI-generated: it can make mistakes. Check the quoted evidence before relying on it or sending anything to the vendor."}
      </Typography>
    </Stack>
  );
}

const tone = (v: number) => (v >= 65 ? "var(--ok)" : v >= 35 ? "var(--accent)" : "var(--bad)");

export function ScoreCard({ a, threadId }: { a: Assessment; threadId: string }) {
  const s = a.score!;
  const R = 52, C = 2 * Math.PI * R;
  const names: Record<string, string> = Object.fromEntries(a.questions.phases.map((p) => [p.id, p.name.split(" ")[0]]));
  const bar = (label: string, v: number) => (
    <Stack key={label} direction="row" alignItems="center" spacing={1.25}>
      <Typography sx={{ fontSize: 12.5, width: 112, color: "text.secondary" }}>{label}</Typography>
      <Box sx={{ flex: 1, height: 8, bgcolor: "var(--bg-muted)", borderRadius: 99, overflow: "hidden" }}>
        <Box sx={{ width: `${v}%`, height: "100%", bgcolor: "var(--accent)", borderRadius: 99, transition: "width .6s" }} />
      </Box>
      <Typography sx={{ fontSize: 12, width: 34, textAlign: "right", fontFamily: "var(--font-mono)" }}>{v}%</Typography>
    </Stack>
  );
  return (
    <Card
      title={`Readiness · ${a.vendor.name}`}
      right={<Button size="small" variant="outlined" href={`/api/threads/${threadId}/report.pdf`} startIcon={<DownloadRoundedIcon sx={{ fontSize: 16 }} />}>PDF report</Button>}
    >
      <Stack direction={{ xs: "column", sm: "row" }} spacing={3} alignItems="center">
        <Box sx={{ position: "relative", width: 128, height: 128, flexShrink: 0 }}>
          <svg width="128" height="128" viewBox="0 0 128 128" role="img" aria-label={`Score ${s.score} of 100`}>
            <circle cx="64" cy="64" r={R} fill="none" stroke="var(--bg-muted)" strokeWidth="10" />
            <circle cx="64" cy="64" r={R} fill="none" stroke={tone(s.score)} strokeWidth="10" strokeLinecap="round" strokeDasharray={C} strokeDashoffset={C * (1 - s.score / 100)} transform="rotate(-90 64 64)" />
          </svg>
          <Stack sx={{ position: "absolute", inset: 0 }} alignItems="center" justifyContent="center">
            <Typography sx={{ fontSize: 40, fontWeight: 800, letterSpacing: "-0.03em", lineHeight: 1 }}>{s.score}</Typography>
            <Typography sx={{ fontSize: 11, color: "text.secondary" }}>of 100</Typography>
          </Stack>
        </Box>
        <Stack spacing={0.75} sx={{ flex: 1, width: "100%" }}>
          <Typography sx={{ fontSize: 22, fontWeight: 700, letterSpacing: "-0.02em", color: tone(s.score) }}>Grade {s.grade} · {s.label}</Typography>
          {bar("Documents", s.documents)}
          {s.observed != null && bar("Observed (scan)", s.observed)}
          {Object.entries(s.phases).map(([k, v]) => bar(names[k] ?? k, v))}
          <Typography sx={{ fontSize: 12, color: "text.secondary" }}>
            {s.counts.answered} answered · {s.counts.partial} partial · {s.counts.not_answered} open{s.penalty ? ` · −${s.penalty} for contradictions` : ""}
          </Typography>
        </Stack>
      </Stack>
      <AiNotice />
    </Card>
  );
}

const sev: Record<Finding["severity"], { c: string; bg: string }> = {
  high: { c: "var(--bad)", bg: "var(--bad-soft)" },
  medium: { c: "var(--warn)", bg: "var(--warn-soft)" },
  info: { c: "var(--info)", bg: "var(--info-soft)" },
};

export function FindingsCard({ findings }: { findings: Finding[] }) {
  if (!findings.length) return <Card title="Findings"><Typography variant="body2">No gaps found.</Typography></Card>;
  return (
    <Card title={`Findings · ${findings.length}`}>
      <Stack spacing={1.25}>
        {findings.map((f, i) => (
          <Box key={i} sx={{ borderLeft: `3px solid ${sev[f.severity].c}`, pl: 1.25 }}>
            <Stack direction="row" spacing={1} alignItems="center">
              <Box component="span" sx={{ fontSize: 11, fontWeight: 700, px: 1, py: 0.2, borderRadius: 99, bgcolor: sev[f.severity].bg, color: sev[f.severity].c, textTransform: "uppercase" }}>{f.severity}</Box>
              <Typography sx={{ fontSize: 13.5, fontWeight: 600 }}>{f.title}</Typography>
            </Stack>
            <Typography sx={{ fontSize: 13, color: "text.secondary", mt: 0.25 }}>{f.detail}</Typography>
            {f.evidence.map((e, j) => (
              <Typography key={j} sx={{ fontSize: 12, mt: 0.25 }}>
                <i>“{e.quote}”</i> <Box component="span" sx={{ color: "var(--text-muted)" }}>— {e.ref}</Box>
              </Typography>
            ))}
          </Box>
        ))}
      </Stack>
    </Card>
  );
}

export function ScanCard({ a }: { a: Assessment }) {
  const eps = a.scan?.endpoints ?? [];
  return (
    <Card title={`Live scan${a.recorded ? " · recorded sample" : ""}`}>
      {eps.length === 0 ? (
        <Typography variant="body2" color="text.secondary">No endpoints were scanned.</Typography>
      ) : (
        <Box sx={{ overflowX: "auto" }}>
          <Table size="small">
            <TableHead><TableRow><TableCell>Endpoint</TableCell><TableCell>Type</TableCell><TableCell>TLS</TableCell><TableCell>Post-quantum key exchange</TableCell><TableCell>Certificate</TableCell></TableRow></TableHead>
            <TableBody>
              {eps.map((e) => (
                <TableRow key={e.kind + e.host}>
                  <TableCell sx={{ fontFamily: "var(--font-mono)", fontSize: 12 }}>{e.host}</TableCell>
                  <TableCell>{e.kind}</TableCell>
                  <TableCell>{e.tls_version || "–"}</TableCell>
                  <TableCell>
                    {!e.reachable ? <Typography sx={{ fontSize: 13, color: "var(--text-muted)" }}>not reachable</Typography>
                      : e.pq_key_exchange ? <Chip size="small" label={`Yes · ${e.pq_groups.join(", ")}`} sx={{ bgcolor: "var(--ok-soft)", color: "var(--ok)" }} />
                        : <Chip size="small" label="No · classical only" sx={{ bgcolor: "var(--bad-soft)", color: "var(--bad)" }} />}
                  </TableCell>
                  <TableCell sx={{ fontSize: 12 }}>{e.certificate.signature_algorithm || "–"}{e.certificate.key_type ? ` (${e.certificate.key_type})` : ""}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </Box>
      )}
    </Card>
  );
}

const icon = (s?: Answer["status"]) =>
  s === "answered" ? <CheckRoundedIcon sx={{ fontSize: 15, color: "var(--ok)" }} />
    : s === "partial" ? <RemoveRoundedIcon sx={{ fontSize: 15, color: "var(--warn)" }} />
      : s === "not_answered" ? <CloseRoundedIcon sx={{ fontSize: 15, color: "var(--bad)" }} />
        : <Box sx={{ width: 15, height: 15 }} />;

export function QuestionsCard({ a }: { a: Assessment }) {
  const [open, setOpen] = useState<string | null>(null);
  const answered = Object.values(a.answers).filter((x) => x.status === "answered").length;
  return (
    <Card title={`Official questions · ${answered}/31 answered`}>
      <Stack spacing={1.5}>
        {a.questions.phases.map((p) => (
          <Box key={p.id}>
            <Typography sx={{ fontSize: 15, fontWeight: 700, mb: 0.5 }}>{p.name}</Typography>
            {p.questions.map((q) => {
              const x = a.answers[q.id];
              const isOpen = open === q.id;
              return (
                <Box key={q.id} sx={{ borderTop: "1px solid var(--border-subtle)" }}>
                  <Stack component="button" type="button" direction="row" spacing={1} alignItems="flex-start" onClick={() => setOpen(isOpen ? null : q.id)}
                    aria-expanded={isOpen} sx={{ all: "unset", cursor: "pointer", display: "flex", width: "100%", py: 0.6, "&:focus-visible": { outline: "2px solid var(--accent)" } }}>
                    <Box sx={{ pt: 0.25 }}>{icon(x?.status)}</Box>
                    <Typography sx={{ fontFamily: "var(--font-mono)", fontSize: 11.5, color: "var(--text-muted)", width: 30, pt: 0.2 }}>{q.id}{q.critical ? "*" : ""}</Typography>
                    <Typography sx={{ fontSize: 13, flex: 1 }}>{q.text}</Typography>
                    {x && <ExpandMoreRoundedIcon sx={{ fontSize: 16, color: "var(--text-muted)", transform: isOpen ? "rotate(180deg)" : "none" }} />}
                  </Stack>
                  {isOpen && x && (
                    <Box sx={{ pl: 6, pb: 1 }}>
                      <Typography sx={{ fontSize: 13 }}>{x.answer}</Typography>
                      {x.evidence.map((e, j) => (
                        <Typography key={j} sx={{ fontSize: 12, mt: 0.25 }}><i>“{e.quote}”</i> <Box component="span" sx={{ color: "var(--text-muted)" }}>— {e.ref}</Box></Typography>
                      ))}
                    </Box>
                  )}
                </Box>
              );
            })}
          </Box>
        ))}
        <Typography sx={{ fontSize: 11.5, color: "var(--text-muted)" }}>* priority question in the official guidance</Typography>
      </Stack>
      <AiNotice text="Answers are drafted by AI from the vendor's documents and can be wrong. Open the cited page, slide or sheet to confirm." />
    </Card>
  );
}

export function EmailCard({ a, threadId, pending, onDecide }: { a: Assessment; threadId: string; pending: boolean; onDecide: (d: { decision: string; subject?: string; body?: string; comment?: string }) => void }) {
  const e = a.email!;
  const [subject, setSubject] = useState(e.subject);
  const [body, setBody] = useState(e.body);
  const [busy, setBusy] = useState(false);
  useEffect(() => { setSubject(e.subject); setBody(e.body); }, [e.subject, e.body]);
  if (e.status === "approved")
    return (
      <Card title="Follow-up email · approved" right={<Button size="small" variant="contained" href={`/api/threads/${threadId}/email.eml`} startIcon={<DownloadRoundedIcon sx={{ fontSize: 16 }} />}>Download .eml</Button>}>
        <Typography sx={{ fontSize: 13, color: "text.secondary", mb: 1 }}>Approved by you. Not sent automatically: open the .eml in your mail client to send it.</Typography>
        <Typography sx={{ fontSize: 13, fontWeight: 600 }}>{e.subject}</Typography>
        <Typography sx={{ fontSize: 13, whiteSpace: "pre-wrap", mt: 0.5, maxHeight: 220, overflow: "auto" }}>{e.body}</Typography>
      </Card>
    );
  if (e.status === "rejected") return <Card title="Follow-up email · rejected"><Typography variant="body2">Rejected. Nothing will be sent.</Typography></Card>;
  if (!pending) return null;
  const edited = subject !== e.subject || body !== e.body;
  const go = (decision: string) => { setBusy(true); onDecide(decision === "reject" ? { decision } : { decision: edited ? "edit" : "approve", subject, body }); };
  return (
    <Box className="msg-in" sx={{ border: "2px solid var(--accent)", borderRadius: "16px", mt: 1.5, bgcolor: "var(--bg-surface)", boxShadow: "var(--shadow-prompt)", overflow: "hidden" }}>
      <Stack direction="row" alignItems="center" spacing={1} sx={{ px: 2, py: 1.1, bgcolor: "var(--accent-soft)" }}>
        <Box className="status-dot" sx={{ width: 7, height: 7, borderRadius: "50%", bgcolor: "var(--accent)", color: "var(--accent)" }} />
        <Typography sx={{ ...mono, color: "var(--accent-ink)" }}>Your decision: follow-up email to the vendor</Typography>
      </Stack>
      <Stack spacing={1.25} sx={{ p: 1.75 }}>
        <Typography sx={{ fontSize: 13, color: "text.secondary" }}>The agent paused here. This email was drafted by AI and can contain mistakes: review and edit it. Nothing is sent automatically, even after approval.</Typography>
        <TextField label="Subject" size="small" value={subject} onChange={(ev) => setSubject(ev.target.value)} fullWidth />
        <TextField label="Message" value={body} onChange={(ev) => setBody(ev.target.value)} fullWidth multiline minRows={8} maxRows={18}
          slotProps={{ input: { sx: { fontSize: 13.5 } } }} />
        <Stack direction="row" spacing={1}>
          <Button variant="contained" disabled={busy} onClick={() => go("approve")}>{edited ? "Approve with my edits" : "Approve"}</Button>
          <Button variant="outlined" disabled={busy} onClick={() => go("reject")}>Reject</Button>
        </Stack>
      </Stack>
    </Box>
  );
}
