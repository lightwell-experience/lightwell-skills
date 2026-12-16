---
name: remediation-changelog
description: >-
  Use when asked what changed between two Lightwell versions of a package,
  which CVEs an rhlw baseline adds, or for a remediation changelog.
user-invocable: true
---

# Compare two Lightwell releases of one package

Show the CVE difference between two published versions. `upstream` on each advisory is the CVE list for that release. Leave the version choice to the user.

Credentials, roles, and the 403 / 428 setup live in [network-api](../network-api/SKILL.md). Stream meanings for a single id live in [triage-cve](../triage-cve/SKILL.md). Run the commands below from the repository root. Always pass `--json`. The table view omits `upstream`.

## Resolve the two versions

A baseline number is not a release by itself. `rhlw-0001` and `rhlw-0002` are backport baselines of one upstream version. The same baseline number can exist on many upstream versions.

| Ecosystem | Baseline 1 | Baseline 2 | Predisclosure on baseline 2 |
|-----------|------------|------------|-----------------------------|
| Java | `5.3.39.rhlw-00001` | `5.3.39.rhlw-00002` | `5.3.39.rhlw-00002-n-00001` |
| Python | `5.3.39+rhlw.1` | `5.3.39+rhlw.2` | `5.3.39+rhlw.2.n.1` |
| npm | `5.3.40-rhlw.1` patches `5.3.39` | `5.3.40-rhlw.2` | `5.3.40-rhlw.2.n.1` |

Java counters are zero-padded. `rhlw-00001` is baseline 1. Python and npm use the bare number: `rhlw.1`. On npm, `5.3.40-rhlw.1` patches `5.3.39`, not `5.3.40`. Say that when you show an npm version.

When the user names a package and two baselines, list versions first and keep rows whose `name` is the artifact they named. `--name` is a substring. A package-version row stores the upstream version in `version` and the Lightwell suffix in `release`. Match the baseline in `release`, not in `version`. The published build is `version` and `release` joined: Java `5.3.39` and `rhlw-00001` make `5.3.39.rhlw-00001` (`1.2.5.Final` joins with `-`); Python `1.2.3` and `rhlw.1` make `1.2.3+rhlw.1`; npm `1.2.3` and `rhlw.1` make `1.2.4-rhlw.1`. For a Maven advisory, `--package-name` is `group:name`, such as `org.springframework:spring-beans`. The artifact alone returns no advisories.

```bash
python3 scripts/fetch_lightwell_packages.py package-versions \
  --name spring-beans --json
```

Match the baseline number inside `release`, using the encoding for that ecosystem. When more than one upstream `version` has that baseline, list the published builds and stop. Do not pick one.

The later version is the one that sorts higher in that ecosystem: a higher baseline supersedes a lower one, and a plain baseline supersedes `.n` builds of an earlier baseline. Compare the two versions the user named. Do not pass `--latest-release`.

## Advisories recorded on one release

`remediations` lists the advisories stored on one exact Python, Maven, or npm release that is currently mirrored in a remediated or predisclosure repository. Pass `--release-version` as the full build. For npm, `--package-name` is `@scope/name` or the unscoped name. An empty advisory list means nothing is recorded on that release. The comparison below still reads `upstream` from `advisories` whose `fixed_versions` contain each full build.

## Query the advisories

`--package-version` filters by the upstream version, not the Lightwell build. Pass the upstream version parsed from the build: `5.3.39` for `5.3.39.rhlw-00001`, and `1.2.3` for `1.2.4-rhlw.3`. Two builds of the same upstream share one query.

```bash
python3 scripts/fetch_lightwell_packages.py advisories \
  --package-name org.springframework:spring-beans --package-version 5.3.39 --json
```

Keep an advisory for a build only when `fixed_versions` contains the published build joined from `version` and `release`. Do not match `fixed_versions` against `version` alone. `package_version` on the advisory is the upstream version. Read `advisory_id`, `severity`, `summary`, `fixed_versions`, and `upstream`. `upstream` holds upstream CVE ids. An `LW-` novel is not in that array.

No advisory whose `fixed_versions` contains the build means this account's data has no CVE list for it. Passing the full build as `--package-version` returns nothing and is the wrong query. Do not invent ids.

## How to answer

Name the package, both full versions, which one is later, and the stream of each version. Markers, in order: `xp` anywhere is `ex-patch`, else `n` is `predisclosure`, else `rhlw` is `remediated`, else `validated`.

Split the two `upstream` lists:

- **Only in the later release.** CVEs that release adds.
- **In both.** CVEs already addressed by the earlier release.
- **Only in the earlier release.** CVEs the later list no longer includes. A newer backport baseline can drop a predisclosure fix once upstream has superseded it.

When both versions are plain `rhlw` baselines, the CVEs added in the later release are disclosed backports. When either version contains `.n` / `-n-`, say this diff does not list novels. When either version contains `xp`, say that version is an ex-patch, not a normal backport.

The later `upstream` list is the CVE set that release addresses. This API does not return the patch set. Do not describe patches, and do not recommend a version.
