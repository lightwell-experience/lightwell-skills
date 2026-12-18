# Lightwell skills

Lightwell skills help an agent find Lightwell package and security data, and explain the results.

Ask the agent in plain language. It chooses the skill, fetches the data, asks you for anything it still needs, such as access or which package or version you mean, and explains how to read the answer.

## Install in Claude Code

The plugin includes all six skills and their Python helper. You need Python 3, Git and Claude Code. Choose one installation method.

### Install from GitHub

In an interactive Claude Code terminal (v2.1.337 or later), enter this command to install the plugin for your user account.

```text
/plugin install lightwell-experience/lightwell-skills
```

For older versions with marketplace support, run these commands one at a time in Claude Code.

```text
/plugin marketplace add lightwell-experience/lightwell-skills
/plugin install lightwell-skills@lightwell-skills
/reload-plugins
```

Open `/plugin` and check **Installed**. See [Claude Code’s installation guide](https://code.claude.com/docs/en/plugins/install) for other scopes and updates.

### Try a local checkout for one session

Run these commands in your shell from the directory containing your application and the skills checkout. Skip the clone if you already have it.

```sh
git clone https://github.com/lightwell-experience/lightwell-skills.git
claude --plugin-dir ./lightwell-skills
```

If you start Claude inside an application alongside the clone, use `claude --plugin-dir ../lightwell-skills`. An absolute path also works. This loads your local changes for that session.

### Make your first query

Follow the [service account setup](.claude/skills/network-api/SKILL.md#one-time-setup-service-account--group) or [use your own Red Hat account](.claude/skills/network-api/SKILL.md#alternative-authenticate-as-your-own-user-account). Export credentials in the shell before starting Claude Code. Keep secrets out of prompts and project files.

From your application directory, ask Claude in plain language or invoke the skill directly.

```text
/lightwell-skills:network-api Which builds of commons-io:commons-io 2.11.0 are available in Lightwell? Group them by repository.
```

If you use an offline token, run this check inside Claude Code with the leading `!`. It reports only whether Python received a nonempty value.

```text
!python3 -c 'import os; print("set" if os.getenv("LW_OFFLINE_TOKEN") else "missing")'
```

If the result is `missing`, exit Claude Code, export the variable in your terminal, and start a new session. If it is `set`, ask Claude to run the lookup using the existing environment. The helper reads the token directly.

## Data you can search for

Lightwell publishes Java (Maven), Python, and npm packages. These skills read that catalog from the Lightwell Network on [console.redhat.com](https://console.redhat.com):

- **Packages and builds**: What is published, including rebuilds and patched builds of a version that you already pin.
- **Advisories and vulnerabilities**: The CVEs that a build addresses, and whether a `CVE-` or `LW-` id is fixed, and on which packages.
- **Publication streams**: Validated (upstream rebuilds), remediated (disclosed backports), and predisclosure (opt-in fixes on those backports), plus the repository that serves each one.
- **The difference between two releases**: The CVEs that a later Lightwell build adds.

The agent reports what is published and what each result means. You choose which version or stream to adopt.

## Sample prompts

Try one of these, or describe your own case the same way:

| Prompt | Skill |
| --- | --- |
| Is `CVE-2022-22965` fixed in Lightwell, and which packages does it affect? | [triage-cve](.claude/skills/triage-cve/SKILL.md) |
| What does `5.3.39.rhlw-00003-n-00001` mean? | [explain-version](.claude/skills/explain-version/SKILL.md) |
| Which Lightwell builds patch `spring-beans` `5.3.39`? | [pin-builds](.claude/skills/pin-builds/SKILL.md) |
| What changed between two `rhlw` releases of a package? | [remediation-changelog](.claude/skills/remediation-changelog/SKILL.md) |
| Which repository should I configure for remediated Maven content? | [stream-repositories](.claude/skills/stream-repositories/SKILL.md) |
| List the Jackson packages Lightwell has published. | [network-api](.claude/skills/network-api/SKILL.md) |

The full catalog is in [SKILLS.md](SKILLS.md).

## Access

Queries need a Red Hat identity that can view repositories. You can use a service account or your own user account. The first time you ask, the agent explains how to set that up. Predisclosure results are visible only when the account is entitled to them.

Python 3 is the only thing you need to install. The skills use a small script in this repository, and the agent runs it for you.

## For contributors

See [CONTRIBUTING.md](CONTRIBUTING.md) for how to add a skill.
