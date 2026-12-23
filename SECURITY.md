# Security scope

This is an offline scientific prototype, not a payment gateway, protocol, HSM, certified implementation, crypto-agility product, or deployment controller. All payment paths, impact weights, budgets and readiness checks are synthetic. No real payment, card, account, customer, or key material should enter this repository. No runtime network access is required.

The signature gate verifies two distinct, pinned ML-DSA-65 keys and a shared snapshot/epoch-bound claim; it does not establish that independently generated observations are true. Both role keys exist in one process in this prototype. It does not defend against a compromised gate, two compromised signers, trusted inventory poisoning, clock/epoch rollback, or replay within the same current epoch. Production use would need independent evidence sources, isolated keys, hardware-backed trust, revocation, persistent monotonic state, human authorization, secure protocols, interoperability tests, and audit review.

No custom cipher, KEM combiner, or payment protocol is provided. ML-KEM/ML-DSA are used through the cryptography package; this is not evidence of FIPS module validation. Do not deploy unreviewed post-quantum replacements to live systems.

Report an issue privately through an appropriate repository disclosure channel once the author publishes the repository.

## v2 scope

Three-role keys are generated and verified locally; role names and distinct keys do not establish independent truth. Synthetic self-issued pins are not an external trust root. The staged solver knows simulated readiness release times; it does not autonomously approve a deployment. The record harness is **in-process, not a network protocol**. It deliberately omits production identity, negotiated transcript security, key lifecycle, persistence, HSM, banking message schemas and operational authorization. Do not reuse demonstration cryptographic framing, nonce policy or local pinning as a protocol design. The experimental queue is not bank capacity, and no human or real-money transaction was involved.
