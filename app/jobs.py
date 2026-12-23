"""Background jobs: a video takes too long for a normal HTTP answer."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from uuid import uuid4

from app import config
from services.ffmpeg_client import FFmpegError


class TooManyJobs(RuntimeError):
    """The queue is full."""


class Job:
    """State of one job. FFmpeg writes its progress to progress_file."""

    def __init__(self, duration, steps):
        self.id = uuid4().hex
        self.progress_file = config.TMP / f"{self.id}.progress"
        self.duration, self.steps, self.step = duration, steps, 0
        self.status, self.result, self.error = "queued", None, None

    def next_step(self):
        """Called after each FFmpeg command."""
        self.step += 1
        self.progress_file.unlink(missing_ok=True)

    def percent(self):
        """Finished commands + the part done of the current one."""
        if self.status == "done":
            return 100
        current = 0.0
        try:
            lines = self.progress_file.read_text().splitlines()
            times = [line for line in lines if line.startswith("out_time_us=")]
            current = int(times[-1].split("=")[1]) / 1e6 / self.duration
        except (OSError, ValueError, IndexError, ZeroDivisionError):
            pass  # nothing written yet
        done = self.step + min(max(current, 0), 1)
        return min(99, int(100 * done / self.steps))

    def public(self):
        """What GET /jobs/{id} returns."""
        return {"job_id": self.id, "status": self.status,
                "progress": self.percent(), "result": self.result,
                "error": self.error}


class JobManager:
    """Runs jobs in threads. They live in memory: a restart loses them."""

    def __init__(self, workers=2):
        self.pool = ThreadPoolExecutor(workers)
        self.jobs = {}
        self.lock = Lock()

    def busy(self):
        """Is there any job waiting or running?"""
        return any(job.status in ("queued", "running")
                   for job in list(self.jobs.values()))

    def submit(self, function, *args, duration=0, steps=1):
        """Queue function(*args, job=job)."""
        with self.lock:
            active = sum(job.status in ("queued", "running")
                         for job in self.jobs.values())
            if active >= config.MAX_ACTIVE_JOBS:
                raise TooManyJobs("Too many jobs, try again later")
            job = Job(duration, steps)
            self.jobs[job.id] = job
        self.pool.submit(self._run, job, function, args)
        return job.public()

    @staticmethod
    def _run(job, function, args):
        job.status = "running"
        try:
            job.result = function(*args, job=job)
            job.status = "done"
        except (FFmpegError, ValueError) as error:
            job.error, job.status = str(error), "failed"
        except Exception:  # pylint: disable=broad-except
            # A bug must not leave the job "running" forever
            job.error, job.status = "internal error", "failed"
            raise
        finally:
            job.progress_file.unlink(missing_ok=True)
