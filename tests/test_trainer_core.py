import json
import tempfile
import unittest
from pathlib import Path

from trainer_core import TypingSession, save_session, stats_path, user_key


class TypingSessionTests(unittest.TestCase):
    def test_correct_typing_completes_session(self) -> None:
        session = TypingSession("Ab")
        session.start(now=100)
        self.assertTrue(session.type_char("A", now=101))
        self.assertTrue(session.type_char("b", now=102))
        self.assertTrue(session.completed)
        self.assertEqual(session.position, 2)
        self.assertEqual(session.total_errors, 0)
        self.assertEqual(session.correct_characters, 2)
        self.assertEqual(session.elapsed(now=500), 2)

    def test_timer_starts_on_first_character(self) -> None:
        session = TypingSession("a")
        self.assertIsNone(session.started_at)
        session.type_char("a", now=50)
        self.assertEqual(session.started_at, 50)

    def test_case_sensitive_error_can_be_corrected(self) -> None:
        session = TypingSession("A")
        session.start(now=0)
        self.assertFalse(session.type_char("a", now=1))
        self.assertEqual(session.total_errors, 1)
        self.assertEqual(session.remaining_errors, 1)
        self.assertEqual(session.correct_characters, 0)
        self.assertTrue(session.backspace())
        self.assertEqual(session.position, 0)
        self.assertEqual(session.corrected_errors, 1)
        self.assertEqual(session.remaining_errors, 0)
        self.assertIsNone(session.finished_at)
        self.assertTrue(session.type_char("A", now=2))
        self.assertEqual(session.total_errors, 1)
        self.assertEqual(session.correct_characters, 1)
        self.assertEqual(session.keystrokes, 2)
        self.assertEqual(session.accuracy, 50.0)

    def test_error_can_be_carried_forward(self) -> None:
        session = TypingSession("ab")
        session.start(now=0)
        self.assertFalse(session.type_char("x", now=1))
        self.assertEqual(session.position, 1)
        self.assertTrue(session.type_char("b", now=2))
        self.assertEqual(session.total_errors, 1)
        self.assertEqual(session.remaining_errors, 1)
        self.assertEqual(session.correct_characters, 1)
        self.assertEqual(
            session.error_log,
            [{"position": 1, "expected": "a", "typed": "x"}],
        )

    def test_backspace_removes_correct_character(self) -> None:
        session = TypingSession("ab")
        session.start(now=0)
        session.type_char("a", now=1)
        self.assertTrue(session.backspace())
        self.assertEqual(session.position, 0)
        self.assertEqual(session.typed, {})
        self.assertEqual(session.backspaces, 1)
        self.assertEqual(session.correct_characters, 0)
        self.assertFalse(session.backspace())

    def test_summary_uses_elapsed_time_and_correct_characters(self) -> None:
        session = TypingSession("ab")
        session.start(now=100)
        session.type_char("a", now=101)
        session.type_char("b", now=121)
        summary = session.summary(now=999)
        self.assertTrue(summary["completed"])
        self.assertEqual(summary["duration_seconds"], 21)
        self.assertEqual(summary["correct_characters"], 2)
        self.assertEqual(summary["accuracy_percent"], 100.0)
        self.assertAlmostEqual(summary["wpm"], 1.14)

    def test_partial_session_can_be_finished(self) -> None:
        session = TypingSession("abc")
        session.start(now=10)
        session.type_char("a", now=11)
        session.finish(now=21)
        self.assertFalse(session.completed)
        self.assertEqual(session.elapsed(now=100), 11)
        self.assertFalse(session.summary()["completed"])

    def test_newline_and_tab_are_typed_exactly(self) -> None:
        session = TypingSession("\n\t")
        session.start(now=0)
        self.assertTrue(session.type_char("\n", now=1))
        self.assertTrue(session.type_char("\t", now=2))
        self.assertTrue(session.completed)
        self.assertEqual(session.total_errors, 0)

    def test_empty_passage_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            TypingSession("")


class StatisticsTests(unittest.TestCase):
    def test_sessions_are_appended_to_per_user_file(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            first = TypingSession("A")
            first.start(now=0)
            first.type_char("a", now=1)
            path, record = save_session(
                temporary_directory, "Alice", "/tmp/passage.txt", first, now=2
            )
            self.assertEqual(path, Path(temporary_directory) / "alice.jsonl")
            self.assertEqual(record["name"], "Alice")
            self.assertEqual(record["passage_file"], "passage.txt")
            self.assertEqual(record["total_errors"], 1)
            second = TypingSession("A")
            second.start(now=0)
            second.type_char("A", now=1)
            save_session(temporary_directory, "Alice", "passage.txt", second, now=2)
            lines = path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertEqual(json.loads(lines[0])["total_errors"], 1)
            self.assertEqual(json.loads(lines[1])["total_errors"], 0)

    def test_user_names_are_safe_file_names(self) -> None:
        self.assertEqual(user_key(" Henrik "), "henrik")
        self.assertEqual(user_key("../Alice"), "alice")
        self.assertEqual(user_key("***"), "anonymous")
        self.assertEqual(
            stats_path("/tmp/stats", "../Alice"), Path("/tmp/stats/alice.jsonl")
        )


if __name__ == "__main__":
    unittest.main()
