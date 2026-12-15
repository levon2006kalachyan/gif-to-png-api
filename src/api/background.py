import logging
import os
import subprocess
import time

from src.api.sqlite_storage import SQLiteStorage
from src.api.worker import ConversionWorker


def create_logger():
    logger = logging.getLogger("background")
    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.FileHandler(
            "journal.log",
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter(
                "%(asctime)s | PID=%(process)d | "
                "%(levelname)s | %(message)s"
            )
        )
        logger.addHandler(handler)

    return logger


class BackgroundProcessor:
    """Sequential asynchronous instruction processor."""

    def __init__(self, storage, interval, test_mode=False):
        self.storage = storage
        self.interval = interval
        self.checked = -1
        self.triggered = None
        self.converter = ConversionWorker(
            storage,
            test_mode=test_mode,
        )
        self.logger = create_logger()

    def process_instruction(self, instruction):
        instruction_id = instruction["id"]
        started = time.monotonic()

        self.logger.info(
            "Instruction %s: execution started",
            instruction_id,
        )

        result = ""
        failure = ""
        stage = "completed"

        try:
            self.logger.info(
                "Instruction %s: CLI started, argument=%s",
                instruction_id,
                instruction["argument"],
            )

            result = self.converter._convert(
                instruction,
                time.time_ns(),
            )

            self.logger.info(
                "Instruction %s: CLI finished, result=%s",
                instruction_id,
                result,
            )

        except (
            OSError,
            RuntimeError,
            subprocess.TimeoutExpired,
        ) as error:
            stage = "failed"
            failure = str(error)

            self.logger.error(
                "Instruction %s: execution failed: %s",
                instruction_id,
                failure,
            )

        duration = int(
            (time.monotonic() - started) * 1000
        )

        completion = self.storage.add_completion(
            instruction_id=instruction_id,
            result=result,
            stage=stage,
            failure=failure,
            cache_hit=0,
            duration=duration,
        )

        self.logger.info(
            "Instruction %s: Completion %s saved, "
            "stage=%s, duration=%s ms",
            instruction_id,
            completion["id"],
            stage,
            duration,
        )

        return completion

    def run_iteration(self, stop_event):
        self.logger.info(
            "Checking database: checked=%s",
            self.checked,
        )

        instructions = self.storage.scan_pending_instructions(
            self.checked
        )

        if not instructions:
            remaining = self.storage.scan_pending_instructions(-1)

            if remaining:
                self.checked = min(
                    self.checked,
                    min(
                        item["timestamp"]
                        for item in remaining
                    ) - 1,
                )

                instructions = (
                    self.storage.scan_pending_instructions(
                        self.checked
                    )
                )

        if instructions:
            self.triggered = int(time.time())

            self.logger.info(
                "Found %s instructions, triggered=%s",
                len(instructions),
                self.triggered,
            )

            for instruction in instructions:
                self.process_instruction(instruction)

            self.checked = self.triggered

            self.logger.info(
                "Batch completed: checked=%s",
                self.checked,
            )

            # Recover tasks inserted during the previous batch,
            # including tasks with the same integer timestamp.
            remaining = self.storage.scan_pending_instructions(-1)

            if remaining:
                self.checked = min(
                    self.checked,
                    min(item["timestamp"] for item in remaining) - 1,
                )

                self.logger.info(
                    "Pending tasks detected: checked adjusted to %s",
                    self.checked,
                )

            return True

        self.logger.info(
            "No pending instructions. Waiting %s minutes",
            self.interval,
        )

        stop_event.wait(self.interval * 60)
        return False

    def run(self, stop_event):
        self.logger.info(
            "Background process started: PID=%s, interval=%s",
            os.getpid(),
            self.interval,
        )

        try:
            while not stop_event.is_set():
                self.run_iteration(stop_event)
        finally:
            self.logger.info("Background process stopped")


def run_background(db_path, interval, test_mode, stop_event):
    storage = SQLiteStorage(db_path)

    try:
        processor = BackgroundProcessor(
            storage,
            interval,
            test_mode=test_mode,
        )
        processor.run(stop_event)
    finally:
        storage.close()
