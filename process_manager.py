"""Centralized subprocess lifecycle tracker and cancellation manager for Prometheus (STUDIO-01)."""

from __future__ import annotations

import atexit
import shutil
import subprocess
import sys
import threading
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator, Sequence


class JobCancelledError(RuntimeError):
    """Raised when a managed background subprocess is cancelled by the user or on shutdown."""


def default_subprocess_flags() -> int:
    """Return CREATE_NO_WINDOW on Windows so bundled ffmpeg never flashes a console."""
    return subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0


@dataclass
class ManagedJob:
    job_id: str
    category: str
    label: str
    process: subprocess.Popen[Any]
    started_at: float = field(default_factory=time.monotonic)
    temp_paths: list[Path] = field(default_factory=list)
    cancel_event: threading.Event = field(default_factory=threading.Event)


def _safe_close_pipe(pipe: Any) -> None:
    if pipe is None:
        return
    try:
        pipe.close()
    except Exception:
        pass


def _terminate_process(proc: subprocess.Popen[Any]) -> None:
    """Terminate a child process gracefully, then force-kill if still alive."""
    try:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=2.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                try:
                    proc.wait(timeout=1.0)
                except subprocess.TimeoutExpired:
                    pass
    except (OSError, ProcessLookupError):
        pass
    finally:
        _safe_close_pipe(getattr(proc, "stdin", None))
        _safe_close_pipe(getattr(proc, "stdout", None))
        _safe_close_pipe(getattr(proc, "stderr", None))


def _cleanup_temp_paths(paths: Sequence[Path]) -> None:
    for p in paths:
        try:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=True)
            elif p.exists():
                p.unlink(missing_ok=True)
        except OSError:
            pass


class ProcessManager:
    """Thread-safe registry for long-running FFmpeg / CLI subprocesses."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._jobs: dict[str, ManagedJob] = {}

    def register(
        self,
        process: subprocess.Popen[Any],
        *,
        category: str = "ffmpeg",
        label: str = "",
        temp_paths: Sequence[Path] | None = None,
        job_id: str | None = None,
    ) -> ManagedJob:
        jid = (job_id or "").strip() or f"{category}_{uuid.uuid4().hex[:10]}"
        job = ManagedJob(
            job_id=jid,
            category=category or "ffmpeg",
            label=label or category or "job",
            process=process,
            temp_paths=[Path(p) for p in (temp_paths or ())],
        )
        with self._lock:
            self._jobs[jid] = job
        return job

    def unregister(self, job_id: str) -> None:
        with self._lock:
            self._jobs.pop(job_id, None)

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
        if job is None:
            return {"ok": False, "cancelled": 0, "error": "İşlem bulunamadı."}
        job.cancel_event.set()
        _terminate_process(job.process)
        _cleanup_temp_paths(job.temp_paths)
        self.unregister(job.job_id)
        return {"ok": True, "cancelled": 1, "job_id": job.job_id}

    def cancel_category(self, category: str) -> dict[str, Any]:
        target_cat = (category or "").strip().lower()
        if not target_cat:
            return self.cancel_all()
        with self._lock:
            matches = [j for j in self._jobs.values() if j.category.lower() == target_cat]
        count = 0
        for job in matches:
            job.cancel_event.set()
            _terminate_process(job.process)
            _cleanup_temp_paths(job.temp_paths)
            self.unregister(job.job_id)
            count += 1
        return {"ok": True, "cancelled": count, "category": target_cat}

    def cancel_all(self) -> dict[str, Any]:
        with self._lock:
            all_jobs = list(self._jobs.values())
            self._jobs.clear()
        for job in all_jobs:
            job.cancel_event.set()
            _terminate_process(job.process)
            _cleanup_temp_paths(job.temp_paths)
        return {"ok": True, "cancelled": len(all_jobs)}

    def list_active(self) -> list[dict[str, Any]]:
        now = time.monotonic()
        with self._lock:
            items = []
            for job in self._jobs.values():
                if job.process.poll() is not None:
                    continue
                items.append(
                    {
                        "job_id": job.job_id,
                        "category": job.category,
                        "label": job.label,
                        "pid": job.process.pid,
                        "elapsed_sec": round(max(0.0, now - job.started_at), 2),
                    }
                )
            return items

    def run(
        self,
        cmd: Sequence[str],
        *,
        category: str = "ffmpeg",
        label: str = "",
        timeout: float | None = None,
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        stdin: Any = None,
        stdout: Any = subprocess.DEVNULL,
        stderr: Any = subprocess.PIPE,
        input_bytes: bytes | str | None = None,
        text: bool = False,
        encoding: str | None = None,
        errors: str | None = None,
        creationflags: int | None = None,
        temp_paths: Sequence[Path] | None = None,
        job_id: str | None = None,
    ) -> subprocess.CompletedProcess[Any]:
        """Run a subprocess synchronously while remaining immediately cancellable."""
        flags = default_subprocess_flags() if creationflags is None else creationflags
        if input_bytes is not None and stdin is None:
            stdin = subprocess.PIPE

        popen_kwargs: dict[str, Any] = {
            "stdin": stdin,
            "stdout": stdout,
            "stderr": stderr,
            "cwd": str(cwd) if cwd is not None else None,
            "env": env,
            "text": text,
            "creationflags": flags,
        }
        if encoding is not None:
            popen_kwargs["encoding"] = encoding
        if errors is not None:
            popen_kwargs["errors"] = errors

        proc = subprocess.Popen(list(cmd), **popen_kwargs)
        job = self.register(proc, category=category, label=label, temp_paths=temp_paths, job_id=job_id)

        result_holder: dict[str, Any] = {"out": None, "err": None, "exc": None}

        def _communicate() -> None:
            try:
                out, err = proc.communicate(input=input_bytes)
                result_holder["out"] = out
                result_holder["err"] = err
            except Exception as exc:  # pragma: no cover - defensive pipe cleanup
                result_holder["exc"] = exc

        worker = threading.Thread(target=_communicate, daemon=True)
        worker.start()

        deadline = (time.monotonic() + float(timeout)) if timeout is not None else None
        try:
            while worker.is_alive():
                if job.cancel_event.is_set():
                    _terminate_process(proc)
                    worker.join(timeout=1.5)
                    _cleanup_temp_paths(job.temp_paths)
                    raise JobCancelledError(f"İşlem iptal edildi: {job.label}")
                if deadline is not None and time.monotonic() >= deadline:
                    _terminate_process(proc)
                    worker.join(timeout=1.5)
                    raise subprocess.TimeoutExpired(
                        list(cmd),
                        timeout,
                        output=result_holder["out"],
                        stderr=result_holder["err"],
                    )
                worker.join(timeout=0.1)

            if job.cancel_event.is_set():
                _cleanup_temp_paths(job.temp_paths)
                raise JobCancelledError(f"İşlem iptal edildi: {job.label}")
            if result_holder["exc"] is not None:
                raise result_holder["exc"]

            return subprocess.CompletedProcess(
                args=list(cmd),
                returncode=proc.returncode if proc.returncode is not None else -1,
                stdout=result_holder["out"],
                stderr=result_holder["err"],
            )
        finally:
            self.unregister(job.job_id)
            _safe_close_pipe(getattr(proc, "stdin", None))
            _safe_close_pipe(getattr(proc, "stdout", None))
            _safe_close_pipe(getattr(proc, "stderr", None))

    @contextmanager
    def popen_context(
        self,
        cmd: Sequence[str],
        *,
        category: str = "ffmpeg",
        label: str = "",
        stdin: Any = subprocess.PIPE,
        stdout: Any = subprocess.DEVNULL,
        stderr: Any = subprocess.PIPE,
        creationflags: int | None = None,
        temp_paths: Sequence[Path] | None = None,
        job_id: str | None = None,
    ) -> Iterator[tuple[subprocess.Popen[Any], ManagedJob]]:
        """Context manager for streaming-stdin subprocesses with guaranteed cleanup."""
        flags = default_subprocess_flags() if creationflags is None else creationflags
        proc = subprocess.Popen(
            list(cmd),
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            creationflags=flags,
        )
        job = self.register(proc, category=category, label=label, temp_paths=temp_paths, job_id=job_id)
        try:
            yield proc, job
        except BaseException:
            _terminate_process(proc)
            _cleanup_temp_paths(job.temp_paths)
            raise
        finally:
            if proc.poll() is None:
                _terminate_process(proc)
            self.unregister(job.job_id)
            _safe_close_pipe(getattr(proc, "stdin", None))
            _safe_close_pipe(getattr(proc, "stdout", None))
            _safe_close_pipe(getattr(proc, "stderr", None))


process_manager = ProcessManager()
run_managed = process_manager.run
popen_managed = process_manager.popen_context

atexit.register(process_manager.cancel_all)
