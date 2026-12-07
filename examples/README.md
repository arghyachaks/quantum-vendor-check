# Example output

Produced by Quantum Vendor Check for the built-in **large multi-format sample** (*Acme Cloud*, a fictional vendor):
a 400-page PDF whitepaper, a PowerPoint roadmap and a 3-sheet Excel CBOM with 2,500 rows, plus a recorded scan.

- [`acme-cloud-pqc-readiness-report.pdf`](acme-cloud-pqc-readiness-report.pdf): the 12-page PDF report (cover, contents,
  executive summary, score, live scan, findings, answers to the 31 official questions with page, slide and sheet
  references, documents reviewed, follow-up, method and limits).
- [`acme-cloud-follow-up.eml`](acme-cloud-follow-up.eml): the follow-up email after the reviewer approved it (never sent automatically).

Run: local Ollama `gemma4:e4b-it-qat` through the Deep Agent, with built-in rules finishing the last steps.
Result: **49/100, grade D**. 10 questions answered, 10 partly, 11 open; 3 findings (claimed post-quantum TLS
everywhere but `portal.` is classical only; email not protected; transition target 2031).

AI-generated: it can make mistakes. The vendor and its documents are fictional.

Reproduce: start the app, click **Run the large multi-format sample**, approve the email, then click **PDF report**.
