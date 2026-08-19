#!/usr/bin/env python3
"""
ZaloTool — Auto-Message Scheduler
Lên lịch gửi tin nhắn tự động đến nhóm Zalo.
"""
import json
import os
import uuid
import asyncio
from datetime import datetime, timedelta
from pathlib import Path
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

CONFIG_DIR = Path.home() / ".zalotool"
SCHEDULES_FILE = CONFIG_DIR / "schedules.json"


def load_schedules() -> dict:
    if SCHEDULES_FILE.exists():
        try:
            with open(SCHEDULES_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError):
            pass
    return {"jobs": {}}


def save_schedules(data: dict):
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(SCHEDULES_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


class MessageScheduler:
    def __init__(self, zalo_client):
        self.zalo = zalo_client
        self.scheduler = AsyncIOScheduler(timezone="Asia/Ho_Chi_Minh")
        self.data = load_schedules()

    def start(self):
        self.scheduler.start()
        self._restore_jobs()

    def stop(self):
        if self.scheduler.running:
            self.scheduler.shutdown(wait=False)

    def _restore_jobs(self):
        for job_id, job in self.data.get("jobs", {}).items():
            if job.get("enabled", True):
                self._add_apscheduler_job(job_id, job)

    def _add_apscheduler_job(self, job_id: str, job: dict):
        try:
            if job["type"] == "interval":
                trigger = IntervalTrigger(
                    minutes=job.get("every_minutes", 60),
                )
            elif job["type"] == "daily":
                hour, minute = job.get("time", "08:00").split(":")
                trigger = CronTrigger(hour=int(hour), minute=int(minute))
            elif job["type"] == "weekly":
                hour, minute = job.get("time", "08:00").split(":")
                day_map = {
                    "mon": "mon", "tue": "tue", "wed": "wed",
                    "thu": "thu", "fri": "fri", "sat": "sat", "sun": "sun",
                    "2": "mon", "3": "tue", "4": "wed",
                    "5": "thu", "6": "fri", "7": "sat", "0": "sun",
                }
                day = day_map.get(job.get("day", "mon").lower(), "mon")
                trigger = CronTrigger(day_of_week=day, hour=int(hour), minute=int(minute))
            elif job["type"] == "cron":
                trigger = CronTrigger(
                    hour=job.get("hour", 8),
                    minute=job.get("minute", 0),
                    day=job.get("day", "*"),
                    month=job.get("month", "*"),
                    day_of_week=job.get("day_of_week", "*"),
                )
            else:
                return

            self.scheduler.add_job(
                self._send_message,
                trigger=trigger,
                id=job_id,
                args=[job_id],
                replace_existing=True,
            )
        except Exception as e:
            print(f"  ⚠️  Lỗi tạo job {job_id}: {e}")

    async def _send_message(self, job_id: str):
        job = self.data["jobs"].get(job_id)
        if not job or not job.get("enabled", True):
            return

        thread_id = job["thread_id"]
        message = job["message"]
        msg_type = job.get("msg_type", "group")
        is_media = job.get("is_media", False)

        try:
            if is_media and message.startswith("http"):
                if any(message.lower().endswith(ext) for ext in [".jpg", ".jpeg", ".png", ".gif", ".webp"]):
                    result = await self.zalo.send_image(thread_id, message, msg_type)
                else:
                    result = await self.zalo.send_link(thread_id, message, msg_type)
            else:
                result = await self.zalo.send_message(thread_id, message, msg_type)

            # Update last run info
            job["last_run"] = datetime.now().isoformat()
            job["run_count"] = job.get("run_count", 0) + 1
            if result.get("success"):
                job["last_status"] = "success"
            else:
                job["last_status"] = f"error: {result.get('error', 'unknown')}"
            save_schedules(self.data)

        except Exception as e:
            job["last_status"] = f"error: {str(e)}"
            save_schedules(self.data)

    def add_job(self, thread_id: str, message: str, schedule_type: str, **kwargs) -> str:
        job_id = str(uuid.uuid4())[:8]
        job = {
            "thread_id": thread_id,
            "message": message,
            "type": schedule_type,
            "msg_type": kwargs.get("msg_type", "group"),
            "is_media": kwargs.get("is_media", False),
            "enabled": True,
            "created_at": datetime.now().isoformat(),
            "last_run": None,
            "last_status": None,
            "run_count": 0,
        }

        if schedule_type == "interval":
            job["every_minutes"] = kwargs.get("every_minutes", 60)
        elif schedule_type == "daily":
            job["time"] = kwargs.get("time", "08:00")
        elif schedule_type == "weekly":
            job["time"] = kwargs.get("time", "08:00")
            job["day"] = kwargs.get("day", "mon")
        elif schedule_type == "cron":
            job["hour"] = kwargs.get("hour", 8)
            job["minute"] = kwargs.get("minute", 0)
            job["day"] = kwargs.get("day", "*")
            job["month"] = kwargs.get("month", "*")
            job["day_of_week"] = kwargs.get("day_of_week", "*")

        self.data["jobs"][job_id] = job
        save_schedules(self.data)
        self._add_apscheduler_job(job_id, job)
        return job_id

    def remove_job(self, job_id: str) -> bool:
        if job_id in self.data["jobs"]:
            try:
                self.scheduler.remove_job(job_id)
            except Exception:
                pass
            del self.data["jobs"][job_id]
            save_schedules(self.data)
            return True
        return False

    def toggle_job(self, job_id: str) -> bool:
        if job_id in self.data["jobs"]:
            job = self.data["jobs"][job_id]
            job["enabled"] = not job["enabled"]
            if job["enabled"]:
                self._add_apscheduler_job(job_id, job)
            else:
                try:
                    self.scheduler.remove_job(job_id)
                except Exception:
                    pass
            save_schedules(self.data)
            return True
        return False

    def get_jobs(self) -> dict:
        return self.data.get("jobs", {})

    def get_job(self, job_id: str) -> dict:
        return self.data.get("jobs", {}).get(job_id)

    def format_jobs(self) -> str:
        jobs = self.data.get("jobs", {})
        if not jobs:
            return "📭 Chưa có lịch gửi tin nhắn nào."

        lines = ["📋 *Lịch gửi tin nhắn*\n"]
        for jid, job in jobs.items():
            status = "🟢" if job.get("enabled", True) else "🔴"
            jtype = job.get("type", "unknown")

            if jtype == "interval":
                sched = f"Mỗi {job.get('every_minutes', 60)} phút"
            elif jtype == "daily":
                sched = f"Hàng ngày lúc {job.get('time', '08:00')}"
            elif jtype == "weekly":
                sched = f"Hàng tuần ({job.get('day', 'mon')}) lúc {job.get('time', '08:00')}"
            elif jtype == "cron":
                sched = f"Cron: {job.get('minute', 0)} {job.get('hour', 8)} {job.get('day', '*')} {job.get('month', '*')} {job.get('day_of_week', '*')}"
            else:
                sched = jtype

            msg_preview = job.get("message", "")[:40]
            if len(job.get("message", "")) > 40:
                msg_preview += "..."

            run_info = ""
            if job.get("last_run"):
                run_info = f" | Đã chạy {job.get('run_count', 0)} lần"

            lines.append(
                f"{status} `{jid}` — {sched}\n"
                f"   📌 Gửi đến: `{job.get('thread_id', '?')}`\n"
                f"   💬 Nội dung: {msg_preview}{run_info}\n"
            )

        return "\n".join(lines)
