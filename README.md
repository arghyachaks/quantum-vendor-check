# Quantum Vendor Check

**Ask an AI agent whether a vendor is ready for post-quantum cryptography, and watch every step it takes.**

On 2 December 2026 the NSA told organisations to *"immediately accelerate"* the move to post-quantum cryptography (PQC), and NSA, CISA and ASD published [*Post-quantum questions to ask your vendors*](https://www.cyber.gov.au/publication/post-quantum-questions-to-ask-your-vendors). Banks, insurers and government suppliers now have to assess hundreds of vendors. Quantum Vendor Check does one in minutes:

- **Live scan:** it probes the vendor's websites and mail servers and shows which accept post-quantum key exchange (`X25519MLKEM768` and others), the TLS version, and the certificate algorithm.
- **Document review:** it answers the **31 official vendor questions** from the vendor's own documents (PDF, Word, text, Markdown, HTML), quoting the evidence with document and page.
- **Contradiction check:** it compares what the vendor *claims* with what the scan *observes*, for example "claims post-quantum TLS everywhere, but `api.` is classical only".
- **Score and report:** it scores readiness from 0 to 100, produces a PDF report, and drafts a follow-up email.
- **You stay in control:** the agent **pauses** until you approve, edit or reject the email. Nothing is ever sent automatically.

It is conversational: type *"Assess acme.com"*, attach documents with the paperclip, then ask follow-up questions in the same chat.

## How the agent works

Quantum Vendor Check runs on a **LangChain Deep Agents** harness that keeps every step visible:

| Part | Role |
|---|---|
| **Supervisor agent** | Talks with you, shares its thinking and plan, keeps a live to-do list, calls the tools |
| **5 `document-analyst` sub-agents** | Run in parallel, one per phase of the official questions (locate, assess, triage, implement, communicate) |
| **Tools** | `start_assessment`, `scan_vendor`, `review_documents`, `compare_claims_with_scan`, `score_readiness`, `submit_follow_up_email` |
| **Human in the loop** | `submit_follow_up_email` is an interrupt: the graph pauses for *approve / edit / reject*, then resumes |
| **Transparency** | Thinking, plan, every tool call and sub-agent, tokens and timing stream live to the screen |
| **Safety net** | If the model stalls, the agent nudges it to continue; if no model is available, built-in rules finish the job, so a demo never fails |

### Any model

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
- a score around **40/100, grade D**;
- a **high** finding: *"Post-quantum TLS claimed everywhere, but some endpoints are classical only"* (`api.northwind-payments.example`);
- a **medium** finding: *"Transition target is 2031, after 2030"*;
- the approval card: edit the email, approve it, then download it as `.eml` and the PDF report.

**2. A live scan of a real vendor.**
```
Assess cloudflare.com
```
Expected: `cloudflare.com` and `www.cloudflare.com` show **Yes · X25519MLKEM768** over TLS 1.3. Try a site that has not migrated yet to see **No · classical only**. Mail servers need outbound port 25, which home networks often block (shown as *not reachable*).

**3. A vendor with its documents.** Click **Attach documents**, add the vendor's trust-centre or PQC statement PDF, and type:
```
Assess acme.com and api.acme.com. Their PQC statement is attached.
```
Each of the 31 questions is answered with a quote and page reference, and contradictions with the live scan are flagged.

**4. Follow-up questions in the same conversation.**
```
Why is the score low?
What should I ask them first?
Explain the contradiction about the API endpoint.
```

## How the post-quantum scan works

For each endpoint the scanner sends TLS 1.3 *ClientHello* messages that offer exactly **one** key-exchange group and **no** key share. A server that supports the group must answer with a *HelloRetryRequest* naming it; a server that does not answers with an alert. This shows post-quantum support reliably without completing a handshake or sending any data. Groups probed: `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024`, and the older `X25519Kyber768Draft00`. Mail servers are probed the same way after SMTP `STARTTLS`.

## Score

60% documented answers (priority questions count double) and 40% observed in the scan (web post-quantum key exchange, mail, TLS 1.3, post-quantum certificates), minus 5 points per contradiction (at most 15). Grades A to E.

## Project layout

```
qvc/                 Python back end
  agent.py           Deep Agent: supervisor, document-analyst sub-agents, human-in-the-loop interrupt
  models.py          model providers (Ollama, OpenAI, Azure OpenAI, Anthropic, Gemini, OpenAI-compatible)
  stream.py          turns LangGraph events into the live event stream (thinking, todos, tasks, sub-agents…)
  assessment.py      the tools: start, scan, review, compare, score, decide
  tls_probe.py       post-quantum TLS probe (hand-built TLS 1.3 ClientHello)
  scanner.py         web and mail (STARTTLS) scanning, MX lookup
  doc_agent.py       evidence retrieval and answers for the official questions
  gap.py, score.py   contradictions, findings and readiness score
  report.py          PDF report and .eml export
  fallback.py        built-in rules when no model is available
  server.py          HTTP API with NDJSON streaming, serves the web app
frontend/            React + MUI web app
config/              the 31 official questions
samples/             fictional sample vendor (documents and recorded scan)
tests/               tests, including real local TLS servers with and without ML-KEM
```

## Development

```bash
# back end tests (Python 3.10+)
pip install pytest cryptography reportlab pypdf
python -m pytest -q

# web app with hot reload (proxies /api to http://127.0.0.1:8090)
cd frontend && npm install && npm run dev
```

## Limits

Only public endpoints can be observed; internal systems, firmware and HSMs are assessed from documents only. Answers are only as good as the vendor's documents and the chosen model. The tool supports professional judgement and does not replace it.

## Source of the questions

*Post-quantum questions to ask your vendors*: Australian Signals Directorate (July 2026), joined by NSA and CISA (November 2026). <https://www.cyber.gov.au/publication/post-quantum-questions-to-ask-your-vendors>

## License

Apache 2.0. Independent project by Arghya Chakraborty.
