# AI Routing – Planned

The AI Orchestrator will select a provider per task using:
- User privacy preference
- Provider availability
- Task complexity
- Output schema support
- Latency and estimated cost
- User-configured model preference

Local-first behavior is preferred when configured. Cloud execution must require
explicit consent and must disclose which data will be transmitted.

Provider adapters must return validated structured outputs and normalized errors.
