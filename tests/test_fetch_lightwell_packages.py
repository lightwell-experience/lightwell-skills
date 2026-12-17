"""Offline checks for scripts/fetch_lightwell_packages.py.

Authentication tests stub the exchange helpers or the HTTP transport.
"""

from __future__ import annotations

import ast
import io
import os
import py_compile
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import contextmanager, redirect_stdout
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "fetch_lightwell_packages.py"
sys.path.insert(0, str(ROOT / "scripts"))

import fetch_lightwell_packages as fetch  # noqa: E402

CRED_KEYS = (
    "LW_BEARER_TOKEN",
    "LW_OFFLINE_TOKEN",
    "LW_CLIENT_ID",
    "LW_CLIENT_SECRET",
    "CONSOLE_CLIENT_ID",
    "CONSOLE_CLIENT_SECRET",
)


@contextmanager
def credential_env(**values: str):
    """Expose only the credential variables passed in."""
    with patch.dict(os.environ, {}, clear=False):
        for key in CRED_KEYS:
            os.environ.pop(key, None)
        os.environ.update(values)
        yield


def namespace(**flags):
    return SimpleNamespace(
        token=flags.get("token"),
        offline_token=flags.get("offline_token"),
        client_id=flags.get("client_id"),
        client_secret=flags.get("client_secret"),
    )


def top_level_imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                raise AssertionError(f"{path.name} uses a relative import")
            if node.module:
                modules.append(node.module.split(".")[0])
    return modules


class FetchScriptTest(unittest.TestCase):
    def test_byte_compiles(self):
        py_compile.compile(str(SCRIPT), doraise=True)

    def test_imports_stay_in_the_standard_library(self):
        allowed = sys.stdlib_module_names | {"__future__"}
        for path in sorted((ROOT / "scripts").glob("*.py")):
            for name in top_level_imports(path):
                self.assertIn(name, allowed, f"{path.name} imports {name}")

    def test_help_exits_zero_for_every_command(self):
        env = os.environ.copy()
        for key in CRED_KEYS:
            env.pop(key, None)
        # Keep the usage line's {command,command} group on one line.
        env["COLUMNS"] = "500"
        top = subprocess.run(
            [sys.executable, str(SCRIPT), "--help"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        self.assertEqual(top.returncode, 0, top.stderr)
        match = re.search(r"\{([^}]+)\}", top.stdout)
        self.assertIsNotNone(match, top.stdout)
        commands = match.group(1).split(",")
        self.assertIn("packages", commands)
        for command in commands:
            result = subprocess.run(
                [sys.executable, str(SCRIPT), command, "--help"],
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
                env=env,
            )
            self.assertEqual(result.returncode, 0, f"{command}\n{result.stderr}")

    def test_missing_credentials_exit_before_any_network_call(self):
        env = os.environ.copy()
        for key in CRED_KEYS:
            env.pop(key, None)
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "packages"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("missing credentials", result.stderr)

        with patch.dict(os.environ, {}, clear=True):
            with patch.object(sys, "argv", ["fetch_lightwell_packages.py", "packages"]):
                with patch.object(
                    fetch.urllib.request,
                    "urlopen",
                    side_effect=AssertionError("network call"),
                ):
                    with self.assertRaises(SystemExit) as caught:
                        fetch.main()
        self.assertIn("missing credentials", str(caught.exception))

    def resolve(self, env=None, **flags) -> str:
        with credential_env(**(env or {})):
            with patch.object(
                fetch.urllib.request, "urlopen", side_effect=AssertionError("network call")
            ):
                with patch.object(
                    fetch, "get_bearer_token", side_effect=lambda client_id, secret: f"sa:{client_id}:{secret}"
                ):
                    with patch.object(
                        fetch,
                        "get_token_from_offline_token",
                        side_effect=lambda token: f"off:{token}",
                    ):
                        return fetch.resolve_token(namespace(**flags))

    def test_explicit_flag_beats_lower_tier_environment(self):
        everything = {
            "LW_BEARER_TOKEN": "env-bearer",
            "LW_OFFLINE_TOKEN": "env-offline",
            "LW_CLIENT_ID": "env-id",
            "LW_CLIENT_SECRET": "env-secret",
        }
        self.assertEqual(
            self.resolve(
                token="flag-token",
                offline_token="flag-offline",
                client_id="flag-id",
                client_secret="flag-secret",
                env=everything,
            ),
            "flag-token",
        )
        self.assertEqual(
            self.resolve(offline_token="flag-offline", env=everything),
            "off:flag-offline",
        )
        self.assertEqual(
            self.resolve(client_id="flag-id", client_secret="flag-secret", env=everything),
            "sa:flag-id:flag-secret",
        )
        self.assertEqual(
            self.resolve(client_id="flag-id", env=everything),
            "sa:flag-id:env-secret",
        )
        self.assertEqual(
            self.resolve(client_secret="flag-secret", env=everything),
            "sa:env-id:flag-secret",
        )

    def test_environment_order_is_bearer_then_offline_then_service_account(self):
        self.assertEqual(
            self.resolve(
                env={
                    "LW_BEARER_TOKEN": "env-bearer",
                    "LW_OFFLINE_TOKEN": "env-offline",
                    "LW_CLIENT_ID": "env-id",
                    "LW_CLIENT_SECRET": "env-secret",
                }
            ),
            "env-bearer",
        )
        self.assertEqual(
            self.resolve(
                env={
                    "LW_OFFLINE_TOKEN": "env-offline",
                    "LW_CLIENT_ID": "env-id",
                    "LW_CLIENT_SECRET": "env-secret",
                }
            ),
            "off:env-offline",
        )
        self.assertEqual(
            self.resolve(env={"LW_CLIENT_ID": "env-id", "LW_CLIENT_SECRET": "env-secret"}),
            "sa:env-id:env-secret",
        )
        self.assertEqual(
            self.resolve(
                env={"CONSOLE_CLIENT_ID": "console-id", "CONSOLE_CLIENT_SECRET": "console-secret"}
            ),
            "sa:console-id:console-secret",
        )

    def test_packages_uses_access_token_exchanged_from_explicit_credentials(self):
        cases = (
            (
                ["--offline-token", "flag-offline"],
                {
                    "grant_type": ["refresh_token"],
                    "client_id": ["rhsm-api"],
                    "refresh_token": ["flag-offline"],
                },
            ),
            (
                ["--client-id", "flag-id", "--client-secret", "flag-secret"],
                {
                    "grant_type": ["client_credentials"],
                    "client_id": ["flag-id"],
                    "client_secret": ["flag-secret"],
                },
            ),
        )
        for flags, expected_grant in cases:
            with self.subTest(flag=flags[0]):
                responses = [
                    BytesIO(b'{"access_token": "fresh-access-token"}'),
                    BytesIO(b'{"data": []}'),
                ]
                with (
                    credential_env(LW_BEARER_TOKEN="stale", LW_OFFLINE_TOKEN="env-offline"),
                    patch.object(sys, "argv", [str(SCRIPT), "packages", "--json", *flags]),
                    patch.object(fetch.urllib.request, "urlopen", side_effect=responses) as urlopen,
                    patch("builtins.print") as output,
                ):
                    fetch.main()

                self.assertEqual(urlopen.call_count, 2)
                exchange, packages = (call.args[0] for call in urlopen.call_args_list)
                self.assertEqual(exchange.full_url, fetch.SSO_TOKEN_URL)
                self.assertEqual(exchange.get_method(), "POST")
                self.assertEqual(parse_qs(exchange.data.decode()), expected_grant)
                self.assertEqual(packages.full_url.split("?")[0], f"{fetch.API_BASE}/packages")
                self.assertEqual(packages.get_header("Authorization"), "Bearer fresh-access-token")
                output.assert_called_once_with("[]")

    def test_packages_uses_explicit_bearer_token_without_exchange(self):
        with (
            credential_env(
                LW_BEARER_TOKEN="env-bearer",
                LW_OFFLINE_TOKEN="env-offline",
                LW_CLIENT_ID="env-id",
                LW_CLIENT_SECRET="env-secret",
            ),
            patch.object(
                sys, "argv", [str(SCRIPT), "packages", "--json", "--token", "flag-bearer"]
            ),
            patch.object(
                fetch.urllib.request, "urlopen", side_effect=[BytesIO(b'{"data": []}')]
            ) as urlopen,
            patch("builtins.print") as output,
        ):
            fetch.main()

        urlopen.assert_called_once()
        packages = urlopen.call_args.args[0]
        self.assertEqual(packages.full_url.split("?")[0], f"{fetch.API_BASE}/packages")
        self.assertEqual(packages.get_header("Authorization"), "Bearer flag-bearer")
        output.assert_called_once_with("[]")

    def test_partial_client_flag_does_not_fall_through_to_bearer_env(self):
        with credential_env(LW_BEARER_TOKEN="env-bearer"):
            with patch.object(
                fetch, "get_bearer_token", side_effect=AssertionError("token exchange")
            ):
                with self.assertRaises(SystemExit) as caught:
                    fetch.resolve_token(namespace(client_id="flag-id"))
        self.assertIn("missing credentials", str(caught.exception))

    def test_fetch_all_refreshes_the_token_on_long_pulls(self):
        pages = iter([
            {"data": [1], "meta": {"count": 3}},
            {"data": [2], "meta": {"count": 3}},
            {"data": [3], "meta": {"count": 3}},
        ])
        used = []

        def fake_get(path, token, params, base=None):
            used.append(token)
            return next(pages)

        clock = iter([0, 0, 10, fetch.TOKEN_REFRESH_SECONDS + 1, fetch.TOKEN_REFRESH_SECONDS + 1, 0])
        with patch.object(fetch, "api_get", side_effect=fake_get), patch.object(
            fetch.time, "monotonic", side_effect=lambda: next(clock)
        ):
            rows = fetch.fetch_all("/package_versions", "old", {}, None, refresh_token=lambda: "new")
        self.assertEqual(rows, [1, 2, 3])
        self.assertEqual(used, ["old", "old", "new"])

    def test_repository_filter_is_sent_on_packages(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                with patch.object(
                    sys,
                    "argv",
                    ["fetch_lightwell_packages.py", "packages", "--repository", "lightwell-maven"],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(fetch_all.call_args.args[0], "/packages")
        self.assertEqual(fetch_all.call_args.args[2]["repository"], "lightwell-maven")

    def test_added_filters_are_forwarded(self):
        cases = [
            (
                ["packages", "--search", "spring", "--sort-by", "name:desc", "--demo"],
                "/packages",
                {"search": "spring", "sort_by": "name:desc", "demo": "true"},
            ),
            (
                ["package-versions", "--demo"],
                "/package_versions",
                {"demo": "true"},
            ),
            (
                [
                    "package-versions",
                    "--resolves-cve",
                    "CVE-2024-1",
                    "--vulnerable-to-cve",
                    "CVE-2024-2",
                ],
                "/package_versions",
                {
                    "resolves_cve": "CVE-2024-1",
                    "resolves_cve_id": "CVE-2024-1",
                    "vulnerable_to_cve": "CVE-2024-2",
                    "vulnerable_to_cve_id": "CVE-2024-2",
                },
            ),
            (
                ["advisories", "--advisory-id", "RHSA-2024:1234"],
                "/advisories",
                {"advisory_id": "RHSA-2024:1234"},
            ),
            (
                ["repo-packages", "repo-uuid", "--sort-by", "last_updated:asc"],
                "/repositories/repo-uuid/packages",
                {"sort_by": "last_updated:asc"},
            ),
        ]
        for argv, path, expected in cases:
            with self.subTest(command=argv[0]):
                with credential_env(LW_BEARER_TOKEN="tok"):
                    with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                        with patch.object(sys, "argv", ["fetch_lightwell_packages.py", *argv]):
                            with redirect_stdout(io.StringIO()):
                                fetch.main()
                self.assertEqual(fetch_all.call_args.args[0], path)
                sent = fetch_all.call_args.args[2]
                for key, value in expected.items():
                    self.assertEqual(sent[key], value)

    def test_package_versions_rejects_repository_filter(self):
        env = os.environ.copy()
        for key in CRED_KEYS:
            env.pop(key, None)
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "package-versions", "--repository", "lightwell-maven"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertIn("unrecognized arguments: --repository", result.stderr)

    def test_maven_commands_call_java_package_paths(self):
        cases = [
            (
                ["maven-versions", "repo-uuid", "org.example", "artifact"],
                "/repositories/repo-uuid/java_packages/org.example/artifact",
            ),
            (
                ["maven-detail", "repo-uuid", "org.example", "artifact", "1.2.3"],
                "/repositories/repo-uuid/java_packages/org.example/artifact/1.2.3",
            ),
        ]
        for argv, path in cases:
            with self.subTest(command=argv[0]):
                with credential_env(LW_BEARER_TOKEN="tok"):
                    with patch.object(fetch, "api_get", return_value={}) as api_get:
                        with patch.object(sys, "argv", ["fetch_lightwell_packages.py", *argv]):
                            with redirect_stdout(io.StringIO()):
                                fetch.main()
                self.assertEqual(api_get.call_args.args[0], path)

    def test_npm_commands_call_javascript_package_paths(self):
        cases = [
            (
                ["npm-versions", "repo-uuid", "@types", "is-odd"],
                "/repositories/repo-uuid/javascript_packages/%40types/is-odd",
            ),
            (
                ["npm-detail", "repo-uuid", "-", "left-pad", "1.0.0"],
                "/repositories/repo-uuid/javascript_packages/-/left-pad/1.0.0",
            ),
        ]
        for argv, path in cases:
            with self.subTest(command=argv[0]):
                with credential_env(LW_BEARER_TOKEN="tok"):
                    with patch.object(fetch, "api_get", return_value={}) as api_get:
                        with patch.object(sys, "argv", ["fetch_lightwell_packages.py", *argv]):
                            with redirect_stdout(io.StringIO()):
                                fetch.main()
                self.assertEqual(api_get.call_args.args[0], path)

    def test_npm_versions_table_labels_scope(self):
        with redirect_stdout(io.StringIO()) as out:
            fetch.print_npm_versions_table(
                {
                    "scope": "@types",
                    "name": "is-odd",
                    "versions": [
                        {"version": "3.0.0", "last_updated": "2024-01-01", "builds": [{}]}
                    ],
                }
            )
        text = out.getvalue()
        self.assertIn("@types/is-odd", text)
        self.assertIn("3.0.0", text)

        with redirect_stdout(io.StringIO()) as out:
            fetch.print_npm_versions_table(
                {
                    "scope": "-",
                    "name": "left-pad",
                    "versions": [{"version": "1.0.0", "builds": []}],
                }
            )
        text = out.getvalue()
        self.assertIn("left-pad\n", text)
        self.assertNotIn("@-", text)

    def test_python_files_calls_the_files_path(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "fetch_lightwell_packages.py",
                        "python-files",
                        "repo-uuid",
                        "lightwell-fixture",
                        "3.0.1+rhlw.2",
                        "--sort-by",
                        "filename:desc",
                        "--limit",
                        "2",
                    ],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(
            fetch_all.call_args.args[0],
            "/repositories/repo-uuid/python_packages/lightwell-fixture/3.0.1%2Brhlw.2/files",
        )
        self.assertEqual(fetch_all.call_args.args[2]["sort_by"], "filename:desc")
        self.assertEqual(fetch_all.call_args.args[3], 2)

    def test_python_files_table_leaves_unknown_metadata_blank(self):
        with redirect_stdout(io.StringIO()) as out:
            fetch.print_package_files_table(
                [
                    {
                        "filename": "fixture-3.0.1-py3-none-any.whl",
                        "category": "package",
                        "packagetype": "bdist_wheel",
                        "size": 120,
                        "sha256": "ab" * 32,
                    },
                    {
                        "filename": "notes.txt",
                        "category": "unknown",
                        "packagetype": None,
                        "size": None,
                        "sha256": None,
                    },
                ]
            )
        text = out.getvalue()
        self.assertIn("fixture-3.0.1-py3-none-any.whl", text)
        self.assertIn("bdist_wheel", text)
        self.assertIn("notes.txt\tunknown\t\t\t", text)
        self.assertIn("2 file(s).", text)

    def test_terms_command_calls_terms_required(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(
                fetch, "api_get", return_value={"required": True, "site": "lightwell", "events": ["tou"]}
            ) as api_get:
                with patch.object(sys, "argv", ["fetch_lightwell_packages.py", "terms"]):
                    with redirect_stdout(io.StringIO()) as out:
                        fetch.main()
        self.assertEqual(api_get.call_args.args[0], "/terms/required")
        self.assertIn("Terms acceptance is required.", out.getvalue())
        self.assertIn("tou", out.getvalue())

    def test_terms_table_reports_when_acceptance_is_not_required(self):
        with redirect_stdout(io.StringIO()) as out:
            fetch.print_terms({"required": False})
        self.assertIn("Terms acceptance is not required.", out.getvalue())

    def test_api_get_explains_terms_precondition(self):
        err = fetch.urllib.error.HTTPError(
            url="https://console.redhat.com/api/lightwell/v0.1/packages",
            code=428,
            msg="Precondition Required",
            hdrs=None,
            fp=io.BytesIO(b'{"errors":[{"title":"Terms acceptance required"}]}'),
        )
        with patch.object(fetch.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(SystemExit) as caught:
                fetch.api_get("/packages", "tok", {})
        message = str(caught.exception)
        self.assertIn("428", message)
        self.assertIn("terms command", message)

    def test_submission_help_exits_zero_for_every_action(self):
        env = os.environ.copy()
        for key in CRED_KEYS:
            env.pop(key, None)
        env["COLUMNS"] = "320"
        top = subprocess.run(
            [sys.executable, str(SCRIPT), "submissions", "--help"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        self.assertEqual(top.returncode, 0, top.stderr)
        match = re.search(r"\{([^}]+)\}", top.stdout)
        self.assertIsNotNone(match, top.stdout)
        for action in match.group(1).split(","):
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "submissions", action, "--help"],
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
                env=env,
            )
            self.assertEqual(result.returncode, 0, f"{action}\n{result.stderr}")

    def test_encode_multipart_repeats_file_fields(self):
        body, content_type = fetch.encode_multipart(
            [("name", "scan")],
            [("file", "vulns.csv", b"vulnerability_id,packageurl\n")],
        )
        self.assertIn("multipart/form-data; boundary=", content_type)
        self.assertIn(b'name="name"', body)
        self.assertIn(b"scan", body)
        self.assertIn(b'filename="vulns.csv"', body)
        self.assertIn(b"vulnerability_id,packageurl", body)

    def test_submissions_list_and_packages_use_collection_endpoints(self):
        cases = [
            (
                ["submissions", "list"],
                "/clearinghouse/submissions",
                {},
            ),
            (
                ["submissions", "packages", "sub-uuid", "--ecosystem", "Java,Unknown", "--valid-purl", "false"],
                "/clearinghouse/submissions/sub-uuid/packages",
                {"ecosystem": "Java,Unknown", "valid_purl": "false"},
            ),
        ]
        for argv, path, expected in cases:
            with self.subTest(command=" ".join(argv)):
                with credential_env(LW_BEARER_TOKEN="tok"):
                    with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                        with patch.object(sys, "argv", ["fetch_lightwell_packages.py", *argv]):
                            with redirect_stdout(io.StringIO()):
                                fetch.main()
                self.assertEqual(fetch_all.call_args.args[0], path)
                sent = fetch_all.call_args.args[2]
                for key, value in expected.items():
                    self.assertEqual(sent[key], value)

    def test_submission_create_posts_the_json_file(self):
        with tempfile.NamedTemporaryFile(delete=False) as handle:
            handle.write(b'{"name":"scan","vulnerabilities":[]}')
            path = handle.name
        self.addCleanup(os.remove, path)
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(
                fetch, "api_request", return_value={"uuid": "abc", "name": "scan", "status": "pending"}
            ) as api_request:
                with patch.object(
                    sys, "argv", ["fetch_lightwell_packages.py", "submissions", "create", "--file", path]
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(api_request.call_args.args[0], "/clearinghouse/submissions/create")
        self.assertEqual(api_request.call_args.kwargs["method"], "POST")
        self.assertEqual(api_request.call_args.kwargs["headers"]["Content-Type"], "application/json")
        self.assertIn(b'"name":"scan"', api_request.call_args.kwargs["data"])

    def test_submission_create_csv_posts_multipart(self):
        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as handle:
            handle.write(b"vulnerability_id,packageurl,title,description\n")
            path = handle.name
        self.addCleanup(os.remove, path)
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(
                fetch, "api_request", return_value={"uuid": "abc", "name": "scan", "status": "pending"}
            ) as api_request:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "fetch_lightwell_packages.py",
                        "submissions",
                        "create-csv",
                        "--name",
                        "scan",
                        "--file",
                        path,
                    ],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(api_request.call_args.args[0], "/clearinghouse/submissions/create/csv")
        self.assertTrue(
            api_request.call_args.kwargs["headers"]["Content-Type"].startswith("multipart/form-data;")
        )
        self.assertIn(b'name="name"', api_request.call_args.kwargs["data"])
        self.assertIn(b"scan", api_request.call_args.kwargs["data"])

    def test_submission_mutations_use_the_documented_methods(self):
        cases = [
            (["submissions", "delete", "sub-uuid"], "/clearinghouse/submissions/sub-uuid", "DELETE"),
            (
                ["submissions", "delete-file", "sub-uuid", "notes.txt"],
                "/clearinghouse/submissions/sub-uuid/files/notes.txt",
                "DELETE",
            ),
            (["submissions", "submit", "sub-uuid"], "/clearinghouse/submissions/sub-uuid/submit", "POST"),
            (
                ["submissions", "process", "sub-uuid"],
                "/clearinghouse/submissions/sub-uuid/process",
                "POST",
            ),
        ]
        for argv, path, method in cases:
            with self.subTest(command=" ".join(argv)):
                with credential_env(LW_BEARER_TOKEN="tok"):
                    with patch.object(
                        fetch, "api_request", return_value={"uuid": "sub-uuid", "status": "submitted"}
                    ) as api_request:
                        with patch.object(sys, "argv", ["fetch_lightwell_packages.py", *argv]):
                            with redirect_stdout(io.StringIO()):
                                fetch.main()
                self.assertEqual(api_request.call_args.args[0], path)
                self.assertEqual(api_request.call_args.kwargs["method"], method)

    def test_submission_download_writes_the_response_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "submission.json")
            with credential_env(LW_BEARER_TOKEN="tok"):
                with patch.object(fetch, "api_request", return_value=b'{"name":"scan"}') as api_request:
                    with patch.object(
                        sys,
                        "argv",
                        [
                            "fetch_lightwell_packages.py",
                            "submissions",
                            "download",
                            "sub-uuid",
                            "--output",
                            output,
                        ],
                    ):
                        with redirect_stdout(io.StringIO()):
                            fetch.main()
            self.assertEqual(
                api_request.call_args.args[0], "/clearinghouse/submissions/sub-uuid/submission"
            )
            self.assertFalse(api_request.call_args.kwargs["json_body"])
            with open(output, "rb") as handle:
                self.assertEqual(handle.read(), b'{"name":"scan"}')

    def test_coverage_report_help_exits_zero_for_every_action(self):
        env = os.environ.copy()
        for key in CRED_KEYS:
            env.pop(key, None)
        env["COLUMNS"] = "240"
        top = subprocess.run(
            [sys.executable, str(SCRIPT), "coverage-reports", "--help"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
            env=env,
        )
        self.assertEqual(top.returncode, 0, top.stderr)
        match = re.search(r"\{([^}]+)\}", top.stdout)
        self.assertIsNotNone(match, top.stdout)
        self.assertEqual(
            match.group(1).split(","), ["list", "create", "get", "delete", "packages"]
        )
        for action in match.group(1).split(","):
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "coverage-reports", action, "--help"],
                check=False,
                capture_output=True,
                text=True,
                timeout=10,
                env=env,
            )
            self.assertEqual(result.returncode, 0, f"{action}\n{result.stderr}")

    def test_coverage_report_create_posts_to_the_content_sources_api(self):
        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as handle:
            handle.write(b'{"bomFormat":"CycloneDX"}')
            path = handle.name
        self.addCleanup(os.remove, path)
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(
                fetch, "api_request", return_value={"uuid": "report-1", "status": "pending"}
            ) as api_request:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "fetch_lightwell_packages.py",
                        "coverage-reports",
                        "create",
                        "--file",
                        path,
                        "--catalog-source",
                        "db",
                    ],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(api_request.call_args.args[0], "/coverage_reports/")
        self.assertEqual(api_request.call_args.kwargs["base"], fetch.COVERAGE_API_BASE)
        self.assertEqual(api_request.call_args.kwargs["method"], "POST")
        body = api_request.call_args.kwargs["data"]
        self.assertIn(b'name="catalog_source"', body)
        self.assertIn(b"db", body)
        self.assertIn(b'name="file"', body)

    def test_coverage_report_reads_use_the_content_sources_api(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(
                fetch, "api_get", return_value={"uuid": "report-1", "status": "completed", "total": 1}
            ) as api_get:
                with patch.object(
                    sys,
                    "argv",
                    ["fetch_lightwell_packages.py", "coverage-reports", "get", "report-1"],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(api_get.call_args.args[0], "/coverage_reports/report-1")
        self.assertEqual(api_get.call_args.kwargs["base"], fetch.COVERAGE_API_BASE)

        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "fetch_lightwell_packages.py",
                        "coverage-reports",
                        "packages",
                        "report-1",
                        "--search",
                        "spring",
                        "--ecosystem",
                        "maven",
                        "--match-status",
                        "exact,partial",
                    ],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(fetch_all.call_args.args[0], "/coverage_reports/report-1/packages")
        self.assertEqual(fetch_all.call_args.kwargs["base"], fetch.COVERAGE_API_BASE)
        sent = fetch_all.call_args.args[2]
        self.assertEqual(sent["search"], "spring")
        self.assertEqual(sent["ecosystem"], "maven")
        self.assertEqual(sent["match_status"], "exact,partial")
        self.assertIsNone(sent["cve_severities"])

    def test_remediations_forwards_exact_release_filters(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "fetch_lightwell_packages.py",
                        "remediations",
                        "--ecosystem",
                        "maven",
                        "--package-name",
                        "org.springframework:spring-beans",
                        "--upstream-version",
                        "5.3.39",
                        "--release-version",
                        "5.3.39.rhlw-00001",
                        "--cve-id",
                        "CVE-2022-22965",
                        "--repository-uuid",
                        "repo-uuid",
                        "--demo",
                    ],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(fetch_all.call_args.args[0], "/remediations")
        sent = fetch_all.call_args.args[2]
        self.assertEqual(sent["ecosystem"], "maven")
        self.assertEqual(sent["package_name"], "org.springframework:spring-beans")
        self.assertEqual(sent["upstream_version"], "5.3.39")
        self.assertEqual(sent["release_version"], "5.3.39.rhlw-00001")
        self.assertEqual(sent["cve_id"], "CVE-2022-22965")
        self.assertEqual(sent["repository_uuid"], "repo-uuid")
        self.assertEqual(sent["demo"], "true")

    def test_remediations_keeps_the_npm_name_and_encodes_the_query(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "fetch_lightwell_packages.py",
                        "remediations",
                        "--ecosystem",
                        "npm",
                        "--package-name",
                        "@example/lib",
                        "--release-version",
                        "1.0.0+rhlw.2",
                    ],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        sent = fetch_all.call_args.args[2]
        self.assertEqual(sent["ecosystem"], "npm")
        self.assertEqual(sent["package_name"], "@example/lib")
        self.assertEqual(sent["release_version"], "1.0.0+rhlw.2")
        self.assertNotEqual(sent["package_name"], "-")

        captured = {}

        class Response(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, traceback):
                return False

        def fake_open(req, timeout=None):
            captured["url"] = req.full_url
            return Response(b'{"data":[]}')

        with patch.object(fetch.urllib.request, "urlopen", fake_open):
            fetch.api_get(
                "/remediations",
                "tok",
                {
                    "ecosystem": "npm",
                    "package_name": "@example/lib",
                    "release_version": "1.0.0+rhlw.2",
                },
            )
        query = parse_qs(captured["url"].split("?", 1)[1])
        self.assertEqual(query["package_name"], ["@example/lib"])
        self.assertEqual(query["release_version"], ["1.0.0+rhlw.2"])
        self.assertIn("package_name=%40example%2Flib", captured["url"])
        self.assertIn("release_version=1.0.0%2Brhlw.2", captured["url"])

    def test_package_file_download_reports_a_missing_file(self):
        err = fetch.urllib.error.HTTPError(
            url="https://console.redhat.com/api/lightwell/v0.1/files",
            code=404,
            msg="Not Found",
            hdrs=None,
            fp=io.BytesIO(b'{"errors":[{"title":"Not Found"}]}'),
        )
        with patch.object(fetch.urllib.request, "urlopen", side_effect=err):
            with self.assertRaises(SystemExit) as caught:
                fetch.download_package_file("/repositories/repo/files/missing.whl", "tok", "out")
        self.assertIn("404", str(caught.exception))

    def test_remediations_table_keeps_every_advisory_on_the_release(self):
        with redirect_stdout(io.StringIO()) as out:
            fetch.print_remediations_table(
                [
                    {
                        "ecosystem": "python",
                        "package_name": "requests",
                        "upstream_version": "2.32.0",
                        "release_version": "2.32.0+rhlw.1",
                        "repository_uuid": "repo-uuid",
                        "advisories": [
                            {
                                "advisory_id": "LW-1",
                                "upstream": ["CVE-2024-0001", "CVE-2024-0002"],
                            }
                        ],
                    },
                    {
                        "ecosystem": "maven",
                        "package_name": "org.example:artifact",
                        "upstream_version": "1.0.0",
                        "release_version": "1.0.0.rhlw-00001",
                        "repository_uuid": "repo-uuid",
                        "advisories": [],
                    },
                ]
            )
        text = out.getvalue()
        self.assertIn("LW-1 [CVE-2024-0001,CVE-2024-0002]", text)
        self.assertIn("org.example:artifact", text)
        self.assertIn("no advisory is recorded", text)

    def test_package_file_commands_encode_the_exact_release(self):
        cases = [
            (
                [
                    "maven-files",
                    "repo-uuid",
                    "org.example",
                    "artifact",
                    "1.2.3.rhlw-00001",
                    "--sort-by",
                    "filename:desc",
                ],
                "/repositories/repo-uuid/java_packages/org.example/artifact/1.2.3.rhlw-00001/files",
                "filename:desc",
            ),
            (
                [
                    "npm-files",
                    "repo-uuid",
                    "@types",
                    "is-odd",
                    "1.2.3+rhlw.1",
                ],
                "/repositories/repo-uuid/javascript_packages/%40types/is-odd/1.2.3%2Brhlw.1/files",
                None,
            ),
        ]
        for argv, path, sort_by in cases:
            with self.subTest(command=argv[0]):
                with credential_env(LW_BEARER_TOKEN="tok"):
                    with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                        with patch.object(sys, "argv", ["fetch_lightwell_packages.py", *argv]):
                            with redirect_stdout(io.StringIO()):
                                fetch.main()
                self.assertEqual(fetch_all.call_args.args[0], path)
                self.assertEqual(fetch_all.call_args.args[2]["sort_by"], sort_by)

    def test_package_file_download_writes_the_response_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            output = str(Path(directory) / "left-pad-1.0.0.tgz")
            with credential_env(LW_BEARER_TOKEN="tok"):
                with patch.object(fetch, "api_request", return_value=b"tarball") as api_request:
                    with patch.object(
                        sys,
                        "argv",
                        [
                            "fetch_lightwell_packages.py",
                            "npm-download",
                            "repo-uuid",
                            "-",
                            "left-pad",
                            "1.0.0",
                            "left-pad-1.0.0.tgz",
                            "--output",
                            output,
                        ],
                    ):
                        with redirect_stdout(io.StringIO()):
                            fetch.main()
            self.assertEqual(
                api_request.call_args.args[0],
                "/repositories/repo-uuid/javascript_packages/-/left-pad/1.0.0/files/left-pad-1.0.0.tgz",
            )
            self.assertFalse(api_request.call_args.kwargs["json_body"])
            with open(output, "rb") as handle:
                self.assertEqual(handle.read(), b"tarball")

        with tempfile.TemporaryDirectory() as directory:
            output = str(Path(directory) / "fixture.whl")
            with credential_env(LW_BEARER_TOKEN="tok"):
                with patch.object(fetch, "api_request", return_value=b"wheel") as api_request:
                    with patch.object(
                        sys,
                        "argv",
                        [
                            "fetch_lightwell_packages.py",
                            "python-download",
                            "repo-uuid",
                            "lightwell-fixture",
                            "3.0.1+rhlw.2",
                            "fixture.whl",
                            "--output",
                            output,
                        ],
                    ):
                        with redirect_stdout(io.StringIO()):
                            fetch.main()
            self.assertEqual(
                api_request.call_args.args[0],
                "/repositories/repo-uuid/python_packages/lightwell-fixture/3.0.1%2Brhlw.2/files/fixture.whl",
            )
            with open(output, "rb") as handle:
                self.assertEqual(handle.read(), b"wheel")

    def test_coverage_report_list_and_delete_use_the_content_sources_api(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                with patch.object(
                    sys,
                    "argv",
                    ["fetch_lightwell_packages.py", "coverage-reports", "list"],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(fetch_all.call_args.args[0], "/coverage_reports/")
        self.assertEqual(fetch_all.call_args.kwargs["base"], fetch.COVERAGE_API_BASE)

        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "api_request", return_value={}) as api_request:
                with patch.object(
                    sys,
                    "argv",
                    ["fetch_lightwell_packages.py", "coverage-reports", "delete", "report-1"],
                ):
                    with redirect_stdout(io.StringIO()) as out:
                        fetch.main()
        self.assertEqual(api_request.call_args.args[0], "/coverage_reports/report-1")
        self.assertEqual(api_request.call_args.kwargs["method"], "DELETE")
        self.assertEqual(api_request.call_args.kwargs["base"], fetch.COVERAGE_API_BASE)
        self.assertIn("Deleted coverage report report-1.", out.getvalue())

    def test_coverage_packages_forward_cve_severities(self):
        with credential_env(LW_BEARER_TOKEN="tok"):
            with patch.object(fetch, "fetch_all", return_value=[]) as fetch_all:
                with patch.object(
                    sys,
                    "argv",
                    [
                        "fetch_lightwell_packages.py",
                        "coverage-reports",
                        "packages",
                        "report-1",
                        "--cve-severities",
                        "critical,important",
                    ],
                ):
                    with redirect_stdout(io.StringIO()):
                        fetch.main()
        self.assertEqual(fetch_all.call_args.args[2]["cve_severities"], "critical,important")


if __name__ == "__main__":
    unittest.main()
