# Quantum Vendor Atlas

**Every tool that finds where cryptography is used, in one place.** Part of [Quantum Vendor Check](../README.md), the one-stop place for post-quantum vendor readiness. A neutral, sourced map of the products, open-source tools and services for building a cryptographic inventory: the first step of every post-quantum migration.

🌐 **[Browse the interactive atlas](https://arghyachaks.github.io/quantum-vendor-check/atlas/)** · 38 entries · 13 open source · 21 commercial · 3 services · last verified December 2026

🔄 **Scanned automatically every month.** Last scan: **Sat 12 Dec 2026, 09:36 IST** · next scan: **Fri 01 Jan 2027, 09:00 IST** · 54 of 57 source links reachable · 3 need review

> 🤖 **Researched and compiled by an AI agent (Claude) from public sources, curated by Arghya Chakraborty. AI can make mistakes: check the linked sources before relying on an entry.**

📄 **[Download the PDF report](https://arghyachaks.github.io/quantum-vendor-check/atlas/quantum-vendor-atlas-report.pdf)**

⭐ **[Star the repository](https://github.com/arghyachaks/quantum-vendor-check)** to follow updates.

> Why it matters: NIST deprecates RSA and ECC after 2030, and every regulator's first step is the same: know where your cryptography is. This atlas helps you pick the right tools for the job.

## At a glance

| | |
|---|---|
| Entries | **38** (35 products, 3 services) |
| Open source | **13** |
| Products that produce or ingest a CBOM | **18 of 35** |
| Products covering 4+ places where crypto lives | **5** |
| Discovery & posture platforms | 9 |
| Network & traffic | 5 |
| Certificates, keys & HSMs | 6 |
| Code & build scanners | 10 |
| Endpoints & hosts | 2 |
| Live TLS/SSH probes | 3 |
| Services & assessments | 3 |

### What the market says

- **87% vs 7%** of organisations are planning, testing or implementing PQC, yet only 7% have deployed quantum-safe or hybrid cryptography. *[DigiCert 2026 Quantum Readiness Outlook](https://www.digicert.com/news/digicert-quantum-central-now-available-to-help-organizations-turn-pqc-plans-into-action)*
- **~90%** of SSH servers are not yet quantum-safe. *[Forescout Research – Vedere Labs, June 2026](https://www.forescout.com/press-releases/forescout-launches-new-post-quantum-cryptography-pqc-dashboards-to-analyze-quantum-exposure-risk-across-it-ot-iot-and-iomt/)*
- **7,000 → 18,000** certificates DigiCert estimated vs found when it ran discovery on its own PKI. *[DigiCert, July 2026](https://www.digicert.com/blog/pki-has-changed-has-your-strategy)*

## The aisles

### Discovery & posture platforms (9)

Pull many sources together (code, hosts, network, certificates, cloud) into one inventory, with risk scoring and migration tracking.

| Product | Vendor | Source code | Binaries & containers | Network traffic | Live endpoint probing | Certificates | Keys | Cloud KMS & HSM | Configuration | OT / IoT | CBOM | Licence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [AgileSec Analytics](https://www.keyfactor.com) | Keyfactor (formerly InfoSec Global) | ✅ | ✅ | ✅ |  | ✅ | ✅ | ◐ | ✅ |  | ◐ | Commercial |
| [AQtive Guard](https://www.sandboxaq.com) | SandboxAQ | ◐ | ✅ | ✅ |  | ◐ |  |  |  |  | ◐ | Commercial |
| [CBOM Secure](https://www.encryptionconsulting.com) | Encryption Consulting | ✅ |  | ◐ |  | ✅ |  | ✅ | ✅ |  | ✅ | Commercial |
| [IBM Quantum Safe](https://www.ibm.com) | IBM | ✅ |  | ◐ |  | ✅ | ✅ | ◐ |  |  | ✅ | Commercial |
| [ISARA Advance](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | ISARA |  |  | ✅ |  | ✅ |  |  | ◐ |  | ? | Commercial |
| [QCecuring CBOM](https://www.qcecuring.com/blog/pqc-migration-tools-comparison) | QCecuring | ✅ | ✅ | ✅ |  | ✅ |  | ✅ | ✅ |  | ✅ | Commercial |
| [QryptoCyber Platform](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | QryptoCyber | ✅ |  | ✅ |  |  |  |  | ◐ | ✅ | ✅ | Commercial |
| [Quantum Central](https://www.digicert.com/quantum-central) | DigiCert |  |  |  | ✅ | ✅ | ✅ | ◐ |  |  | Import | Commercial |
| [Quantum Ready](https://www.sectigo.com) | Sectigo | ◐ |  | ✅ |  | ✅ |  | ◐ |  |  | ? | Commercial |

### Network & traffic (5)

Watch traffic or use firewalls and network sensors to see which algorithms and protocols are actually negotiated.

| Product | Vendor | Source code | Binaries & containers | Network traffic | Live endpoint probing | Certificates | Keys | Cloud KMS & HSM | Configuration | OT / IoT | CBOM | Licence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [CipherInsights](https://www.keyfactor.com) | Keyfactor (formerly Quantum Xchange) |  |  | ✅ |  | ◐ |  |  |  |  | ✅ | Commercial |
| [COMPASS](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | CryptoNext Security |  |  | ✅ |  | ◐ |  |  |  | ✅ | ✅ | Commercial |
| [PQC Readiness & Encryption Hygiene Dashboards](https://www.forescout.com) | Forescout |  |  | ✅ |  |  |  |  |  | ✅ | ? | Commercial |
| [Quantum-Safe Security](https://www.paloaltonetworks.com) | Palo Alto Networks |  |  | ✅ |  |  |  |  | ◐ | ◐ | ? | Commercial |
| [Zeek (with TLS scripts)](https://zeek.org) | Zeek project |  |  | ✅ |  | ◐ |  |  |  |  | — | BSD |

### Certificates, keys & HSMs (6)

Find and manage certificates, keys, key vaults and hardware security modules, often from certificate-lifecycle vendors.

| Product | Vendor | Source code | Binaries & containers | Network traffic | Live endpoint probing | Certificates | Keys | Cloud KMS & HSM | Configuration | OT / IoT | CBOM | Licence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [Certificate management (quantum-ready)](https://www.cyberark.com) | CyberArk |  |  |  |  | ✅ |  |  |  |  | ? | Commercial |
| [CertSecure Manager](https://www.encryptionconsulting.com) | Encryption Consulting |  |  | ◐ |  | ✅ |  | ◐ | ◐ |  | ◐ | Commercial |
| [Cryptographic Security Platform](https://www.entrust.com) | Entrust |  |  |  |  | ✅ | ✅ | ✅ |  |  | ✅ | Commercial |
| [Key Insight](https://www.fortanix.com) | Fortanix |  |  |  |  |  | ✅ | ✅ |  |  | ✅ | Commercial |
| [Quantum Trust Hub / AVX ONE PQC Assessment](https://www.appviewx.com) | AppViewX | ✅ |  |  |  | ✅ |  |  | ✅ |  | ✅ | Commercial |
| [QxEDGE](https://crypto4a.com) | Crypto4A | ◐ |  | ◐ |  | ✅ | ✅ |  |  |  | — | Commercial |

### Code & build scanners (10)

Read source code, dependencies, binaries or container images to find cryptographic calls before they ship.

| Product | Vendor | Source code | Binaries & containers | Network traffic | Live endpoint probing | Certificates | Keys | Cloud KMS & HSM | Configuration | OT / IoT | CBOM | Licence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [CBOMkit](https://github.com/cbomkit/cbomkit) | Post-Quantum Cryptography Alliance (from IBM Research) | ✅ | ✅ |  |  |  |  |  |  |  | ✅ | Apache-2.0 |
| [CodeQL cryptography queries](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | GitHub | ✅ |  |  |  |  |  |  |  |  | — | CodeQL terms |
| [Cryptoscope](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | IBM Research | ✅ |  |  |  |  |  |  |  |  | ? | Research prototype |
| [Open Quantum Secure (oqs-scanner)](https://github.com/jimbo111/open-quantum-secure) | Open source | ✅ | ✅ |  | ✅ |  |  |  | ✅ |  | ? | MIT |
| [PQC Posture Scanner (pqc-scan)](https://pypi.org/project/pqc-posture/) | Open source | ✅ |  |  |  |  |  |  |  |  | ✅ | MIT |
| [qelens CBOM (formerly Keylens)](https://github.com/qelens/cbom) | qelens | ✅ |  |  |  |  |  |  |  |  | ✅ | MPL-2.0 |
| [qryx](https://github.com/TAIPANBOX/qryx) | TAIPANBOX | ✅ | ✅ |  | ✅ | ✅ |  | ✅ |  |  | ✅ | Apache-2.0 |
| [QuantumShield](https://pypi.org/project/quantumshield-pqc/) | Open source | ✅ |  |  |  | ✅ | ✅ |  |  |  | ✅ | Open source |
| [SonarQube cryptography (CBOM) plugin](https://github.com/cbomkit/sonar-cryptography) | Post-Quantum Cryptography Alliance | ✅ |  |  |  |  |  |  |  |  | ✅ | Apache-2.0 |
| [wr-sls-scan](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | Wind River (community) | ✅ |  |  |  |  |  |  |  |  | — | Open source |

### Endpoints & hosts (2)

Inspect servers and workstations: certificate stores, crypto libraries, running processes and live connections.

| Product | Vendor | Source code | Binaries & containers | Network traffic | Live endpoint probing | Certificates | Keys | Cloud KMS & HSM | Configuration | OT / IoT | CBOM | Licence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [Quantum Command / ACDI](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | TYCHON |  |  |  | ◐ | ✅ |  |  | ✅ |  | ✅ | Commercial |
| [QVision](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/) | PQStation | ◐ |  |  |  | ✅ | ✅ |  | ✅ |  | ? | Commercial |

### Live TLS/SSH probes (3)

Test websites and servers from the outside to see whether they accept post-quantum key exchange.

| Product | Vendor | Source code | Binaries & containers | Network traffic | Live endpoint probing | Certificates | Keys | Cloud KMS & HSM | Configuration | OT / IoT | CBOM | Licence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [pqaudit](https://docs.rs/crate/pqaudit/latest) | Open source |  |  |  | ✅ | ◐ |  |  |  |  | ✅ | Apache-2.0 |
| [pqcscan / pqcutils](https://github.com/anvilsecure/pqcutils) | Anvil Secure |  |  | ◐ | ✅ |  |  |  |  |  | — | BSD-2-Clause |
| [Quantum Vendor Check](https://github.com/arghyachaks/quantum-vendor-check) ⭐ | Arghya Chakraborty (maintainer of this repository) |  |  |  | ✅ | ◐ |  |  |  |  | — | Apache-2.0 |

### Services & assessments (3)

Consultant-led discovery and readiness assessments, often combined with a platform.

| Product | Vendor | Source code | Binaries & containers | Network traffic | Live endpoint probing | Certificates | Keys | Cloud KMS & HSM | Configuration | OT / IoT | CBOM | Licence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [PQC Discovery services](https://cpl.thalesgroup.com) | Thales |  |  | ◐ |  | ✅ | ✅ |  |  |  | ✅ | Service |
| [Quantum-safe Discovery and Assessment](https://www.ibm.com/partnerplus/directory/solution/0820) | LTM (formerly LTIMindtree) | ✅ |  |  |  | ✅ | ✅ |  |  |  | ✅ | Service |
| [Quantum-Safe Readiness (joint)](https://www.paloaltonetworks.com/company/press/2025/palo-alto-networks-and-ibm-plan-to-launch-joint-solution-to-accelerate-enterprise-wide-quantum-safe-readiness) | IBM Consulting & Palo Alto Networks | ◐ |  | ✅ |  |  |  |  |  |  | ? | Service |

✅ stated capability · ◐ partial or limited · CBOM: ✅ produces, Import = ingests, ? = not stated · ⭐ built by the maintainer of this repository

## Market timeline

- **2024**: [IBM open-sources CBOMkit, later donated to the Linux Foundation's Post-Quantum Cryptography Alliance](https://github.com/cbomkit/cbomkit)
- **2025**: [Keyfactor acquires InfoSec Global (AgileSec); Quantum Xchange's CipherInsights also joins Keyfactor](https://postquantum.com/post-quantum/cryptographic-inventory-vendors/)
- **Jan 2026**: [Palo Alto Networks announces Quantum-Safe Security](https://www.paloaltonetworks.com/blog/2026/01/introducing-quantum-safe-security/)
- **Jun 2026**: [Forescout launches PQC readiness dashboards for IT, OT, IoT and IoMT](https://www.forescout.com/press-releases/forescout-launches-new-post-quantum-cryptography-pqc-dashboards-to-analyze-quantum-exposure-risk-across-it-ot-iot-and-iomt/)
- **Jul 2026**: [DigiCert previews Quantum Central (generally available 24 Sep)](https://www.digicert.com/news/digicert-introduces-quantum-central)
- **Sep 2026**: [Sectigo launches Quantum Ready; Entrust adds CBOM import/export](https://www.sectigo.com/resource-library/sectigo-introduces-sectigo-quantum-ready-qspm)
- **Oct 2026**: [IBM launches the IBM Quantum Safe suite; NIST publishes the final IR 8547](https://quantumcomputingreport.com/ibm-launches-unified-quantum-safe-software-suite-to-automate-enterprise-pqc-migration/)

## Regulations and deadlines

| Region | Body | Guidance | What it means | Key dates |
|---|---|---|---|---|
| United States | NIST | [FIPS 203 · 204 · 205](https://csrc.nist.gov/pubs/fips/203/final) | The post-quantum standards: ML-KEM for key exchange, ML-DSA and SLH-DSA for signatures. | Final, Aug 2024 |
| United States | NIST | [IR 8547: Transition to PQC Standards](https://csrc.nist.gov/pubs/ir/8547/final) | Quantum-vulnerable public-key algorithms (RSA, ECC) are deprecated, then disallowed. | Deprecated after 2030 · disallowed after 2035 |
| United States | NSA | [CNSA 2.0](https://www.nsa.gov/Press-Room/News-Highlights/Article/Article/3148990/nsa-releases-future-quantum-resistant-qr-algorithm-requirements-for-national-se/) | Quantum-resistant algorithms required for National Security Systems and their vendors. | Announced Sep 2022 · phased to 2035 |
| United States | CISA · NSA · NIST | [Quantum-Readiness: Migration to PQC](https://www.cisa.gov/resources-tools/resources/quantum-readiness-migration-post-quantum-cryptography) | Start now: build a cryptographic inventory and engage your technology vendors. | Factsheet |
| Australia · US | ASD · CISA · NSA | [Post-quantum questions to ask your vendors](https://www.cyber.gov.au/business-government/secure-design/quantum/post-quantum-questions-to-ask-your-vendors) | Vendor-neutral questions for procurement, renewals and vendor assurance. | Nov 2026 |
| Australia | ASD | [Planning for post-quantum cryptography](https://www.cyber.gov.au/business-government/secure-design/planning-for-post-quantum-cryptography) | Stop using traditional asymmetric cryptography. | By end of 2030 |
| United Kingdom | NCSC | [Timelines for migration to PQC](https://www.ncsc.gov.uk/guidance/pqc-migration-timelines) | Discovery and a migration plan, then priority migration, then complete. | 2028 · 2031 · 2035 |
| European Union | European Commission & Member States | [Coordinated Implementation Roadmap](https://digital-strategy.ec.europa.eu/en/library/coordinated-implementation-roadmap-transition-post-quantum-cryptography) | A shared EU roadmap for moving to post-quantum cryptography. | Published Jun 2025 |
| Canada | Canadian Centre for Cyber Security | [Roadmap ITSM.40.001](https://www.cyber.gc.ca/en/guidance/roadmap-migration-post-quantum-cryptography-government-canada-itsm40001) | Government of Canada migration plan. | Plans Apr 2026 · high-priority 2031 · all 2035 |

## Standards and guidance

- [CycloneDX CBOM](https://cyclonedx.org/capabilities/cbom/): The open standard for a cryptographic bill of materials (CycloneDX 1.6+)
- [NIST SP 1800-38](https://csrc.nist.gov/pubs/sp/1800/38/iprd-(1)): NCCoE practice guide: Migration to Post-Quantum Cryptography (Vol. B covers cryptographic discovery)
- [NIST IR 8547](https://csrc.nist.gov/pubs/ir/8547/final): Transition to Post-Quantum Cryptography Standards (final, Oct 2026)
- [Post-quantum questions to ask your vendors](https://www.cyber.gov.au/business-government/secure-design/quantum/post-quantum-questions-to-ask-your-vendors): NSA · CISA · ASD vendor questionnaire
- [Cloudflare Radar: post-quantum](https://radar.cloudflare.com/post-quantum): Live share of HTTPS traffic using post-quantum key exchange

## How to choose

- **Start where your cryptography lives.** Code scanners see what developers shipped; network tools see what is negotiated; endpoint tools see what runs; certificate and key tools see your PKI and vaults. Most organisations need two or three.
- **Insist on a CBOM.** A CycloneDX CBOM lets you combine tools and avoid lock-in.
- **Try open source first** (CBOMkit, pqcscan, pqaudit) to size the problem before buying a platform.

## Freshness

A [GitHub Action](../.github/workflows/atlas-check.yml) runs [`atlas/check.py`](check.py) on the 1st of every month at 09:00 IST. It visits every source and product link, records which still work, stamps the date of the check and the next one, and republishes the site. Entries whose links break are flagged for review. New products are added by pull request and reviewed by hand.

## Method and disclaimer

Every entry is summarised from public sources linked in [`docs/atlas/tools.json`](../docs/atlas/tools.json): vendor pages and press releases, NIST material, and independent overviews. Capabilities are **as claimed**, not tested by the maintainer. Blank cells mean *not stated*, not *absent*. No vendor paid to be listed and no listing is an endorsement. Quantum Vendor Check, from the same repository, is marked ⭐.

**Spotted an error or missing tool?** [Open an issue](https://github.com/arghyachaks/quantum-vendor-check/issues/new?title=Atlas:%20) or a pull request; see [CONTRIBUTING.md](CONTRIBUTING.md). Vendors are welcome to correct their own entries with a public source.

## Licence

Data and text: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code: [Apache 2.0](../LICENSE). Maintained by [Arghya Chakraborty](https://www.linkedin.com/in/arghya-chakraborty-a8022680/).
