# Northwind Payments — Post-Quantum Cryptography Statement (fictional sample)

Northwind Payments takes the quantum threat seriously, including "harvest now, decrypt later".

## Current status

Hybrid post-quantum key exchange (X25519MLKEM768) is enabled on all customer-facing payment APIs and on our website. This protects data in transit today.

Post-quantum certificates using ML-DSA are in production for our internal service-to-service traffic.

## Algorithms

We are adopting the NIST standards: ML-KEM (FIPS 203) for key establishment and ML-DSA (FIPS 204) for digital signatures.

## Roadmap

We are building a cryptographic inventory across our products. A complete cryptographic bill of materials will be available to enterprise customers in 2027.

We plan to complete the transition of all customer-facing systems to post-quantum cryptography by 2031. Hybrid modes will remain in place during the transition.

## Governance

Our post-quantum programme is overseen by the CISO and reported quarterly to the board risk committee.

PQC capabilities are included in all plans at no additional cost.
