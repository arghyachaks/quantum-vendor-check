import type { Ev, Settings, Status, Thread, ThreadItem } from "./types";

async function json<T>(r: Response): Promise<T> {
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((body as { error?: string }).error || r.statusText);
  return body as T;
}

async function stream(url: string, payload: unknown, onEvent: (e: Ev) => void, signal?: AbortSignal) {
  const r = await fetch(url, payload === undefined ? { signal } : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal });
  if (!r.ok || !r.body) throw new Error(((await r.json().catch(() => ({}))) as { error?: string }).error || r.statusText);
  const reader = r.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i: number;
    while ((i = buf.indexOf("\n")) >= 0) {
      const ln = buf.slice(0, i).trim();
      buf = buf.slice(i + 1);
      if (ln) onEvent(JSON.parse(ln));
    }
  }
}

export const api = {
  status: () => fetch("/api/status").then((r) => json<Status>(r)),
  settings: () => fetch("/api/settings").then((r) => json<Settings>(r)),
  saveSettings: (body: Record<string, string>) =>
    fetch("/api/settings", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => json<Settings>(r)),
  testSettings: (body: Record<string, string>) =>
    fetch("/api/settings/test", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((r) => json<{ ok: boolean; reply?: string; error?: string }>(r)),
  threads: () => fetch("/api/threads").then((r) => json<ThreadItem[]>(r)),
  thread: (id: string) => fetch(`/api/threads/${id}`).then((r) => json<Thread>(r)),
  newThread: () => fetch("/api/threads", { method: "POST", body: "{}" }).then((r) => json<{ id: string }>(r)),
  /** One file at a time as the raw body: the server streams it to disk, so large documents are fine. */
  upload: async (id: string, files: File[], onFile?: (name: string, i: number) => void) => {
    let out = { added: [] as string[], uploads: [] as string[] };
    for (let i = 0; i < files.length; i++) {
      onFile?.(files[i].name, i);
      const r = await fetch(`/api/threads/${id}/files?name=${encodeURIComponent(files[i].name)}`, { method: "POST", body: files[i] });
      const j = await json<{ added: string[]; uploads: string[] }>(r);
      out = { added: [...out.added, ...j.added], uploads: j.uploads };
    }
    return out;
  },
  /** Re-attach to a run that is still working (after a refresh, or from another device). */
  follow: (id: string, run: string, after: number, onEvent: (e: Ev) => void, signal?: AbortSignal) =>
    stream(`/api/threads/${id}/runs/${run}/events?after=${after}`, undefined, onEvent, signal),
  stop: (id: string) => fetch(`/api/threads/${id}/stop`, { method: "POST", body: "{}" }).then((r) => json<{ stopped: boolean }>(r)),
  chat: (id: string, prompt: string, onEvent: (e: Ev) => void, signal?: AbortSignal) => stream(`/api/threads/${id}/chat`, { prompt }, onEvent, signal),
  decide: (id: string, body: { decision: string; subject?: string; body?: string; comment?: string }, onEvent: (e: Ev) => void) =>
    stream(`/api/threads/${id}/decide`, body, onEvent),
};
