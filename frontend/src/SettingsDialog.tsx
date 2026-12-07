import { useEffect, useState, type ChangeEvent } from "react";
import { Alert, Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack, TextField, Typography } from "@mui/material";
import { api } from "./api";
import type { Settings } from "./types";

const HINT: Record<string, string> = {
  ollama: "Runs on this computer. Pull the model first: ollama pull <model>. From Docker the URL is http://host.docker.internal:11434.",
  openai: "Uses the OpenAI API. Vendor documents are sent to OpenAI for analysis.",
  azure_openai: "Model = your deployment name. Endpoint = https://<resource>.openai.azure.com",
  anthropic: "Uses the Anthropic API (Claude). Vendor documents are sent to Anthropic for analysis.",
  google_genai: "Uses Google AI Studio (Gemini). Vendor documents are sent to Google for analysis.",
  openai_compatible: "Any server with an OpenAI-style /v1 API: vLLM, LM Studio, llama.cpp server…",
};

export function SettingsDialog({ open, onClose, onSaved }: { open: boolean; onClose: () => void; onSaved: () => void }) {
  const [s, setS] = useState<Settings | null>(null);
  const [form, setForm] = useState({ provider: "ollama", model: "", base_url: "", api_version: "", api_key: "" });
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!open) return;
    setMsg(null);
    api.settings().then((x) => { setS(x); setForm({ provider: x.provider, model: x.model, base_url: x.base_url, api_version: x.api_version, api_key: "" }); });
  }, [open]);

  if (!s) return null;
  const p = s.providers[form.provider];
  const changedProvider = form.provider !== s.provider;
  const set = (k: keyof typeof form) => (e: ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const pick = (provider: string) => {
    const d = s.providers[provider];
    setForm({ provider, model: provider === s.provider ? s.model : d.model, base_url: provider === s.provider ? s.base_url : d.base_url, api_version: form.api_version || "2024-10-21", api_key: "" });
    setMsg(null);
  };
  const run = async (fn: () => Promise<void>) => { setBusy(true); setMsg(null); try { await fn(); } catch (e) { setMsg({ ok: false, text: (e as Error).message }); } finally { setBusy(false); } };

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle sx={{ fontWeight: 700, pb: 0.5 }}>AI model</DialogTitle>
      <DialogContent>
        <Typography sx={{ fontSize: 13.5, color: "text.secondary", mb: 2 }}>
          The supervisor agent, its sub-agents and the document analysis all use this model.
        </Typography>
        <Stack spacing={2}>
          <TextField select label="Provider" value={form.provider} onChange={(e) => pick(e.target.value)} fullWidth>
            {Object.entries(s.providers).map(([k, v]) => <MenuItem key={k} value={k}>{v.label}</MenuItem>)}
          </TextField>
          <Box sx={{ fontSize: 12.5, color: "text.secondary", bgcolor: "var(--bg-muted)", borderRadius: "10px", px: 1.5, py: 1 }}>{HINT[form.provider]}</Box>
          <TextField label={form.provider === "azure_openai" ? "Deployment name" : "Model"} value={form.model} onChange={set("model")} fullWidth />
          {(form.provider === "ollama" || form.provider === "azure_openai" || form.provider === "openai_compatible") && (
            <TextField label={form.provider === "azure_openai" ? "Endpoint" : "Server URL"} value={form.base_url} onChange={set("base_url")} fullWidth />
          )}
          {form.provider === "azure_openai" && <TextField label="API version" value={form.api_version} onChange={set("api_version")} fullWidth />}
          {(p?.needs_key || form.provider === "openai_compatible") && (
            <TextField label="API key" type="password" value={form.api_key} onChange={set("api_key")} fullWidth autoComplete="off"
              placeholder={s.has_key && !changedProvider ? "Saved. Leave empty to keep it" : ""}
              helperText="Stored only on this computer (data/settings.json). Never shown again." />
          )}
          {msg && <Alert severity={msg.ok ? "success" : "error"} sx={{ borderRadius: "12px" }}>{msg.text}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2.5 }}>
        <Button variant="outlined" disabled={busy} onClick={() => run(async () => {
          const r = await api.testSettings(form);
          setMsg(r.ok ? { ok: true, text: `Connected. The model replied: “${r.reply}”` } : { ok: false, text: r.error ?? "Test failed" });
        })}>Test connection</Button>
        <Box sx={{ flex: 1 }} />
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={busy || !form.model} onClick={() => run(async () => { await api.saveSettings(form); onSaved(); onClose(); })}>Save</Button>
      </DialogActions>
    </Dialog>
  );
}
