# Skills lock

Where every skill in `.agents/skills/` came from. All of them were copied from the IPOLENS project on 2026-12-05, with no network download.
After changing anything here, run `powershell -File scripts/sync-claude.ps1` (or `bash scripts/sync-claude.sh`) so Claude Code picks it up.

| Skill | Source | Version / commit | License |
|---|---|---|---|
| archify | https://github.com/tt-a1i/archify (`archify/` package dir, the same layout `npx skills add https://archify.si --skill archify` installs) | 3.3.0 (`skill-release.json`) | Apache-2.0 (see `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`) |
| security-audit | https://github.com/cloudflare/security-audit-skill (`skills/security-audit/`) | `c1c8a8c1471069fb0e188eeaff69b8e8db6564a8` | MIT (see `LICENSE`) |
| codebase-mapper, context-compressor, context-fetch, context-health-monitor, debugger, empirical-validation, executor, plan-checker, planner, subagent-delegation, token-budget, verifier | https://github.com/toonight/get-shit-done-for-antigravity (GSD) | as vendored in IPOLENS commit `d79d70c` (2026-11-30) | upstream repo license |

Other GSD parts from the same source: `.agent/workflows/`, `.agents/agents/`, `.gsd/templates/`, `.gsd/examples/`, `GSD-STYLE.md`, `adapters/`, `.gemini/GEMINI.md`, `scripts/validate-*`.

## Updating
- Archify: `npx -y skills@latest add https://archify.si --skill archify --agent claude-code --copy` (project scope). Then run `node .agents/skills/archify/bin/archify.mjs doctor`.
- security-audit: copy `skills/security-audit/` from a fresh clone of the Cloudflare repo over `.agents/skills/security-audit/`, then update the commit in the table above.
- GSD: run `/gsd:update`. It clones toonight/get-shit-done-for-antigravity.

## Not installed separately
In IPOLENS, `.agents/skills/security-audit-skill` is a full clone of the Cloudflare repo. Its skill is byte-for-byte identical to `.agents/skills/security-audit`, so it was left out here to avoid registering the same skill name twice.
