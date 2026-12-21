# Security Policy

## Supported Versions

Security and formal safety-contract fixes are maintained on the latest `main` branch and active `0.1.x` releases of
`aegis-spark`:

| Version | Supported | Notes |
| :--- | :--- | :--- |
| `0.1.x` (`main`) | Yes | Active SPARK Ada 2022 Gold proofs, ISO C23 / C++23 ABI, and Python 3.15 package |
| `< 0.1.0` | No | Pre-release prototypes |

## Reporting a Vulnerability

**Do not open a public GitHub Issue or Pull Request for suspected security or safety-kernel bypass vulnerabilities.**

Please report vulnerabilities privately through **GitHub Private Vulnerability Reporting**:

1. Navigate to <https://github.com/jamielapointe/aegis-spark/security/advisories/new>.
2. Include a minimal reproducible proof of concept (failing `gnatprove` Verification Condition, C23/C++23 GoogleTest or
   sanitizer trace, Hypothesis counterexample, or CI workflow reproduction), affected target platform(s) (`linux-64`,
   `linux-aarch64`, `osx-arm64`, `qnx-aarch64`, or `qemu-virt-aarch64`), and potential safety or memory-integrity
   impact.

### Response Timeline

- **Initial acknowledgment**: Within **72 hours** of private submission.
- **Triage & reproduction verdict**: Within **7 calendar days**.
- **Remediation & coordinated disclosure**: Patches are verified against Gold-level `gnatprove` (`cvc5`, `z3`,
  `altergo`), AddressSanitizer/UndefinedBehaviorSanitizer (`ci-debug`), ThreadSanitizer (`ci-tsan`), and Hypothesis
  stateful fuzzing prior to advisory publication.

## In-Scope Security & Functional-Safety Findings

- **Formal Proof & FFI Soundness**: Any bypass of `Potentially_Invalid` / `'Valid` ingress checks, unproved Verification
  Conditions masked by project files, ABI size/alignment/offset mismatches across SPARK Ada 2022, ISO C23, ISO C++23, or
  Python `ctypes`, or violation of fail-safe zero-torque latching (`State_Fault_Estop`).
- **Concurrency & Memory Safety**: Lock-free `<stdatomic.h>` SPSC mailbox race conditions, strict-aliasing undefined
  behavior, out-of-bounds memory accesses, or unbounded stack/heap allocations on real-time paths.
- **Supply Chain & Secret Hygiene**: Unpinned GitHub Actions or pre-commit hooks, disabled Gitleaks rules, or credential
  exposure.
