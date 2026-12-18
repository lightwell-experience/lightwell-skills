---
name: explain-version
description: >-
  Use when asked what a Lightwell version string means, which stream an
  rhlw, .n, or xp suffix belongs to, or which upstream version an npm
  rhlw build patches.
user-invocable: true
---

# Explain a Lightwell version string

Run the examples from the user's project so relative input paths work. The helper path uses `${CLAUDE_SKILL_DIR}` because it works with both a local checkout and an installed plugin.

Read the stream and the upstream version from the string. When the user also names a package, add the CVE ids that build addresses. Leave any upgrade choice to the user.

Credentials, roles, and the 403 / 428 setup live in [network-api](../network-api/SKILL.md). Pass `--json`. The table view omits `upstream`.

## Read the string

A string with no `rhlw` is the upstream version on the `validated` stream. Lightwell did not patch that pin.

When `rhlw` is present, the upstream version is the part before the Lightwell suffix, and the suffix is the stream:

| Ecosystem | Version | Patches | Suffix |
|-----------|---------|---------|--------|
| Java | `1.2.3.rhlw-00003` | `1.2.3` | `.rhlw-00003` |
| Java, existing qualifier | `1.2.5.Final-rhlw-00001` | `1.2.5.Final` | `-rhlw-00001` |
| Python | `1.2.3+rhlw.1` | `1.2.3` | `+rhlw.1` |
| Python, existing local | `1.0+upstream.1.rhlw.1` | `1.0+upstream.1` | `.rhlw.1` |
| npm | `1.2.4-rhlw.3` | `1.2.3` | `-rhlw.3` |

On npm the number before `-rhlw` is the upstream patch plus one. `1.2.4-rhlw.3` patches `1.2.3`. Say that whenever you show an npm `rhlw` version. When that number is `0`, say the string does not name its upstream patch.

Java counters are zero-padded. `rhlw-00037` sorts after earlier baselines. It does not mean 36 baselines came before it. Python and npm use the bare number: `rhlw.1`.

After `rhlw`, read the markers in this order. `xp` as its own segment (`-xp-` or `.xp.`) is `ex-patch`. Else `n` as its own segment (`-n-` or `.n.`) is `predisclosure`. Else the version is `remediated`.

| Stream | What to tell the user |
|--------|------------------------|
| `validated` | Upstream rebuild. Provenance from Red Hat infrastructure. |
| `remediated` | Disclosed backport. Cumulative, compatible drop-in for that upstream version. Paying customers and academia. |
| `predisclosure` | Predisclosure build on that backport baseline. Opt-in. Novels and silent backports can share it. A later baseline can supersede it. |
| `ex-patch` | API-breaking fix. Explicit pin. This stream is defined and not built as a normal repository. |

`.n` / `-n-` does not mean the patch was newly drafted, and it does not mean the build is under embargo.

## CVE list

Ask for the package name when the user did not give one. The version string has no CVE ids. For Maven, `--package-name` is `group:artifact`, such as `org.springframework:spring-beans`. The artifact alone returns no advisories. When the user names only the artifact, take `group` from a `package-versions` row and query `group:name`. On that row, `version` is the upstream version and `release` is the Lightwell suffix. The full build in `fixed_versions` is those fields joined, as in [network-api](../network-api/SKILL.md).

`--package-version` filters by the upstream version, not the Lightwell build. Pass the upstream version parsed above (`5.3.39` for `5.3.39.rhlw-00003-n-00001`, `1.2.3` for `1.2.4-rhlw.3`).

```bash
python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" advisories \
  --package-name org.springframework:spring-beans --package-version 5.3.39 --json
```

Keep an advisory only when `fixed_versions` contains the full build string. `package_version` on the advisory is the upstream version. Read `advisory_id`, `severity`, `summary`, and `upstream`. `upstream` is the CVE list for that release. An `LW-` novel is not in that array. No matching advisory means this account's data has no CVE list for that build. Passing the full build as `--package-version` returns nothing and is the wrong query. Do not invent ids, and do not recommend a version.
