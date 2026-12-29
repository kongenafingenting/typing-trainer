from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_STATS_DIR = Path.home() / "typing-trainer-stats"


@dataclass
class TypingSession:
    passage: str
    position: int = 0
    typed: dict[int, str] = field(default_factory=dict)
    incorrect: dict[int, str] = field(default_factory=dict)
    error_log: list[dict[str, Any]] = field(default_factory=list)
    total_errors: int = 0
    corrected_errors: int = 0
    backspaces: int = 0
    keystrokes: int = 0
    started_at: float | None = None
    finished_at: float | None = None

    def __post_init__(self) -> None:
        if not self.passage:
            raise ValueError("The passage must not be empty.")

    @staticmethod
    def _now(now: float | None) -> float:
        return time.monotonic() if now is None else now

    def start(self, now: float | None = None) -> None:
        if self.started_at is None:
            self.started_at = self._now(now)

    @property
    def completed(self) -> bool:
        return self.position >= len(self.passage)

    @property
    def correct_characters(self) -> int:
        return sum(
            1
            for index, char in self.typed.items()
            if index < len(self.passage) and char == self.passage[index]
        )

    @property
    def remaining_errors(self) -> int:
        return len(self.incorrect)

    @property
    def accuracy(self) -> float:
        if self.keystrokes == 0:
            return 100.0
        correct_keystrokes = self.keystrokes - self.total_errors
        return max(0.0, correct_keystrokes / self.keystrokes * 100.0)

    def type_char(self, char: str, now: float | None = None) -> bool:
        if len(char) != 1:
            raise ValueError("type_char expects exactly one character.")
        if self.finished_at is not None:
            raise RuntimeError("The session has already finished.")
        if self.completed:
            raise RuntimeError("The passage is already complete.")
        self.start(now)
        index = self.position
        expected = self.passage[index]
        self.keystrokes += 1
        correct = char == expected
        self.typed[index] = char
        if correct:
            self.incorrect.pop(index, None)
        else:
            self.total_errors += 1
            self.incorrect[index] = char
            self.error_log.append(
                {
                    "position": index + 1,
                    "expected": expected,
                    "typed": char,
                }
            )
        self.position += 1
        if self.completed:
            self.finished_at = self._now(now)
        return correct

    def backspace(self) -> bool:
        if self.position == 0:
            return False
        self.position -= 1
        index = self.position
        self.typed.pop(index, None)
        if index in self.incorrect:
            del self.incorrect[index]
            self.corrected_errors += 1
        self.backspaces += 1
        self.finished_at = None
        return True

    def finish(self, now: float | None = None) -> None:
        self.start(now)
        if self.finished_at is None:
            self.finished_at = self._now(now)

    def elapsed(self, now: float | None = None) -> float:
        if self.started_at is None:
            return 0.0
        end = self.finished_at
        if end is None:
            end = self._now(now)
        return max(0.0, end - self.started_at)

    def wpm(self, now: float | None = None) -> float:
        minutes = self.elapsed(now) / 60.0
        if minutes <= 0:
            return 0.0
        return (self.correct_characters / 5.0) / minutes

    def summary(self, now: float | None = None) -> dict[str, Any]:
        elapsed = self.elapsed(now)
        minutes = elapsed / 60.0
        wpm = (self.correct_characters / 5.0) / minutes if minutes > 0 else 0.0
        return {
            "completed": self.completed,
            "duration_seconds": round(elapsed, 3),
            "passage_characters": len(self.passage),
            "characters_typed": len(self.typed),
            "correct_characters": self.correct_characters,
            "keystrokes": self.keystrokes,
            "backspaces": self.backspaces,
            "total_errors": self.total_errors,
            "corrected_errors": self.corrected_errors,
            "remaining_errors": self.remaining_errors,
            "accuracy_percent": round(self.accuracy, 2),
            "wpm": round(wpm, 2),
        }


def user_key(name: str) -> str:
    cleaned = re.sub(
        r"[^\w-]+", "_", name.strip().casefold(), flags=re.UNICODE
    )
    cleaned = cleaned.strip("_.-")[:80].rstrip("_")
    return cleaned or "anonymous"


def stats_path(stats_dir: str | Path, name: str) -> Path:
    return Path(stats_dir) / f"{user_key(name)}.jsonl"


def save_session(
    stats_dir: str | Path,
    name: str,
    passage_file: str | Path,
    session: TypingSession,
    now: float | None = None,
) -> tuple[Path, dict[str, Any]]:
    if not name.strip():
        raise ValueError("A name is required to save statistics.")
    path = stats_path(stats_dir, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "schema_version": 1,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "name": name.strip(),
        "passage_file": Path(passage_file).name,
        **session.summary(now),
        "error_log": session.error_log,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return path, record
