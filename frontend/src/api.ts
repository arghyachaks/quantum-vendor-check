import type { Ev, Settings, Status, Thread, ThreadItem } from "./types";

async function json<T>(r: Response): Promise<T> {
  const body = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((body as { error?: string }).error || r.statusText);
  return body as T;
}

async function stream(url: string, payload: unknown, onEvent: (e: Ev) => void, signal?: AbortSignal) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload), signal });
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
  upload: (id: string, files: File[]) => {
    const fd = new FormData();
    files.forEach((f) => fd.append("files", f, f.name));
    return fetch(`/api/threads/${id}/uploads`, { method: "POST", body: fd }).then((r) => json<{ added: string[]; uploads: string[] }>(r));
  },
  chat: (id: string, prompt: string, onEvent: (e: Ev) => void, signal?: AbortSignal) => stream(`/api/threads/${id}/chat`, { prompt }, onEvent, signal),
  decide: (id: string, body: { decision: string; subject?: string; body?: string; comment?: string }, onEvent: (e: Ev) => void) =>
    stream(`/api/threads/${id}/decide`, body, onEvent),
};
