# Skills index

Every skill in this repository lives under `.claude/skills/<name>/SKILL.md`. This file
is the catalog. When you add or rename a skill, update the table below in the same change.

| Skill | Type | User-invocable | Description |
|-------|------|:--------------:|-------------|
| [explain-version](.claude/skills/explain-version/SKILL.md) | Technique | ✓ | Read a Lightwell version string: which stream it belongs to, which upstream version it patches, and which CVEs that build lists. |
| [network-api](.claude/skills/network-api/SKILL.md) | Reference | ✓ | Look up Lightwell packages, versions, remediations, Maven, Python, and npm files, advisories, terms, clearinghouse submissions, and coverage reports from the Lightwell Network API. |
| [pin-builds](.claude/skills/pin-builds/SKILL.md) | Technique | ✓ | List the Lightwell baselines and predisclosure builds that patch one pinned package version, with the CVEs on each. |
| [remediation-changelog](.claude/skills/remediation-changelog/SKILL.md) | Technique | ✓ | Compare two Lightwell versions of one package and list which CVEs the later release adds. |
| [stream-repositories](.claude/skills/stream-repositories/SKILL.md) | Technique | ✓ | List Lightwell repositories by validated, remediated, and predisclosure, and state what each stream promises. |
| [triage-cve](.claude/skills/triage-cve/SKILL.md) | Technique | ✓ | Decide whether a CVE- or LW- id is fixed in Lightwell, which stream holds the fix, and which CVEs an advisory lists. |

## Legend

- **Type** — one of `Reference` (API/command docs), `Technique` (a concrete how-to),
  or `Pattern` (a way of thinking about a problem). See [`CONTRIBUTING.md`](CONTRIBUTING.md).
- **User-invocable** — whether the skill sets `user-invocable: true` so it can be run
  directly as `/<name>`.
