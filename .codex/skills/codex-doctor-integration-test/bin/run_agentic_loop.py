#!/usr/bin/env python3
import argparse
import json
import os
import shlex
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def resolve_run_dir(base_dir: Path, run_dir_arg: str | None) -> Path:
    if run_dir_arg:
        return Path(run_dir_arg).resolve()
    latest_path = base_dir / "latest.json"
    if latest_path.exists():
        try:
            latest = load_json(latest_path)
            run_dir = latest.get("run_dir")
            if run_dir:
                return Path(run_dir)
        except Exception:
            pass
    if (base_dir / "prompt.json").exists():
        return base_dir.resolve()
    return base_dir.resolve()


def normalize_args(raw_args: Any) -> list[str]:
    if raw_args is None:
        return []
    if isinstance(raw_args, str):
        return shlex.split(raw_args)
    if isinstance(raw_args, list):
        return [str(arg) for arg in raw_args]
    return []


def substitute_args(args: list[str], mapping: dict[str, str]) -> list[str]:
    resolved = []
    for arg in args:
        updated = arg
        for key, value in mapping.items():
            updated = updated.replace(key, value)
        resolved.append(updated)
    return resolved


def build_command(
    prompt: dict[str, Any], agents_path: Path, prompt_path: Path, repo_root: Path
) -> tuple[list[str], int]:
    agentic_config = prompt.get("agentic_loop")
    config: dict[str, Any] = agentic_config if isinstance(agentic_config, dict) else {}
    cmd = config.get("cmd") or "codex"
    raw_args = config.get("args") or [
        "exec",
        "-C",
        "{repo_root}",
        "{change_prompt}",
    ]
    args = normalize_args(raw_args)
    change_prompt = str(prompt.get("change_prompt") or "").strip()
    plan_instruction = str(prompt.get("plan_instruction") or "").strip()
    if plan_instruction:
        change_prompt = f"{plan_instruction} {change_prompt}".strip()
    mapping = {
        "{agents_path}": str(agents_path),
        "{change_prompt}": change_prompt,
        "{prompt_path}": str(prompt_path),
        "{run_dir}": str(prompt_path.parent),
        "{repo_root}": str(repo_root),
    }
    args = substitute_args(args, mapping)
    timeout = int(config.get("timeout_seconds") or 1800)
    return [cmd] + args, timeout


def run_command(cmd: list[str], cwd: Path, env: dict, timeout: int, log_path: Path) -> dict:
    started_at = now_iso()
    start_time = time.time()
    exit_code = None
    status = "FAIL"

    try:
        with log_path.open("w", encoding="utf-8") as log_file:
            result = subprocess.run(
                cmd,
                cwd=str(cwd),
                env=env,
                stdout=log_file,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=timeout,
            )
        exit_code = result.returncode
        status = "PASS" if exit_code == 0 else "FAIL"
    except FileNotFoundError as exc:
        with log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(f"Command not found: {exc}\n")
        status = "FAIL"
    except subprocess.TimeoutExpired:
        with log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(f"Command timed out after {timeout} seconds.\n")
        status = "FAIL"

    ended_at = now_iso()
    duration = round(time.time() - start_time, 2)
    cmd_display = " ".join(shlex.quote(part) for part in cmd)

    return {
        "cmd": cmd_display,
        "status": status,
        "exit_code": exit_code,
        "duration_seconds": duration,
        "started_at": started_at,
        "ended_at": ended_at,
    }


def prepare_codex_env(repo_root: Path, env: dict) -> dict:
    codex_home = repo_root / ".codex-home"
    cache_root = codex_home / ".cache" / "codex"
    cache_root.mkdir(parents=True, exist_ok=True)
    env = dict(env)
    env["HOME"] = str(codex_home)
    env.setdefault("XDG_CACHE_HOME", str(codex_home / ".cache"))
    env.setdefault("CODEX_NO_UPDATE", "1")
    return env


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the agentic loop via Codex CLI.")
    parser.add_argument(
        "--out-dir", default=".codex-doctor-integration-test", help="Base output directory"
    )
    parser.add_argument("--run-dir", default=None, help="Specific run directory to use")
    args = parser.parse_args()

    base_dir = Path(args.out_dir)
    run_dir = resolve_run_dir(base_dir, args.run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    logs_dir = run_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)

    prompt_path = run_dir / "prompt.json"
    if not prompt_path.exists():
        summary = {
            "cmd": "",
            "status": "FAIL",
            "exit_code": None,
            "duration_seconds": 0,
            "started_at": now_iso(),
            "ended_at": now_iso(),
            "error": "prompt.json missing",
        }
        summary_path = run_dir / "agentic_summary.json"
        summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(str(summary_path))
        return 2

    prompt = load_json(prompt_path)
    repo_root = Path.cwd()
    agents_path = repo_root / "AGENTS.md"

    cmd, timeout = build_command(prompt, agents_path, prompt_path, repo_root)
    log_path = logs_dir / "agentic.log"
    env = prepare_codex_env(repo_root, os.environ.copy())
    summary = run_command(cmd, repo_root, env, timeout, log_path)
    summary.update(
        {
            "agents_path": str(agents_path),
            "prompt_path": str(prompt_path),
            "repo_root": str(repo_root),
        }
    )

    summary_path = run_dir / "agentic_summary.json"
    summary_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(str(summary_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
