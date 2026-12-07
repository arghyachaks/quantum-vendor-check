# Northwind Payments — Security Whitepaper (fictional sample)

## 1. Encryption overview

Northwind Payments protects customer data in transit and at rest. All customer-facing web traffic and payment APIs use TLS. Data at rest is encrypted with AES-256 in our cloud databases.

Cryptography is implemented in our API gateway, our mobile SDKs, our card-tokenisation service and our hardware security modules (HSMs). Payment keys are generated and stored in FIPS 140-3 validated HSMs.

## 2. Libraries and updates

We rely on well-maintained cryptographic libraries, including OpenSSL and AWS-LC. Third-party dependencies are tracked in our software bill of materials and patched within 30 days of a critical advisory.

Cipher suites and TLS settings are configured centrally, so cryptographic algorithms can be updated without code changes. Customers can enforce TLS 1.3 for their API connections from the merchant dashboard.

## 3. Authentication

Merchant API authentication uses OAuth 2.0 with signed JWTs (ECDSA P-256). Single sign-on for the merchant dashboard uses SAML with RSA-2048 certificates.

## 4. Firmware and hardware

Our HSM vendor signs HSM firmware. Firmware updates are verified by the HSM before installation. We have not yet confirmed whether the current HSM models can be updated to support post-quantum signature schemes.

## 5. Customer notifications

Customers are notified of cryptographic changes through release notes and email advisories at least 90 days before any change that requires action.
