---
name: pin-builds
description: >-
  Use when asked which Lightwell builds patch a pinned package version,
  or which rhlw baselines and predisclosure builds exist for that pin.
user-invocable: true
---

# List Lightwell builds for one pinned version

Run the examples from the user's project so relative input paths work. The helper path uses `${CLAUDE_SKILL_DIR}` because it works with both a local checkout and an installed plugin.

Find the `rhlw` baselines and `.n` builds that patch one upstream version, and list the CVEs on each. Leave the version choice to the user.

Credentials, roles, and the 403 / 428 setup live in [network-api](../network-api/SKILL.md). How to read one version string lives in [explain-version](../explain-version/SKILL.md). Pass `--json`. The table view omits `upstream`.

## Find the builds

`--name` is a substring. Keep rows whose `name` is the artifact the user named. A Maven row also has `group`. For advisories, `--package-name` is `group:name`, such as `org.springframework:spring-beans`. `spring-beans` or `jsoup` alone returns no advisories. Python and npm use `name`.

```bash
python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" package-versions \
  --name spring-beans --json
```

A row stores the upstream version in `version` and the Lightwell suffix in `release`. Keep a row whose `version` is the pin. An empty `release` is the validated rebuild of that pin. Read stream markers from `release`. The published build compared with `fixed_versions` is both fields joined:

| Ecosystem | `version` | `release` | Published build |
|-----------|-----------|-----------|-----------------|
| Java | `5.3.39` | `rhlw-00001` | `5.3.39.rhlw-00001` |
| Java, qualifier | `1.2.5.Final` | `rhlw-00001` | `1.2.5.Final-rhlw-00001` |
| Python | `1.2.3` | `rhlw.1` | `1.2.3+rhlw.1` |
| Python, existing local | `1.0+upstream.1` | `rhlw.1` | `1.0+upstream.1.rhlw.1` |
| npm | `1.2.3` | `rhlw.3` | `1.2.4-rhlw.3` |

On npm, builds of pin `X.Y.Z` are published as `X.Y.(Z+1)-rhlw…`. Say that when you show them. A higher Java, Python, or npm baseline of the same pin is a later backport. A `.n` / `-n-` build belongs to the baseline it names. Do not pass `--latest-release`.

No matching row means this account's data has no Lightwell build of that pin. Say that.

## CVE list for each build

`--package-version` filters by the upstream pin, not the Lightwell build. Query the pin once. For an npm pin `1.2.3`, that value is still `1.2.3`, even though the builds are named `1.2.4-rhlw…`.

```bash
python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" advisories \
  --package-name org.springframework:spring-beans --package-version 5.3.39 --json
```

Give a build the advisories whose `fixed_versions` contains the published build from the table above. Do not match `fixed_versions` against `version` alone. `package_version` on the advisory is the upstream pin. Read `advisory_id`, `severity`, `summary`, and `upstream`. `upstream` holds upstream CVE ids. An `LW-` novel is not in that array. No matching advisory means there is no CVE list for that build. Passing the full build as `--package-version` returns nothing and is the wrong query.

## How to answer

Group the builds by stream. Markers, in order: `xp` as its own segment is `ex-patch`, else `n` as its own segment is `predisclosure`, else `rhlw` is `remediated`.

- **`remediated`.** Disclosed backports of this pin. Cumulative, compatible drop-in. Paying customers and academia.
- **`predisclosure`.** Opt-in builds on a baseline. Novels and silent backports can share one. This list does not name the novels. A later baseline can supersede these builds.
- **`ex-patch`.** API-breaking. Explicit pin.

For each build, give the full version and its `upstream` CVE ids. When the plain upstream version is also in the rows, name it once as the `validated` rebuild. Do not recommend a version.
