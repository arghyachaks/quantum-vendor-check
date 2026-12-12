# Contributing to Quantum Vendor Atlas

Thank you for helping keep the atlas accurate. The atlas lives in this folder of the Quantum Vendor Check repository. Vendors, maintainers and practitioners are all welcome.

## Add or correct a tool

1. Edit `atlas/data.py` and add or change one `T(...)` entry.
2. Run `python atlas/build.py`. It checks the entry and regenerates `docs/atlas/data/tools.json` and `atlas/README.md`.
3. Open a pull request. **Every claim needs a public source URL** (product page, documentation, press release, repository or independent review).

Not comfortable with Python? [Open an issue](https://github.com/arghyachaks/quantum-vendor-check/issues/new?title=Atlas:%20) with the product name, vendor, a link and what should change.

## What belongs here

- Tools and services whose main job includes **finding where cryptography is used** (code, binaries, network, endpoints, certificates, keys, cloud KMS, HSMs, OT) or **building a cryptographic inventory / CBOM**.
- Not in scope: PQC libraries, HSMs or VPNs with no discovery features, or general vulnerability scanners without crypto inventory.

## Fields

| Field | Meaning |
|---|---|
| `aisle` | Main category: `platform`, `network`, `pki`, `code`, `endpoint`, `probe`, `service` |
| `kind` | `commercial`, `open-source`, `service` or `research` |
| `surfaces` | Where it looks: `code`, `binaries`, `network`, `probe`, `certs`, `keys`, `cloud`, `config`, `ot`, each `"yes"` or `"partial"` |
| `cbom` | `yes` (produces), `import` (ingests), `partial`, `no` or `unknown` |
| `sources` | Public URLs backing the entry |

## Ground rules

- Neutral wording: describe what the tool does, not marketing claims like "best" or "only".
- Capabilities are recorded **as stated** by the source. If you've tested something and found otherwise, say so in the PR with evidence.
- No paid placement. Ordering is alphabetical within each aisle.
