---
name: stream-repositories
description: >-
  Use when asked which Lightwell repository to configure for validated,
  remediated, or predisclosure content, or which repository supplies
  backports only.
user-invocable: true
---

# List Lightwell repositories by stream

Run the examples from the user's project so relative input paths work. The helper path uses `${CLAUDE_SKILL_DIR}` because it works with both a local checkout and an installed plugin.

Show the repositories for each publication stream and what that stream promises. Leave the choice of stream to the user.

Credentials, roles, and the 403 / 428 setup live in [network-api](../network-api/SKILL.md). Pass `--json`.

## Query

`repositories` has no security-level filter. Pass `--content-type` when the user names an ecosystem, then group the rows by `security_level`.

```bash
python3 "${CLAUDE_SKILL_DIR}/../../../scripts/fetch_lightwell_packages.py" repositories \
  --content-type maven --json
```

`content-type` is `maven`, `python`, or `npm`. Omit it to list every ecosystem. Report `name`, `content_type`, `security_level`, `url`, and `package_count` for each repository.

An empty `predisclosure` group can mean the account lacks the predisclosure entitlement. Say that when the group is empty.

## What each stream promises

| `security_level` | Promise |
|------------------|---------|
| `validated` | Upstream rebuilds. Same content as upstream, published from Red Hat infrastructure. Pin the upstream version. |
| `remediated` | Disclosed backports only. Compatible drop-in for that upstream version. Paying customers and academia. Pin the `rhlw` baseline. |
| `predisclosure` | Those backports plus predisclosure fixes. Opt-in. Novels and silent backports can share a `.n` build, and a later baseline can supersede it. Pin the `.n` build. |

Backports only are the `remediated` repositories. Backports plus predisclosure fixes are the `remediated` and `predisclosure` repositories together. Predisclosure builds sit on backport baselines.

When the user names one stream, lead with that group, then list the other groups that the command returned. Report a `security_level` outside this table as the API returned it. Do not tell the user which stream to configure.
