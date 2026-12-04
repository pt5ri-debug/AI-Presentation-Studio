# Security Baseline

- Keep Electron nodeIntegration disabled.
- Keep contextIsolation enabled.
- Keep sandbox enabled where compatible.
- Expose only narrowly scoped preload methods.
- Validate backend inputs.
- Bind local API services to 127.0.0.1 by default.
- Never commit `.env` files or credentials.
- Do not execute model-generated shell commands.
- Do not upload project files without explicit user consent.
- Log operational metadata without logging secrets or sensitive document contents.
