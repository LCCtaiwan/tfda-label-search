from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest


ROOT = Path(__file__).resolve().parents[1]


class WorkflowGuardTests(unittest.TestCase):
    def test_private_formulary_is_secret_guarded_outside_workspace_and_after_state_commit(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()

        def block(name):
            return workflow.split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]

        config = block("Check private formulary configuration")
        checkout = block("Checkout private formulary outside the public workspace")
        update = block("Update private mapping and license priority")
        push = block("Record coverage and push private mapping")
        failure = block("Report private mapping update failure after saving public data")
        cleanup = block("Remove temporary private formulary credentials and data")
        self.assertIn("secrets.FORMULARY_MAP_DEPLOY_KEY", config)
        self.assertIn('if [ -n "$FORMULARY_MAP_DEPLOY_KEY" ]', config)
        self.assertIn("院內對照未設定，略過", config)
        for step in (checkout, update, push, cleanup):
            self.assertIn("steps.formulary_config.outputs.enabled == 'true'", step)
        self.assertIn("secrets.FORMULARY_MAP_DEPLOY_KEY", checkout)
        self.assertIn('git@github.com:LCCtaiwan/tfda-formulary-map.git "$RUNNER_TEMP/formulary-map"', checkout)
        self.assertIn("StrictHostKeyChecking=yes", checkout)
        self.assertIn("umask 077", checkout)
        self.assertNotIn("GITHUB_WORKSPACE:", checkout)
        self.assertIn("FORMULARY_PRIORITY_FILE=", update)
        self.assertIn("continue-on-error: true", update)
        self.assertLess(workflow.index("- name: Update private mapping"), workflow.index("- name: Build initial labels"))
        self.assertLess(workflow.index("git push origin HEAD:data-state"), workflow.index("- name: Record coverage"))
        self.assertIn("steps.commit_state.outcome == 'success'", push)
        self.assertIn("steps.formulary_update.outcome == 'success'", push)
        self.assertIn("git add mapping.csv coverage.json coverage.md", push)
        self.assertIn("git push --quiet origin HEAD:main", push)
        self.assertIn('cd "$RUNNER_TEMP/formulary-map"', push)
        self.assertIn("always()", cleanup)
        self.assertLess(workflow.index("git push origin HEAD:data-state"), workflow.index("- name: Report private mapping update failure"))
        self.assertIn("!cancelled() && steps.formulary_update.outcome == 'failure'", failure)
        self.assertIn("院內對照更新失敗，已略過覆蓋檢查", failure)
        self.assertEqual(workflow.count("continue-on-error:"), 1)
        for step in (config, checkout, update, push, failure, cleanup):
            self.assertNotIn("GITHUB_STEP_SUMMARY", step)
            self.assertNotIn("upload-artifact", step)
            if step != update:
                self.assertNotIn("continue-on-error", step)
            self.assertNotRegex(step, r"(?m)^\s*(?:cat|head|tail|echo).*?(?:mapping\.csv|coverage\.(?:json|md)|formulary\.csv)")
        state_commit = block("Commit the complete batch atomically")
        self.assertEqual(re.search(r"git add (.+)", state_commit)[1],
                         "README.md official structured nhi data-state-manifest.json")

    def test_private_update_failure_preserves_public_sync_and_commit_then_fails_without_leaks(self):
        import json
        from tests.test_formulary_map import HOSPITAL_FIELDS, csv_bytes, hospital, sources
        from tools.pipeline.formulary_map import write_mapping

        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        def script(name):
            block = workflow.split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]
            style, body = block.split("        run: ", 1)[1].split("\n", 1)
            body = textwrap.dedent(body).replace("${{ runner.temp }}", "$RUNNER_TEMP")
            return " ".join(body.splitlines()) if style == ">-" else body

        payload = csv_bytes(HOSPITAL_FIELDS, [hospital()])
        for outcome in ("success", "download_error", "mapping_error"):
            with self.subTest(outcome=outcome), tempfile.TemporaryDirectory(prefix="formulary update ") as directory:
                root = Path(directory)
                public, runner, app, binaries = (root / name for name in ("public", "runner", "app", "bin"))
                for path in (public, runner / "formulary-map", app / "tools/pipeline", app / "docs", binaries):
                    path.mkdir(parents=True)
                sources(public / "official/current/raw")
                (public / "structured").mkdir()
                (public / "nhi").mkdir()
                (public / "nhi/status.json").write_text('{}\n')
                (public / "data-state-manifest.json").write_text('{}\n')
                (app / "docs/data-state-branch.md").write_text("Synthetic public data state\n")
                (app / "tools/pipeline/sync_structured.py").write_text(
                    "import json,os\nfrom pathlib import Path\n"
                    "Path('structured/label-ran.json').write_text(json.dumps({'priority':bool(os.environ.get('FORMULARY_PRIORITY_FILE'))}))\n")
                mapping = runner / "formulary-map/mapping.csv"
                write_mapping(mapping, [])
                if outcome == "mapping_error":
                    mapping.write_text("synthetic-private-name,SYNTH-PRIVATE-CODE\n")
                previous_mapping = mapping.read_bytes()
                # Run the actual update shell and CLI; only the CSV network download is replaced.
                fake_python = binaries / "python3"
                fake_python.write_text(
                    f"#!{sys.executable}\nimport os,sys\nfrom unittest.mock import patch\n"
                    "if sys.argv[1:] == ['-']:\n"
                    f"    options = {{'return_value': {payload!r}}}\n"
                    "    if os.environ['SYNTHETIC_OUTCOME'] == 'download_error':\n"
                    "        options = {'side_effect': ValueError('synthetic-private-name SYNTH-PRIVATE-CODE https://private.invalid/secret')}\n"
                    "    with patch('tools.pipeline.formulary_priority.download_csv', **options):\n"
                    "        exec(compile(sys.stdin.read(), '<workflow>', 'exec'))\n"
                    "else:\n"
                    "    os.execv(sys.executable, [sys.executable, *sys.argv[1:]])\n")
                fake_python.chmod(0o755)
                github_env = runner / "github-env"
                github_env.touch()
                env = {**os.environ, "RUNNER_TEMP": str(runner), "APP_COPY": str(app), "PYTHONPATH": str(ROOT),
                       "GITHUB_ENV": str(github_env), "GITHUB_RUN_ID": "synthetic-run", "SYNTHETIC_OUTCOME": outcome,
                       "FORMULARY_CSV_URL": "https://private.invalid/secret", "PATH": str(binaries) + os.pathsep + os.environ["PATH"]}
                env.pop("FORMULARY_PRIORITY_FILE", None)
                result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script("Update private mapping and license priority")],
                                        cwd=public, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, outcome == "success", result.stderr)
                for private in ("synthetic-private-name", "SYNTH-PRIVATE-CODE", "https://private.invalid/secret"):
                    self.assertNotIn(private, result.stdout + result.stderr)
                if outcome == "success":
                    env.update(line.split("=", 1) for line in github_env.read_text().splitlines())
                    self.assertTrue(Path(env["FORMULARY_PRIORITY_FILE"]).is_file())
                else:
                    self.assertEqual(github_env.read_text(), "")
                    self.assertFalse((runner / "formulary-priority.txt").exists())
                    self.assertEqual(mapping.read_bytes(), previous_mapping)

                result = subprocess.run(["bash", "-e", "-c", script("Build initial labels or fetch bounded incremental windows")],
                                        cwd=public, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(json.loads((public / "structured/label-ran.json").read_text()), {"priority": outcome == "success"})

                def git(*args):
                    result = subprocess.run(["git", *args], cwd=public, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    return result.stdout
                remote = root / "public-state.git"
                git("init", "--initial-branch=data-state")
                git("init", "--bare", str(remote))
                git("remote", "add", "origin", str(remote))
                result = subprocess.run(["bash", "-e", "-c", script("Commit the complete batch atomically")],
                                        cwd=public, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                committed = git("rev-parse", "HEAD")
                self.assertEqual(committed, git("--git-dir", str(remote), "rev-parse", "refs/heads/data-state"))
                if outcome != "success":
                    # The workflow outcome condition runs this only for a failed update,
                    # after the successful public commit; coverage/push requires update success.
                    result = subprocess.run(["bash", "-e", "-c", script("Report private mapping update failure after saving public data")],
                                            cwd=public, env=env, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 1)
                    self.assertEqual(result.stdout, "::error::院內對照更新失敗，已略過覆蓋檢查\n")
                    self.assertEqual(result.stderr, "")
                    self.assertEqual(git("rev-parse", "HEAD"), committed)

    def test_private_formulary_secret_gate_executes_without_leaking_key(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        block = workflow.split("      - name: Check private formulary configuration\n", 1)[1].split("\n      - ", 1)[0]
        script = textwrap.dedent(block.split("        run: |\n", 1)[1])
        for secret in ("", "synthetic-secret-never-log"):
            with self.subTest(configured=bool(secret)), tempfile.TemporaryDirectory() as directory:
                output = Path(directory) / "output"
                result = subprocess.run(["bash", "-e", "-c", script], capture_output=True, text=True,
                                        env={**os.environ, "FORMULARY_MAP_DEPLOY_KEY": secret, "GITHUB_OUTPUT": str(output)})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(output.read_text().strip(), "enabled=" + str(bool(secret)).lower())
                self.assertEqual(result.stdout.strip(), "" if secret else "院內對照未設定，略過")
                self.assertNotIn("synthetic-secret-never-log", result.stdout + result.stderr)

    def test_private_checkout_and_cleanup_shell_keep_key_and_data_outside_workspace(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        def script(name):
            block = workflow.split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]
            return textwrap.dedent(block.split("        run: |\n", 1)[1])
        for clone_exit in (0, 23):
            with self.subTest(clone_exit=clone_exit), tempfile.TemporaryDirectory(prefix="formulary checkout ") as directory:
                root = Path(directory)
                public, runner, binaries = root / "public", root / "runner", root / "bin"
                for path in (public, runner, binaries):
                    path.mkdir()
                # Git/SSH network work is replaced; key creation and cleanup are real workflow shell.
                fake_git = binaries / "git"
                fake_git.write_text(
                    "#!/usr/bin/env python3\nimport os,sys\nfrom pathlib import Path\n"
                    "if sys.argv[1] == 'clone':\n"
                    "    root=Path(sys.argv[-1]); root.mkdir()\n"
                    "    (root/'mapping.csv').write_text('synthetic private content')\n"
                    "    raise SystemExit(int(os.environ['CLONE_EXIT']))\n"
                    "assert sys.argv[1:5] == ['-C',str(Path(os.environ['RUNNER_TEMP'],'formulary-map')),'config','core.sshCommand']\n"
                    "assert 'StrictHostKeyChecking=yes' in sys.argv[5]\n")
                fake_git.chmod(0o755)
                env = {**os.environ, "RUNNER_TEMP": str(runner), "FORMULARY_MAP_DEPLOY_KEY": "synthetic-secret-never-log",
                       "CLONE_EXIT": str(clone_exit), "PATH": str(binaries) + os.pathsep + os.environ["PATH"]}
                result = subprocess.run(["bash", "-e", "-c", script("Checkout private formulary outside the public workspace")],
                                        cwd=public, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, clone_exit, result.stderr)
                self.assertNotIn("synthetic-secret-never-log", result.stdout + result.stderr)
                key = runner / "formulary-map.key"
                self.assertEqual(key.stat().st_mode & 0o777, 0o600)
                self.assertEqual(key.read_text(), "synthetic-secret-never-log\n")
                self.assertEqual(list(public.iterdir()), [])
                result = subprocess.run(["bash", "-e", "-c", script("Remove temporary private formulary credentials and data")],
                                        cwd=public, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(list(runner.iterdir()), [])
                self.assertEqual(list(public.iterdir()), [])

    def test_private_coverage_shell_pushes_only_private_files_and_propagates_failure(self):
        import json
        from tests.test_formulary_map import HOSPITAL_FIELDS, csv_bytes, hospital, mapping, sources
        from tools.pipeline.formulary_map import write_mapping

        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        block = workflow.split("      - name: Record coverage and push private mapping\n", 1)[1].split("\n      - ", 1)[0]
        script = textwrap.dedent(block.split("        run: |\n", 1)[1])
        for remote_available in (True, False):
            with self.subTest(remote=remote_available), tempfile.TemporaryDirectory(prefix="formulary workflow ") as directory:
                root = Path(directory)
                private = root / "formulary-map"
                private.mkdir()
                def git(*args, cwd=private):
                    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    return result.stdout
                git("init", "--initial-branch=main")
                git("config", "user.name", "Synthetic test")
                git("config", "user.email", "synthetic@example.invalid")
                write_mapping(private / "mapping.csv", [mapping()])
                (private / "unrelated.txt").write_text("synthetic untracked content")
                source = root / "public/official/current/raw"
                sources(source)
                structured = root / "public/structured"
                structured.mkdir()
                (structured / "state.json").write_text(json.dumps({"items": {}}))
                (root / "formulary.csv").write_bytes(csv_bytes(HOSPITAL_FIELDS, [hospital()]))
                remote = root / ("remote.git" if remote_available else "missing.git")
                if remote_available:
                    git("init", "--bare", str(remote))
                git("remote", "add", "origin", str(remote))
                env = {**os.environ, "RUNNER_TEMP": str(root), "GITHUB_RUN_ID": "synthetic-run", "PYTHONPATH": str(ROOT)}
                result = subprocess.run(["bash", "-e", "-o", "pipefail", "-c", script], cwd=root / "public", env=env,
                                        capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, remote_available, result.stderr)
                self.assertEqual(json.loads(result.stdout)["gap_total"], 1)
                self.assertNotIn("SYNTH-001", result.stdout + result.stderr)
                self.assertEqual(git("ls-tree", "--name-only", "HEAD").splitlines(), ["coverage.json", "coverage.md", "mapping.csv"])
                self.assertFalse(any(path.name in {"mapping.csv", "coverage.json", "coverage.md"} for path in (root / "public").rglob("*")))
                if remote_available:
                    self.assertEqual(git("rev-parse", "HEAD"), git("--git-dir", str(remote), "rev-parse", "refs/heads/main"))
                    # A second run with unchanged generated output must not fail on an empty commit.
                    before = git("rev-parse", "HEAD")
                    with (root / "frozen-python").open("w") as handle:
                        handle.write("#!/bin/sh\nprintf '%s\\n' '{\"gap_total\":1}'\n")
                    (root / "frozen-python").chmod(0o755)
                    repeated = script.replace("python3 -m tools.pipeline.formulary_map coverage", '"$RUNNER_TEMP/frozen-python"')
                    result = subprocess.run(["bash", "-e", "-c", repeated], cwd=root / "public", env=env, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    self.assertEqual(git("rev-parse", "HEAD"), before)
                else:
                    self.assertTrue(result.stderr.strip())

    def test_refresh_initializes_runner_environment_before_later_steps(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        first_step = workflow.split("    steps:\n", 1)[1].split("\n      - ", 1)[0]
        script = textwrap.dedent(first_step.split("        run: |\n", 1)[1])
        with tempfile.TemporaryDirectory(prefix="workflow runner ") as directory:
            env_file = Path(directory) / "github env"
            result = subprocess.run(
                ["bash", "-e", "-c", script],
                env={**os.environ, "RUNNER_TEMP": directory, "GITHUB_ENV": str(env_file),
                     "GITHUB_RUN_ID": "45544611718", "GITHUB_RUN_ATTEMPT": "2"},
                capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            values = dict(line.split("=", 1) for line in env_file.read_text().splitlines())
            self.assertEqual(values, {
                "APP_COPY": f"{directory}/tfda-label-search-app",
                "SNAPSHOT_ROOT": f"{directory}/tfda-official",
                "SNAPSHOT_ID": "run-45544611718-2",
            })

    def test_nhi_failure_is_persisted_and_does_not_skip_labels(self):
        import json
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()

        def block(name):
            return workflow.split(f"      - name: {name}\n", 1)[1].split("\n      - ", 1)[0]

        def script(name, directory):
            value = block(name).split("        run: ", 1)[1]
            style, body = value.split("\n", 1)
            body = textwrap.dedent(body).replace("${{ runner.temp }}", str(directory))
            return " ".join(body.splitlines()) if style == ">-" else body

        download_name = "Download and validate NHI rules before label API calls"
        report_name = "Report NHI update status including failures"
        label_name = "Build initial labels or fetch bounded incremental windows"
        # Run the real workflow shell with local stand-ins for network and label API work.
        for has_previous, tools_fail, label_exit in [(True, False, 0), (False, False, 0), (True, True, 0), (True, False, 1)]:
            with self.subTest(previous=has_previous, tools_fail=tools_fail, label_exit=label_exit), tempfile.TemporaryDirectory(prefix="nhi workflow ") as directory:
                root = Path(directory)
                app = root / "app"
                (app / "tools/nhi").mkdir(parents=True)
                (app / "tools/pipeline").mkdir(parents=True)
                (app / "tools/nhi/status.py").symlink_to(ROOT / "tools/nhi/status.py")
                (app / "tools/nhi/update_from_official.py").write_text(
                    "import os,json\nfrom pathlib import Path\n"
                    "Path(os.environ['RUNNER_TEMP'],'nhi-status.json').write_text(json.dumps({'status':'failed','message':'fixture NHI download failed'}))\n"
                    "raise SystemExit(1)\n")
                (app / "tools/pipeline/sync_structured.py").write_text(
                    "import os\nfrom pathlib import Path\nPath('label-ran').write_text('labels ran')\n"
                    "raise SystemExit(int(os.environ['LABEL_EXIT_CODE']))\n")
                binaries = root / "bin"
                binaries.mkdir()
                sudo = binaries / "sudo"
                sudo.write_text("#!/bin/sh\nexit " + ("100" if tools_fail else "0") + "\n")
                sudo.chmod(0o755)
                rules = root / "nhi/rules.json"
                if has_previous:
                    rules.parent.mkdir()
                    rules.write_bytes((ROOT / "tests/fixtures/nhi/rules.json").read_bytes())
                env = {**os.environ, "APP_COPY": str(app), "RUNNER_TEMP": str(root),
                       "GITHUB_OUTPUT": str(root / "step-output"), "GITHUB_STEP_SUMMARY": str(root / "summary"),
                       "PATH": str(binaries) + os.pathsep + os.environ["PATH"], "LABEL_EXIT_CODE": str(label_exit)}
                result = subprocess.run(["bash", "-e", "-c", script(download_name, root)],
                                        cwd=root, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                env["NHI_EXIT_CODE"] = (root / "step-output").read_text().strip().split("=", 1)[1]
                self.assertNotEqual(env["NHI_EXIT_CODE"], "0")
                result = subprocess.run(["bash", "-e", "-c", script(report_name, root)],
                                        cwd=root, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("::warning::", result.stdout)
                status = json.loads((root / "nhi/status.json").read_text())
                self.assertEqual(status["nhi_rules_status"], "failed")
                self.assertTrue(status["nhi_rules_last_error"])
                self.assertIn(status["nhi_rules_last_error"], (root / "summary").read_text())
                self.assertEqual(rules.exists(), has_previous)
                if has_previous:
                    self.assertEqual(rules.read_bytes(), (ROOT / "tests/fixtures/nhi/rules.json").read_bytes())
                result = subprocess.run(["bash", "-e", "-c", script(label_name, root)],
                                        cwd=root, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, label_exit, result.stderr)
                self.assertTrue((root / "label-ran").exists())
        self.assertNotIn("        if:", block(label_name))
        self.assertNotIn("continue-on-error", block(label_name))
        deploy = (ROOT / ".github/workflows/deploy-pages.yml").read_text()
        self.assertEqual(deploy.count("--nhi-status state/nhi/status.json"), 2)
        self.assertIn("--nhi-status nhi/status.json", workflow)

    def test_job_level_env_and_conditions_do_not_use_unavailable_contexts(self):
        for path in (ROOT / ".github/workflows").glob("*.yml"):
            workflow = path.read_text(encoding="utf-8")
            for block in re.findall(r"^    env:\n((?:^      .*\n)+)", workflow, re.MULTILINE):
                self.assertNotRegex(block, r"\b(?:runner|steps|env|job)\s*\.", path.name)
            for condition in re.findall(r"^    if: (.+)$", workflow, re.MULTILINE):
                self.assertNotRegex(condition, r"\b(?:runner|steps|env|secrets|job|matrix|strategy)\s*\.", path.name)

    def test_schedule_limits_and_authorization_truth_table(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        self.assertIn('cron: "23 2 * * 1"', workflow)
        for choice in ("5", "25", "50", "100", "500"):
            self.assertIn(f'          - "{choice}"', workflow)
        self.assertIn('--request-delay 2', workflow)
        guard = re.search(r"if: (vars.TFDA_API_CALLS_AUTHORIZED[^\n]+)", workflow)[1]
        incremental = re.search(r"INCREMENTAL_AUTHORIZATION: \$\{\{ (.+) \}\}", workflow)[1]
        max_items = re.search(r"MAX_ITEMS: \$\{\{ (.+) \}\}", workflow)[1]
        max_windows = re.search(r"MAX_UPDATE_WINDOWS: \$\{\{ (.+) \}\}", workflow)[1]

        def evaluate(expression, values):
            for key, value in values.items():
                expression = expression.replace(key, repr(value))
            expression = expression.replace('&&', ' and ').replace('||', ' or ').replace('== true', '== True').replace('!= true', '!= True')
            return eval(expression, {"__builtins__": {}}, {})

        for scheduled in (False, True):
            for api in (False, True):
                for authorized in (False, True):
                    for ack in (False, True):
                        for incremental_ack in (False, True):
                            values = {
                                'github.event_name': 'schedule' if scheduled else 'workflow_dispatch',
                                'vars.TFDA_API_CALLS_AUTHORIZED': str(api).lower(),
                                'vars.TFDA_SCHEDULE_AUTHORIZED': str(authorized).lower(),
                                'inputs.authorization_ack': ack,
                                'inputs.incremental_authorization_ack': incremental_ack,
                                'inputs.max_items': '5', 'inputs.max_update_windows': '2',
                            }
                            self.assertEqual(evaluate(guard, values), not (api and (authorized if scheduled else ack)))
                            self.assertEqual(evaluate(incremental, values), 'authorized' if (authorized if scheduled else incremental_ack) else 'not_authorized')
                            self.assertEqual(evaluate(max_items, values), '500' if scheduled else '5')
                            self.assertEqual(evaluate(max_windows, values), '8' if scheduled else '2')

    def test_date_backfill_is_manual_bounded_authorized_and_atomically_committed(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        self.assertIn('default: "per_license"', workflow)
        self.assertIn('          - "date_backfill"', workflow)
        self.assertIn('          - "retry_failed_days"', workflow)
        block = workflow.split('      max_backfill_windows:', 1)[1].split('      max_items:', 1)[0]
        self.assertEqual(re.findall(r'          - "(\d+)"', block), ["1", "30", "100", "300", "600"])
        self.assertIn('backfill_start_date:', workflow)
        self.assertIn("github.event_name == 'schedule' && 'per_license' || inputs.fetch_mode", workflow)
        self.assertIn('--fetch-mode "$FETCH_MODE"', workflow)
        self.assertIn('--backfill-start-date "$BACKFILL_START_DATE"', workflow)
        self.assertIn('backfill_skip_to_date:', workflow)
        self.assertIn("github.event_name == 'workflow_dispatch' && inputs.backfill_skip_to_date || ''", workflow)
        self.assertIn('--backfill-skip-to-date "$BACKFILL_SKIP_TO_DATE"', workflow)
        self.assertIn('--max-backfill-windows "$MAX_BACKFILL_WINDOWS"', workflow)
        self.assertLess(workflow.index('sync_structured.py'), workflow.index('git add README.md official structured'))
        update = workflow.split('      - name: Update private mapping and license priority\n', 1)[1].split('\n      - ', 1)[0]
        self.assertNotIn('continue-on-error', workflow.replace(update, ''))

    def test_partial_progress_requires_manifest_validation_and_keeps_job_failed(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        self.assertIn('timeout-minutes: 330', workflow)
        validate = workflow.split('      - name: Validate and describe', 1)[1].split('      - name:', 1)[0]
        commit = workflow.split('      - name: Commit the complete', 1)[1].split('      - name:', 1)[0]
        self.assertIn("!cancelled() && (success() || steps.structured_sync.outputs.partial_progress == 'true')", validate)
        self.assertIn('checkpoint_args=(--checkpoint-report "$RUNNER_TEMP/structured-sync.json")', validate)
        self.assertIn('--output data-state-manifest.json "${checkpoint_args[@]}"', validate)
        self.assertIn("!cancelled() && steps.validate_state.outcome == 'success'", commit)
        update = workflow.split('      - name: Update private mapping and license priority\n', 1)[1].split('\n      - ', 1)[0]
        self.assertNotIn('continue-on-error', workflow.replace(update, ''))
        self.assertNotIn('|| true', workflow)
        # Provenance still requires overall success; a failed scheduled checkpoint
        # cannot supply a successful workflow_run to the deployment workflow.
        self.assertIn("if: github.event_name == 'schedule'", workflow)
        deploy = (ROOT / ".github/workflows/deploy-pages.yml").read_text()
        self.assertIn("github.event.workflow_run.conclusion == 'success'", deploy)

    def test_automatic_deployment_is_pinned_and_only_reviewed_smoke_records_approval(self):
        workflow = (ROOT / ".github/workflows/deploy-pages.yml").read_text()
        self.assertIn('workflows: ["Refresh TFDA data state"]', workflow)
        self.assertIn("github.event.workflow_run.conclusion == 'success'", workflow)
        self.assertIn("github.event.workflow_run.event == 'schedule'", workflow)
        self.assertIn("--name scheduled-refresh-revisions", workflow)
        self.assertIn("needs.build.outputs.auto_deploy == 'true' && 'github-pages-auto' || 'github-pages'", workflow)
        record = workflow.split('  record-approved-app:', 1)[1]
        self.assertIn("if: needs.build.outputs.auto_deploy == 'false'", record)
        self.assertIn('needs: [build, deploy, smoke-test]', record)
        self.assertIn('group: tfda-data-state', record)
        self.assertIn('git add approved-app.json', record)
        self.assertNotIn('--min-structured-coverage 0.98', workflow)

    def test_api_authorization_guard_runs_before_official_download(self):
        workflow = (ROOT / ".github" / "workflows" / "refresh-data.yml").read_text(
            encoding="utf-8"
        )
        self.assertLess(
            workflow.index("TFDA_API_CALLS_AUTHORIZED"),
            workflow.index("official_snapshot.py"),
        )
        self.assertIn("inputs.authorization_ack != true", workflow)
        self.assertIn("incremental_authorization_ack:", workflow)
        self.assertIn("回傳可能超過 25 份", workflow)
        self.assertIn(
            '--incremental-authorization "$INCREMENTAL_AUTHORIZATION"',
            workflow,
        )
        self.assertRegex(
            workflow,
            r"max_items:\n(?:.*\n){0,4}\s+default: \"25\"",
        )
        self.assertIn("sync_structured.py", workflow)
        self.assertIn("--max-update-windows", workflow)
        self.assertLess(
            workflow.index("validate_official_snapshot.py"),
            workflow.index("sync_structured.py"),
        )
        self.assertIn("--max-age-days 14", workflow)
        self.assertLess(
            workflow.index("--max-age-days 14"),
            workflow.index("sync_structured.py"),
        )
        self.assertLess(
            workflow.index("sync_structured.py"),
            workflow.index("Commit the complete batch atomically"),
        )

    def test_nine_official_sources_are_reused_by_default_after_initialization(self):
        workflow = (ROOT / ".github" / "workflows" / "refresh-data.yml").read_text(
            encoding="utf-8"
        )
        self.assertRegex(
            workflow,
            r"official_source_mode:\n(?:.*\n){0,4}\s+default: \"reuse_existing\"",
        )
        self.assertIn("id: data_branch", workflow)
        self.assertIn("initialized=false", workflow)
        self.assertIn(
            "steps.data_branch.outputs.initialized != 'true' && steps.source_mode.outputs.mode != 'refresh_all_nine'",
            workflow,
        )
        self.assertGreaterEqual(
            workflow.count("if: steps.source_mode.outputs.mode == 'refresh_all_nine'"),
            2,
        )

    def test_publication_guard_and_preflight_run_before_pages_upload(self):
        workflow = (ROOT / ".github" / "workflows" / "deploy-pages.yml").read_text(
            encoding="utf-8"
        )
        self.assertIn("SUPERVISOR_APPROVAL_CONFIGURED == 'true'", workflow)
        self.assertIn("PUBLICATION_AUTHORIZED == 'true'", workflow)
        pages_upload = workflow.split("uses: actions/upload-pages-artifact@", 1)[1].split("\n\n", 1)[0]
        self.assertRegex(pages_upload, r"(?m)^          retention-days: 7$")
        self.assertIn("${{ runner.temp }}/publication-preflight.json", workflow)
        self.assertLess(
            workflow.index("release_preflight.py"),
            workflow.index("actions/upload-pages-artifact"),
        )
        self.assertLess(
            workflow.index("approval_summary.py"),
            workflow.index("actions/upload-pages-artifact"),
        )
        self.assertIn("approval-summary.md", workflow)
        self.assertIn("$GITHUB_STEP_SUMMARY", workflow)
        self.assertIn("ref: ${{ steps.refs.outputs.app_ref }}", workflow)
        self.assertIn("ref: ${{ steps.refs.outputs.data_ref }}", workflow)
        self.assertIn("--app-revision \"$APP_SHA\"", workflow)
        self.assertIn("--data-revision \"$DATA_SHA\"", workflow)
        self.assertIn("--source-manifest state/official/current/manifest.json", workflow)
        self.assertIn("--require-incremental", workflow)
        self.assertIn("--allow-initial-building", workflow)
        self.assertIn("--max-incremental-lag-days 14", workflow)
        self.assertEqual(workflow.count("--max-official-snapshot-age-days 14"), 2)
        self.assertIn(
            "${{ steps.release.outputs.site_path }}/data/synonyms.json",
            workflow,
        )
        self.assertIn('--expected-app-sha "${{ needs.build.outputs.app_sha }}"', workflow)
        self.assertIn('--expected-data-sha "${{ needs.build.outputs.data_sha }}"', workflow)
        self.assertGreater(
            workflow.index("verify-deployed.mjs"),
            workflow.index("actions/deploy-pages"),
        )
        smoke = workflow.split("  smoke-test:", 1)[1]
        self.assertIn("ref: ${{ needs.build.outputs.app_sha }}", smoke)

    def test_all_official_actions_are_pinned_to_full_commits(self):
        for path in (ROOT / ".github" / "workflows").glob("*.yml"):
            workflow = path.read_text(encoding="utf-8")
            actions = re.findall(r"uses:\s+(actions/[^@\s]+)@([^\s#]+)", workflow)
            self.assertTrue(actions, f"{path.name} 沒有找到官方 action")
            for name, revision in actions:
                self.assertRegex(
                    revision,
                    r"^[a-f0-9]{40}$",
                    f"{path.name} 的 {name} 未固定到完整 commit",
                )


if __name__ == "__main__":
    unittest.main()
