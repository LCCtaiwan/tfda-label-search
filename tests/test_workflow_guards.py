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
    def test_public_jobs_never_reference_hospital_sources(self):
        for path in (ROOT / ".github/workflows").glob("*.yml"):
            source=path.read_text()
            for marker in ("FORMULARY_", "formulary-map", "formulary.csv", "formulary_map ",
                           "HIS2_", "drive.google.com", "drive.usercontent.google.com"):
                self.assertNotIn(marker,source,path.name)

    def test_official_refresh_runs_without_a_private_dependency(self):
        workflow=(ROOT / ".github/workflows/refresh-data.yml").read_text()
        steps=["Report NHI update status including failures", "Build initial labels or fetch bounded incremental windows",
               "Validate and describe the new data state", "Commit the complete batch atomically",
               "Add the auditable result to the run summary"]
        positions=[workflow.index("      - name: "+step) for step in steps]
        self.assertEqual(positions,sorted(positions))
        self.assertNotIn("secrets.", workflow)
        self.assertIn("git push origin HEAD:data-state",workflow)
        self.assertNotIn("HEAD:main",workflow)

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
        self.assertEqual(re.findall(r"^        if: (.*)$", block(label_name), re.M), ["env.NHI_ONLY != 'true'"])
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

    def test_rules_only_schedule_reuses_complete_data(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        self.assertEqual(re.findall(r'cron: "(.+?)"', workflow), ["23 2 * * 1", "23 2 * * 0,2-6"])
        self.assertIn("github.event.schedule == '23 2 * * 0,2-6'", workflow)
        self.assertIn("SCHEDULED: ${{ github.event_name == 'schedule' && env.NHI_ONLY != 'true'", workflow)
        self.assertIn("get('partial_progress') is not False", workflow)
        self.assertIn("--require-incremental --max-incremental-lag-days 14 --max-official-snapshot-age-days 14", workflow)
        self.assertIn("if: env.NHI_ONLY != 'true'", workflow.split("id: structured_sync")[1].split("run:")[0])
        summary = workflow.split("      - name: Add the auditable result")[1].split("      - name:")[0]
        self.assertLess(summary.index("exit 0"), summary.index("structured-sync.json"))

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
        self.assertNotIn('continue-on-error', workflow)

    def test_partial_progress_requires_manifest_validation_and_keeps_job_failed(self):
        workflow = (ROOT / ".github/workflows/refresh-data.yml").read_text()
        self.assertIn('timeout-minutes: 330', workflow)
        validate = workflow.split('      - name: Validate and describe', 1)[1].split('      - name:', 1)[0]
        commit = workflow.split('      - name: Commit the complete', 1)[1].split('      - name:', 1)[0]
        self.assertIn("!cancelled() && (success() || steps.structured_sync.outputs.partial_progress == 'true')", validate)
        self.assertIn('checkpoint_args=(--checkpoint-report "$RUNNER_TEMP/structured-sync.json")', validate)
        self.assertIn('--output data-state-manifest.json "${checkpoint_args[@]}"', validate)
        self.assertIn("!cancelled() && steps.validate_state.outcome == 'success'", commit)
        self.assertNotIn('continue-on-error', workflow)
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
