# Language and tool review template

Use this short review for each new project component or substantial refactor.

## Component

- Name and layer:
- Security and performance goal:
- Hardware or platform dependency:
- Required ABI or wire format:

## Language comparison

| Candidate | Fit | Cost or risk | Decision |
|---|---|---|---|
| Rust | Memory safety, concurrency, parsing and latency | Toolchain, FFI and Android packaging | |
| C/C++ | Existing kernel, vendor, graphics or NDK ABI | Memory-safety burden | |
| Kotlin/Java | Android framework and UI contracts | Runtime overhead or JNI boundary | |
| Python/shell | Orchestration and offline analysis | Not suitable for privileged long-running services | |

## Tool and skill review

- Relevant installed skills:
- Relevant plugins or integrations:
- Source and dependency pins:
- Tests and measurement plan:
- Licensing review:

## Decision

State the selected language, why it meets the resource and security goals, the
boundary to existing code, and what evidence is still required before release.
