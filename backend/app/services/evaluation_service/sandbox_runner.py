import shutil
import time
import uuid
from pathlib import Path

from app.models.models import (
    Challenge,
    Submission,
    SubmissionResultStatus,
    SubmissionVerdict,
    TestCase,
    WorkspaceSnapshot,
)
from app.sandbox.runtime import SandboxRuntime, SandboxSpec, SecurityPolicy
from app.sandbox.sidecars import SidecarGroup
from app.workspaces.snapshots import safe_extract_snapshot


async def evaluate_in_clean_sandbox(
    runtime: SandboxRuntime,
    submission: Submission,
    challenge: Challenge,
    test_cases: list[TestCase],
    skill_names: list[str],
    snapshot: WorkspaceSnapshot | None = None,
    image_override: str | None = None,
    oci_runtime: str | None = None,
) -> dict:
    """Provision a clean, isolated sandbox, run tests deterministically, and destroy it."""
    eval_id = f"eval-{submission.id.hex[:12]}-{uuid.uuid4().hex[:6]}"
    eval_dir = Path(f"/tmp/skillproof_{eval_id}").resolve()
    eval_dir.mkdir(parents=True, exist_ok=True)

    image = image_override or (
        "node:20-alpine" if submission.language in {"javascript", "typescript"} else "python:3.11-slim"
    )

    if snapshot is not None:
        safe_extract_snapshot(Path(snapshot.archive_path), eval_dir)
    else:
        ext = "js" if submission.language in {"javascript", "typescript"} else "py"
        (eval_dir / f"solution.{ext}").write_text(
            submission.source_code, encoding="utf-8"
        )

    sidecar_names = (
        (challenge.sample_data_and_config or {}).get("sidecars") or []
    )
    sidecar_group: SidecarGroup | None = None
    sidecar_env: dict[str, str] = {}
    network_mode = "none"

    if sidecar_names:
        sidecar_group = SidecarGroup(eval_id=eval_id)
        sidecar_env = await sidecar_group.start(sidecar_names)
        network_mode = sidecar_group.network_name

    spec = SandboxSpec(
        workspace_id=eval_id,
        image=image,
        host_workspace_dir=eval_dir,
        container_workdir="/workspace",
        policy=SecurityPolicy(
            uid=10001,
            gid=10001,
            read_only_rootfs=True,
            network_mode=network_mode,
            pids_limit=64,
            cpus=0.5,
            memory_mb=256,
            oci_runtime=oci_runtime,
        ),
        env=sidecar_env,
    )

    try:
        handle = await runtime.provision(spec)
    except Exception:
        if sidecar_group is not None:
            await sidecar_group.teardown()
        shutil.rmtree(eval_dir, ignore_errors=True)
        raise
    timeout_s = max(1, min(30, (challenge.time_limit or 5000) // 1000))

    results_payload = []
    passed_tests = 0
    total_points = 0
    earned_points = 0
    total_exec_time = 0.0
    any_timeout = False
    any_runtime_error = False

    try:
        for test in test_cases:
            total_points += test.points
            # Write test input to hidden runner file inside mounted /workspace
            input_file = eval_dir / ".sp_input.txt"
            input_file.write_text(test.input_data, encoding="utf-8")

            if (eval_dir / "run_test.sh").exists():
                cmd = ["/bin/sh", "-c", "/bin/sh /workspace/run_test.sh < /workspace/.sp_input.txt"]
            elif submission.language in {"javascript", "typescript"}:
                entry = "index.js" if (eval_dir / "index.js").exists() else "solution.js"
                cmd = ["/bin/sh", "-c", f"node /workspace/{entry} < /workspace/.sp_input.txt"]
            else:
                entry = "main.py" if (eval_dir / "main.py").exists() else "solution.py"
                cmd = ["/bin/sh", "-c", f"python3 /workspace/{entry} < /workspace/.sp_input.txt"]

            start = time.monotonic()
            exec_res = await runtime.exec_command(
                handle, cmd, timeout_seconds=timeout_s
            )
            elapsed = round(time.monotonic() - start, 4)
            total_exec_time += elapsed

            actual = exec_res.stdout.strip()
            expected = test.expected_output.strip()

            if exec_res.timed_out:
                any_timeout = True
                status = SubmissionResultStatus.ERROR
                err_msg = f"Time limit exceeded ({timeout_s}s)"
            elif exec_res.exit_code != 0:
                any_runtime_error = True
                status = SubmissionResultStatus.ERROR
                err_msg = exec_res.stderr.strip() or f"Exit code {exec_res.exit_code}"
            elif actual == expected:
                status = SubmissionResultStatus.PASSED
                passed_tests += 1
                earned_points += test.points
                err_msg = None
            else:
                status = SubmissionResultStatus.FAILED
                err_msg = "Output mismatch"

            results_payload.append(
                {
                    "test_case_id": test.id,
                    "status": status,
                    "actual_output": actual,
                    "execution_time": elapsed,
                    "memory_used": 1024,
                    "error_message": err_msg,
                }
            )
    finally:
        try:
            await runtime.destroy(handle)
        finally:
            if sidecar_group is not None:
                await sidecar_group.teardown()
            shutil.rmtree(eval_dir, ignore_errors=True)

    total_tests = len(test_cases)
    score = (earned_points / total_points) * 100 if total_points > 0 else 0.0

    if passed_tests == total_tests:
        verdict = SubmissionVerdict.PASSED
    elif any_timeout:
        verdict = SubmissionVerdict.TIME_LIMIT_EXCEEDED
    elif any_runtime_error:
        verdict = SubmissionVerdict.RUNTIME_ERROR
    else:
        verdict = SubmissionVerdict.WRONG_ANSWER

    skills_demonstrated = skill_names if verdict == SubmissionVerdict.PASSED else []
    weakness_indicators = [] if verdict == SubmissionVerdict.PASSED else skill_names

    return {
        "results": results_payload,
        "total_tests": total_tests,
        "passed_tests": passed_tests,
        "score": score,
        "verdict": verdict,
        "execution_time": round(total_exec_time, 4),
        "memory_used": 1024 if total_tests else 0,
        "skills_demonstrated": skills_demonstrated,
        "weakness_indicators": weakness_indicators,
    }
