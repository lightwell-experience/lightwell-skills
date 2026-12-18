---
name: triage-cve
description: >-
  Use when asked whether a CVE- or LW- id is fixed in Lightwell, which
  packages it affects, which stream (validated, remediated, predisclosure)
  holds the fix, or which CVEs an advisory lists in upstream.
user-invocable: true
---

# Triage a Lightwell vulnerability id

Run the examples from the user's project so relative input paths work. The helper path uses `${CLAUDE_SKILL_DIR}` because it works with both a local checkout and an installed plugin.

Answer "is this fixed in Lightwell?" from the Network API. Present the rows and what each stream promises. Leave the version choice to the user.

Credentials, roles, and the 403 / 428 setup live in [network-api](../network-api/SKILL.md). Always pass `--json`. The table view omits `upstream`, and that array is the CVE list for the advisory.

## Classify the id first

| Id | Meaning |
|----|---------|
| `LW-…` | A novel. The fix belongs on `predisclosure`, in a version whose Lightwell suffix contains `.n` / `-n-`. It does not belong on `remediated`. |
| `CVE-…` | A public CVE. The stream of the resolving versions says where the fix was published. The prefix does not say backport or novel. |
| `RHLW-…` | An advisory id, not a vulnerability id. Run `advisories --advisory-id` and read `upstream`. Stop the triage procedure. |

`LW-` and `RHLW-` are different prefixes. Do not treat an advisory id as a novel.

## Query

Substitute the id. Run all five. Add `--name <substring>` only when the user named a package, then keep rows whose name actually matches — `--name` is a substring.

```bash
python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" package-versions \
  --resolves-cve CVE-2022-22965 --security-level remediated --json

python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" package-versions \
  --resolves-cve CVE-2022-22965 --security-level predisclosure --json

python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" package-versions \
  --resolves-cve CVE-2022-22965 --security-level validated --json

python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" package-versions \
  --vulnerable-to-cve CVE-2022-22965 --json

python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" advisories \
  --cve-id CVE-2022-22965 --json
```

Do not pass `--latest-release`. That filter uses an older baseline / novel / hotfix ordering and hides the other builds.

`resolves_cve`, `vulnerable_to_cve`, and `cve_id` are documented as CVE ids. The script also sends `resolves_cve_id` and `vulnerable_to_cve_id` with the same value. A backend that reads only one spelling still filters. When the id is `LW-…` and a call is rejected, say so. Do not invent versions for that id. Do not treat an unfiltered version list as the builds that fix the id or remain vulnerable to it.

An empty `predisclosure` result can mean the account lacks the predisclosure entitlement. For an `LW-` id, say the fix is not visible to this account or is not published. Do not call that "not a novel" or "not fixed."

## Read the version string

The version string is the publication tier. `.n` / `-n-` means the predisclosure tier (novels and silent backports can share one build). It does not mean the patch was newly drafted, and it does not mean the build is under embargo. Patch origin for a `CVE-` id on that tier is not in this API.

Check the markers in this order: `xp` anywhere, else `n`, else `rhlw`, else none.

| Markers | Stream | What to tell the user |
|---------|--------|------------------------|
| none | `validated` | Upstream rebuild. Lightwell did not patch this pin. |
| `rhlw` only | `remediated` | Disclosed backport. Cumulative, compatible drop-in for that upstream version. Paying customers and academia. |
| `n`, no `xp` | `predisclosure` | Predisclosure build on that backport baseline. Opt-in. Compatible, and a later baseline can supersede it. |
| `xp` | `ex-patch` | API-breaking fix. Explicit pin. This stream is defined and not built as a normal repository. |

Encodings:

- **Java.** `1.2.3.rhlw-00003`, `1.2.3.rhlw-00003-n-00001`, `1.2.3.rhlw-00003-xp-00001`. A version that already has a qualifier joins with a hyphen: `1.2.5.Final-rhlw-00001`. Counters are zero-padded so Maven sorts them. `rhlw-00037` sorts after earlier baselines; it does not mean there were 36 earlier ones.
- **Python.** `1.2.3+rhlw.1`, `1.2.3+rhlw.1.n.1`. An existing local segment is folded in: `1.0+upstream.1.rhlw.1`.
- **npm.** The qualifier hangs on the next patch version. `1.2.4-rhlw.3` patches `1.2.3`, not `1.2.4`. Say that whenever you show an npm `rhlw` version. `1.2.4-rhlw.3.n.1` is the predisclosure build of that same pin.

The `--security-level` you queried is the repository stream. When the parsed tier and that stream disagree, report both.

A package-version row does not store the published build in `version`. `version` is the upstream version. `release` is the Lightwell suffix. Read the stream markers above from `release`, and from the joined build for npm because the patch bump is not in `release`. Join the fields the same way before comparing them to `fixed_versions`: Java `5.3.39` and `rhlw-00001` make `5.3.39.rhlw-00001` (`1.2.5.Final` joins with `-`); Python `1.2.3` and `rhlw.1` make `1.2.3+rhlw.1`; npm `1.2.3` and `rhlw.3` make `1.2.4-rhlw.3`. An empty `release` is the upstream version itself.

## Read the advisory

Each advisory is one cumulative release. `package_version` is the upstream version. The Lightwell builds that release fixes are in `fixed_versions`. For Maven, `package_name` is `group:artifact`. Compare it with `group` and `name` on the version row, not with `name` alone.

Join an advisory to a version row when the package name matches and `fixed_versions` contains the build joined from that row's `version` and `release`. Do not join on `package_version`, and do not match `fixed_versions` against `version` alone. A row with `version` `5.3.39` and `release` `rhlw-00001` matches an advisory whose `fixed_versions` lists `5.3.39.rhlw-00001`.

`upstream` is the list of CVE ids that release addresses. Quote the id the user asked about when it is in the list, and name the other ids as the rest of that cumulative build. Also report `advisory_id`, `severity`, `summary`, and `fixed_versions`.

`upstream` holds upstream CVE ids. An `LW-` novel with no public CVE will not appear there.

## How to answer

Group version rows by ecosystem and package name.

- **Resolving `remediated` versions** (`rhlw` baseline only). The public CVE is fixed by a disclosed backport. Name the versions. From the matching advisory, list `upstream`.
- **Resolving `predisclosure` versions** (`.n` / `-n-`). The fix is published on the predisclosure stream. An `LW-` id is a novel, so say that. A `CVE-` id here is predisclosure content; say that the version string does not distinguish a silent backport from a novel.
- **Resolving `validated` versions only**, at a newer upstream version, with no `rhlw` build of the pinned version. Upstream fixed it. Lightwell has not published a patch of the earlier pin. Taking the fix means moving to that upstream version.
- **`vulnerable_to_cve` rows.** Those versions are still vulnerable. A package can have both vulnerable versions and later resolving versions.
- **No resolving rows in any stream.** Not in the data this account can see. For `predisclosure`, include the entitlement caveat above.

An `LW-` id that resolves on `remediated` contradicts the publication model (novels stay on `predisclosure`). Show the rows and say that.

Do not pick a version, a stream, or an upgrade for the user. Do not describe a `.n` build as embargoed.
