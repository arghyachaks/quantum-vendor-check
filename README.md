# Quantum Vendor Check

**Ask an AI agent whether a vendor is ready for post-quantum cryptography, against the official NSA · CISA · ASD vendor questionnaire, and watch every step it takes.**

[![Watch the 2-minute video](docs/media/poster.jpg)](https://arghyachaks.github.io/quantum-vendor-check/)

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-F26A1B.svg)](LICENSE)

**One stop for post-quantum vendor readiness:** 🔎 **Quantum Vendor Check** assesses a vendor (this app) · 🗺️ **[Quantum Vendor Atlas](https://arghyachaks.github.io/quantum-vendor-check/atlas/)** maps every tool that finds where cryptography is used.

▶ **[Watch the 2-minute video](https://arghyachaks.github.io/quantum-vendor-check/)** · [download the video](docs/media/quantum-vendor-check-2min.mp4) · [LinkedIn carousel (PDF)](docs/media/linkedin-carousel.pdf) · [example report (PDF)](examples/acme-cloud-pqc-readiness-report.pdf)

On 2 December 2026 the NSA told organisations to *"immediately accelerate"* the move to post-quantum cryptography (PQC), and NSA, CISA and ASD published [*Post-quantum questions to ask your vendors*](https://www.cyber.gov.au/publication/post-quantum-questions-to-ask-your-vendors). Banks, insurers and government suppliers now have to assess hundreds of vendors. Quantum Vendor Check runs a quick check in minutes, or deep research for hours across thousands of pages when you need it, with **any LLM you like**:

- **Live scan:** it probes the vendor's websites and mail servers and shows which accept post-quantum key exchange (`X25519MLKEM768` and others), the TLS version, and the certificate algorithm.
- **Document review:** it answers the **31 official vendor questions** from the vendor's own documents: **PDF, Word, PowerPoint (slides and speaker notes), Excel (every sheet, .xlsx and .xls), CSV**, text, Markdown and HTML. Every answer quotes its evidence with the document and its **page, slide, or sheet and rows**. Large files are fine: a 1,500-page PDF or a 100,000-row inventory is read once, cached, and searched in milliseconds.
- **Contradiction check:** it compares what the vendor *claims* with what the scan *observes*, for example "claims post-quantum TLS everywhere, but `api.` is classical only".
- **Score and report:** it scores readiness from 0 to 100 and produces a **professional PDF report** (cover, contents, executive summary, numbered sections and sub-sections, charts, evidence tables, appendices) and drafts a follow-up email.
- **Minutes or hours:** a quick check, or deep research for hours. The agent works in the background. Close the tab, lose the network or open it on another device: the run carries on, and the page picks it up where it is. You can stop it at any time and say "continue" later.
- **You stay in control:** the agent **pauses** until you approve, edit or reject the email. Nothing is ever sent automatically.

It is conversational: type *"Assess acme.com"*, attach documents with the paperclip, then ask follow-up questions in the same chat.

## Built on the official guidance

Quantum Vendor Check is built around what the governing bodies ask organisations to do, and shows its evidence so every result can be checked.

![Built on the official guidance](docs/media/poster-guidance.jpg)

| Governing body and guidance | What it asks for | How the app follows it |
|---|---|---|
| **NSA · CISA · ASD**: [*Post-quantum questions to ask your vendors*](https://www.cyber.gov.au/business-government/secure-design/quantum/post-quantum-questions-to-ask-your-vendors) (Nov 2026) | Vendor-neutral questions for procurement, contract renewals and ongoing vendor assurance | All **31 questions**, in their five phases (locate, assess, triage, implement, communicate), answered from the vendor's documents with page, slide or sheet evidence; priority questions weigh double |
| **NIST [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) · [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)** | ML-KEM key establishment and ML-DSA signatures | Live TLS 1.3 probe for hybrid ML-KEM groups (`X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`); detects ML-DSA certificates |
| **NIST [IR 8547](https://csrc.nist.gov/pubs/ir/8547/final)** (final, Oct 2026) | Quantum-vulnerable public-key algorithms deprecated after 2030, disallowed after 2035 | Flags vendor roadmaps that keep RSA or ECC after 2030 |
| **NSA** advisory, [2 Dec 2026](https://www.csoonline.com/article/4256210/nsa-urges-immediate-post-quantum-shift-after-ai-labs-report-cryptography-breakthroughs.html), and **CNSA 2.0** | "Immediately accelerate" the transition; build quantum resistance into purchases | Evidence-backed vendor assessments for procurement and renewals, with a follow-up to the vendor |
| **EU** [Coordinated Implementation Roadmap](https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography) · **UK NCSC** [migration timelines](https://www.ncsc.gov.uk/guidance/pqc-migration-timelines) | High-risk use cases by end of 2030 (EU); discovery by 2028, priority migration by 2031, all by 2035 (UK) | Checks every vendor timeline against 2030 and reports the gap |
| **Human oversight** | Accountable decisions | A person approves, edits or rejects every follow-up; nothing is sent automatically; every result and every PDF page says it is AI-generated and can contain mistakes |

*Aligned with public guidance. Quantum Vendor Check is an independent open-source tool and is not certified or endorsed by any agency.*

## Quantum Vendor Atlas

Checking vendors is one half of the job; the other is finding the cryptography in your own estate. The **[Quantum Vendor Atlas](https://arghyachaks.github.io/quantum-vendor-check/atlas/)** is a neutral, sourced directory of **38 products, open-source tools and services** that discover cryptography and build a CBOM, grouped into aisles. 13 are open source and 18 of 35 products produce or ingest a CBOM.

| Aisle | Entries | For example |
|---|---|---|
| Discovery & posture platforms | 9 | AgileSec Analytics, AQtive Guard, CBOM Secure |
| Network & traffic | 5 | CipherInsights, COMPASS, PQC Readiness & Encryption Hygiene Dashboards |
| Certificates, keys & HSMs | 6 | Certificate management (quantum-ready), CertSecure Manager, Cryptographic Security Platform |
| Code & build scanners | 10 | CBOMkit, CodeQL cryptography queries, Cryptoscope |
| Endpoints & hosts | 2 | Quantum Command / ACDI, QVision |
| Live TLS/SSH probes | 3 | pqaudit, pqcscan / pqcutils, Quantum Vendor Check |
| Services & assessments | 3 | PQC Discovery services, Quantum-safe Discovery and Assessment, Quantum-Safe Readiness (joint) |

Search, filter and compare them on the [interactive atlas](https://arghyachaks.github.io/quantum-vendor-check/atlas/), or read the full tables in [`atlas/README.md`](atlas/README.md). Vendors and practitioners can add or correct entries: see [`atlas/CONTRIBUTING.md`](atlas/CONTRIBUTING.md).

## How the agent works

Quantum Vendor Check runs on a **LangChain Deep Agents** harness that keeps every step visible:

| Part | Role |
|---|---|
| **Supervisor agent** | Talks with you, shares its thinking and plan, keeps a live to-do list, calls the tools |
| **5 `document-analyst` sub-agents** | Run in parallel, one per phase of the official questions (locate, assess, triage, implement, communicate) |
| **Tools** | `start_assessment`, `scan_vendor`, `review_documents`, `compare_claims_with_scan`, `score_readiness`, `submit_follow_up_email` |
| **Human in the loop** | `submit_follow_up_email` is an interrupt: the graph pauses for *approve / edit / reject*, then resumes |
| **Transparency** | Thinking, plan, every tool call and sub-agent, tokens and timing stream live to the screen |
| **Long runs** | Each turn runs in a background worker with numbered events saved to disk: re-attach from any point, heartbeats, progress lines, stop and continue, durable SQLite checkpoints, retries with back-off on model calls, limits on time and parallel runs |
| **Safety net** | If the model stalls, the agent nudges it to continue; if no model is available, built-in rules finish the job, so a demo never fails |
| **Honest about AI** | Every result card, the email and every page of the PDF say that the content is AI-generated and can contain mistakes, with the evidence to check it |

### Use any LLM you like

Choose the model in **Settings** (the model chip at the top right). The supervisor, the sub-agents and the document analysis all use it.

| Provider | Example model | What you need |
|---|---|---|
| **Ollama** (default, private) | `gemma4:e4b-it-qat` | [Ollama](https://ollama.com) running locally; `ollama pull gemma4:e4b-it-qat` |
| **OpenAI** | `gpt-4.1-mini` | API key |
| **Azure OpenAI** | your deployment name | endpoint `https://<resource>.openai.azure.com` + key |
| **Anthropic Claude** | `claude-sonnet-5-5` | API key |
| **Google Gemini** | `gemini-2.5-flash` | Google AI Studio key |
| **OpenAI-compatible** | any | vLLM, LM Studio or llama.cpp server URL |

Click **Test connection**, then **Save**. Keys stay on your machine (`data/settings.json`) and are never shown again. With Ollama, nothing leaves your computer.

## Install and run

### Requirements
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows, macOS or Linux)
- Optional, for the private local model: [Ollama](https://ollama.com), then `ollama pull gemma4:e4b-it-qat`
- Or an API key for OpenAI, Azure OpenAI, Anthropic or Gemini

### Windows
```bat
git clone https://github.com/arghyachaks/quantum-vendor-check.git
cd quantum-vendor-check
start.bat
```
`start.bat` starts Docker Desktop if needed, builds the app (a few minutes the first time) and opens <http://localhost:8090>.

### macOS / Linux
```bash
git clone https://github.com/arghyachaks/quantum-vendor-check.git
cd quantum-vendor-check
docker compose up -d --build
# open http://localhost:8090
```

Stop it with `docker compose down`. Your assessments are kept in `./data`.

### Configuration (optional)
Copy `.env.example` to `.env` to change the starting defaults (provider, model, Ollama URL), or set the same values in **Settings** in the app.

## Examples

**1. The sample, end to end (works offline).** On the home screen click **Run the sample assessment**. A fictional payments vendor, *Northwind Payments*, is assessed from two documents and a recorded scan. Expect:
- 5 sub-agents running in parallel;
- a score around **35 to 40/100, grade D** (the exact number depends on the model);
- a **high** finding: *"Post-quantum TLS claimed everywhere, but some endpoints are classical only"* (`api.northwind-payments.example`);
- a **medium** finding: *"Transition target is 2031, after 2030"*;
- the approval card: edit the email, approve it, then download it as `.eml` and the PDF report (about 12 pages with 6 charts).

**2. A live scan of a real vendor.**
```
Assess cloudflare.com
```
Expected: `cloudflare.com` and `www.cloudflare.com` show **Yes · X25519MLKEM768** over TLS 1.3. Try a site that has not migrated yet to see **No · classical only**. Mail servers need outbound port 25, which home networks often block (shown as *not reachable*).

**3. A vendor with its documents.** Click **Attach documents** and add what the vendor sent you, for example its security whitepaper (PDF), a roadmap deck (PowerPoint) and its cryptographic inventory (Excel with several sheets). Then type:
```
Assess acme.com and api.acme.com. Their whitepaper, roadmap deck and CBOM spreadsheet are attached.
```
Each of the 31 questions is answered with a quote and its location, for example `whitepaper.pdf, p.212`, `roadmap.pptx, slide 7` or `cbom.xlsx, sheet 'Crypto inventory' rows 2-41`. Contradictions with the live scan are flagged. Sample files in every format are generated by `python tests/make_fixtures.py` (written to `tests/fixtures/`).

**4. Questions about the documents.** In the same conversation:
```
Which systems in the inventory still use RSA-2048?
What does the roadmap deck say about ML-DSA code signing?
```
The agent searches every attached document and answers with references.

**5. A long run.** Attach a large document set and start an assessment, then close the browser tab. Reopen <http://localhost:8090> later: the conversation shows a working dot in the history and the page re-attaches to the run, showing its progress and elapsed time. Press the stop button to stop it; type `continue` to carry on.

**6. Follow-up questions in the same conversation.**
```
Why is the score low?
What should I ask them first?
Explain the contradiction about the API endpoint.
```

## Example output

[`examples/acme-cloud-pqc-readiness-report.pdf`](examples/acme-cloud-pqc-readiness-report.pdf) is a real report from the large multi-format sample, run on a local Ollama model: 12 pages with contents, executive summary, charts, evidence tables and appendices. The approved follow-up email is [`examples/acme-cloud-follow-up.eml`](examples/acme-cloud-follow-up.eml). See [`examples/`](examples/README.md).

## How the post-quantum scan works

For each endpoint the scanner sends TLS 1.3 *ClientHello* messages that offer exactly **one** key-exchange group and **no** key share. A server that supports the group must answer with a *HelloRetryRequest* naming it; a server that does not answers with an alert. This shows post-quantum support reliably without completing a handshake or sending any data. Groups probed: `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`, and the older `X25519Kyber768Draft00`. Mail servers are probed the same way after SMTP `STARTTLS`.

## API (for automation)

```bash
# start a conversation, attach a large file (streamed to disk), start an assessment
TID=$(curl -s -X POST localhost:8090/api/threads -d '{}' | python -c "import sys,json;print(json.load(sys.stdin)['id'])")
curl -s -X POST "localhost:8090/api/threads/$TID/files?name=cbom.xlsx" --data-binary @cbom.xlsx
curl -N -X POST localhost:8090/api/threads/$TID/chat -H 'Content-Type: application/json' -d '{"prompt":"Assess acme.com"}'
# re-attach to a running turn from event N, stop it, download the report
curl -N "localhost:8090/api/threads/$TID/runs/<run-id>/events?after=0"
curl -X POST localhost:8090/api/threads/$TID/stop -d '{}'
curl -o report.pdf localhost:8090/api/threads/$TID/report.pdf
```
Events are NDJSON lines (`run`, `thinking`, `todos`, `task`, `subagent`, `progress`, `heartbeat`, `assessment`, `approval`, `paused`, `answer`, `usage`, `done`), each with a sequence number `seq`.

## Score

60% documented answers (priority questions count double) and 40% observed in the scan (web post-quantum key exchange, mail, TLS 1.3, post-quantum certificates), minus 5 points per contradiction (at most 15). Grades A to E.

## Project layout

```
qvc/                 Python back end
  agent.py           Deep Agent: supervisor, document-analyst sub-agents, human-in-the-loop interrupt
  runs.py            background runs: event log, re-attach, heartbeats, stop, recovery after restart
  models.py          model providers (Ollama, OpenAI, Azure OpenAI, Anthropic, Gemini, OpenAI-compatible)
  stream.py          turns LangGraph events into the live event stream (thinking, todos, tasks, sub-agents…)
  assessment.py      the tools: start, scan, review, compare, score, decide
  tls_probe.py       post-quantum TLS probe (hand-built TLS 1.3 ClientHello)
  scanner.py         web and mail (STARTTLS) scanning, MX lookup
  documents.py       readers for PDF, Word, PowerPoint, Excel, CSV, text; cache; inverted BM25 index
  doc_agent.py       evidence retrieval and answers for the official questions (batched for large documents)
  gap.py, score.py   contradictions, findings and readiness score
  report.py          PDF report (sections, charts, AI notice on every page) and .eml export
  fallback.py        built-in rules when no model is available
  server.py          HTTP API with NDJSON streaming, serves the web app
frontend/            React + MUI web app
config/              the 31 official questions
samples/             fictional sample vendors (documents and recorded scans)
examples/            example output: PDF report and approved follow-up email
atlas/               Quantum Vendor Atlas: data.py (the entries), build.py, README, CONTRIBUTING
docs/                GitHub Pages site; docs/atlas/ is the interactive atlas
tests/               tests, including real local TLS servers with and without ML-KEM
```

## Development

```bash
# back end tests (Python 3.10+)
pip install pytest cryptography reportlab pypdf openpyxl python-docx python-pptx
python -m pytest -q

# web app with hot reload (proxies /api to http://127.0.0.1:8090)
cd frontend && npm install && npm run dev
```

## Limits

**AI can make mistakes.** Answers, findings and emails are generated by an AI model and rule-based checks; always check the quoted evidence before relying on a result or sending anything to a vendor. Only public endpoints can be observed; internal systems, firmware and HSMs are assessed from documents only. Scanned PDFs without a text layer need OCR first (the app warns when it finds one). The tool supports professional judgement and does not replace it.

## Source of the questions

*Post-quantum questions to ask your vendors*: Australian Signals Directorate (July 2026), joined by NSA and CISA (November 2026). <https://www.cyber.gov.au/publication/post-quantum-questions-to-ask-your-vendors>

## License

Licensed under the [Apache License, Version 2.0](LICENSE). Copyright 2026 Arghya Chakraborty; see [NOTICE](NOTICE).

An independent project, not affiliated with, certified or endorsed by any government agency.
