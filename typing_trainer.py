from __future__ import annotations

import argparse
import tkinter as tk
import tkinter.font as tkfont
from pathlib import Path
from tkinter import filedialog, messagebox

from trainer_core import DEFAULT_STATS_DIR, TypingSession, save_session

BLUE = "#0000A8"
WHITE = "#FFFFFF"
RED = "#FF5555"
BLACK = "#000000"


def format_time(seconds: float) -> str:
    total = max(0, int(seconds))
    minutes, secs = divmod(total, 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def display_char(char: str, typed: bool = False) -> str:
    if char == "\n":
        return "↵"
    if char == "\t":
        return "→"
    if char == " " and typed:
        return "·"
    return char


class TypingTrainerApp:
    def __init__(self, root: tk.Tk, stats_dir: Path) -> None:
        self.root = root
        self.stats_dir = stats_dir
        self.name = ""
        self.passage = ""
        self.passage_path: Path | None = None
        self.session: TypingSession | None = None
        self.active = False
        self.saved = False
        self.last_record: dict | None = None
        self.last_stats_path: Path | None = None
        self.last_save_error: str | None = None
        self.cursor_visible = True
        self.first_row = 0
        self.rows: list[list[tuple[int, str]]] = []
        self.positions: dict[int, tuple[int, int]] = {}
        self.layout_columns = 0
        self.canvas: tk.Canvas | None = None
        self.font: tkfont.Font | None = None
        self.cursor_job: str | None = None
        self.status_job: str | None = None
        self.name_var = tk.StringVar()
        self.path_var = tk.StringVar()
        self.status_var = tk.StringVar()
        self.root.title("Typing Trainer")
        self.root.configure(bg=BLUE)
        self.root.geometry("960x640")
        self.root.minsize(640, 420)
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_start()

    def cancel_jobs(self) -> None:
        for attribute in ("cursor_job", "status_job"):
            job = getattr(self, attribute)
            if job is not None:
                try:
                    self.root.after_cancel(job)
                except tk.TclError:
                    pass
                setattr(self, attribute, None)

    def clear(self) -> None:
        self.cancel_jobs()
        for child in self.root.winfo_children():
            child.destroy()
        self.canvas = None

    def show_start(self) -> None:
        self.active = False
        self.clear()
        self.name_var.set(self.name)
        self.path_var.set(str(self.passage_path) if self.passage_path else "")
        frame = tk.Frame(self.root, bg=BLUE)
        frame.pack(fill="both", expand=True, padx=28, pady=28)
        frame.columnconfigure(1, weight=1)
        tk.Label(
            frame,
            text="TYPING TRAINER",
            bg=BLUE,
            fg=WHITE,
            font=("Helvetica", 22, "bold"),
        ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 24))
        tk.Label(frame, text="Name", bg=BLUE, fg=WHITE, font=("Helvetica", 12)).grid(
            row=1, column=0, sticky="w", padx=(0, 12), pady=6
        )
        name_entry = tk.Entry(
            frame,
            textvariable=self.name_var,
            bg=WHITE,
            fg=BLACK,
            insertbackground=BLACK,
            font=("Helvetica", 12),
        )
        name_entry.grid(row=1, column=1, columnspan=2, sticky="ew", pady=6)
        tk.Label(
            frame, text="Text file", bg=BLUE, fg=WHITE, font=("Helvetica", 12)
        ).grid(row=2, column=0, sticky="w", padx=(0, 12), pady=6)
        tk.Entry(
            frame,
            textvariable=self.path_var,
            bg=WHITE,
            fg=BLACK,
            insertbackground=BLACK,
            font=("Helvetica", 12),
        ).grid(row=2, column=1, sticky="ew", pady=6)
        tk.Button(
            frame,
            text="Browse...",
            command=self.choose_file,
            bg=WHITE,
            fg=BLUE,
            activebackground=WHITE,
            activeforeground=BLUE,
        ).grid(row=2, column=2, sticky="ew", padx=(8, 0), pady=6)
        tk.Button(
            frame,
            text="Start typing",
            command=self.start_from_form,
            bg=WHITE,
            fg=BLUE,
            activebackground=WHITE,
            activeforeground=BLUE,
            font=("Helvetica", 12, "bold"),
            padx=12,
            pady=6,
        ).grid(row=3, column=1, columnspan=2, sticky="ew", pady=(18, 12))
        tk.Label(
            frame,
            text=(
                "Enter your name and choose a UTF-8 text file. "
                "Type exactly, including upper and lower case."
            ),
            bg=BLUE,
            fg=WHITE,
            font=("Helvetica", 11),
            wraplength=760,
            justify="left",
        ).grid(row=4, column=0, columnspan=3, sticky="w", pady=(12, 0))
        tk.Label(
            frame,
            text=f"Statistics are saved in: {self.stats_dir}",
            bg=BLUE,
            fg=WHITE,
            font=("Helvetica", 10),
            wraplength=760,
            justify="left",
        ).grid(row=5, column=0, columnspan=3, sticky="w", pady=(12, 0))
        name_entry.focus_set()

    def choose_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Choose passage text file",
            filetypes=[("Text files", "*.txt"), ("All files", "*")],
        )
        if path:
            self.path_var.set(path)

    def start_from_form(self) -> None:
        name = self.name_var.get().strip()
        if not name:
            messagebox.showwarning("Name required", "Enter your name first.", parent=self.root)
            return
        raw_path = self.path_var.get().strip()
        if not raw_path:
            messagebox.showwarning("Text file required", "Choose a passage file.", parent=self.root)
            return
        path = Path(raw_path).expanduser()
        if not path.is_file():
            messagebox.showerror("File not found", f"Cannot open:\n{path}", parent=self.root)
            return
        try:
            passage = path.read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as error:
            messagebox.showerror("File error", str(error), parent=self.root)
            return
        if not passage:
            messagebox.showwarning("Empty file", "The passage file is empty.", parent=self.root)
            return
        self.name = name
        self.passage_path = path
        self.start_session(passage)

    def start_session(self, passage: str) -> None:
        self.passage = passage
        self.session = TypingSession(passage)
        self.saved = False
        self.last_record = None
        self.last_stats_path = None
        self.last_save_error = None
        self.cursor_visible = True
        self.first_row = 0
        self.layout_columns = 0
        self.show_typing()

    def show_typing(self) -> None:
        self.clear()
        self.active = True
        frame = tk.Frame(self.root, bg=BLUE)
        frame.pack(fill="both", expand=True)
        tk.Label(
            frame,
            textvariable=self.status_var,
            bg=BLUE,
            fg=WHITE,
            font=("Helvetica", 11),
            anchor="w",
            justify="left",
        ).pack(fill="x", padx=12, pady=(10, 4))
        self.canvas = tk.Canvas(
            frame,
            bg=BLUE,
            highlightthickness=0,
            takefocus=True,
        )
        self.canvas.pack(fill="both", expand=True, padx=12)
        self.canvas.bind("<Key>", self.on_key)
        self.canvas.bind("<Configure>", lambda event: self.update_typing_display())
        self.canvas.bind("<Button-1>", lambda event: self.canvas.focus_set())
        tk.Label(
            frame,
            text="Backspace: correct   Enter: new line   Tab: tab   Esc: finish and save",
            bg=BLUE,
            fg=WHITE,
            font=("Helvetica", 10),
            anchor="w",
        ).pack(fill="x", padx=12, pady=(4, 10))
        self.font = tkfont.Font(root=self.root, family="Menlo", size=16)
        self.update_typing_display()
        self.cursor_job = self.root.after(500, self.blink_cursor)
        self.status_job = self.root.after(200, self.refresh_status)
        self.root.after_idle(self.canvas.focus_set)

    def on_key(self, event: tk.Event) -> str | None:
        if not self.active or self.session is None:
            return None
        if event.keysym == "Escape":
            self.end_session()
            return "break"
        if event.keysym == "BackSpace":
            if self.session.backspace():
                self.update_typing_display()
            return "break"
        if event.keysym in ("Return", "KP_Enter"):
            char = "\n"
        elif event.keysym == "Tab":
            char = "\t"
        elif event.char and len(event.char) == 1 and event.char.isprintable():
            char = event.char
        else:
            return None
        self.session.type_char(char)
        if self.session.completed:
            self.end_session()
        else:
            self.update_typing_display()
        return "break"

    def end_session(self, show_summary: bool = True) -> None:
        if not self.active or self.session is None:
            return
        self.session.finish()
        self.active = False
        self.cancel_jobs()
        self.save_current_session()
        if show_summary:
            self.show_summary()

    def save_current_session(self) -> None:
        if self.saved or self.session is None or self.passage_path is None:
            return
        try:
            path, record = save_session(
                self.stats_dir, self.name, self.passage_path, self.session
            )
        except (OSError, ValueError) as error:
            self.last_save_error = str(error)
            messagebox.showerror(
                "Statistics error",
                f"Could not save statistics:\n{error}",
                parent=self.root,
            )
        else:
            self.saved = True
            self.last_stats_path = path
            self.last_record = record

    def on_close(self) -> None:
        if self.active:
            self.end_session(show_summary=False)
        self.root.destroy()

    def show_summary(self) -> None:
        self.active = False
        self.clear()
        summary = self.last_record or (self.session.summary() if self.session else {})
        frame = tk.Frame(self.root, bg=BLUE)
        frame.pack(fill="both", expand=True, padx=28, pady=28)
        frame.columnconfigure(1, weight=1)
        title = "SESSION COMPLETE" if summary.get("completed") else "SESSION ENDED"
        tk.Label(
            frame,
            text=title,
            bg=BLUE,
            fg=WHITE,
            font=("Helvetica", 20, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 20))
        duration = float(summary.get("duration_seconds", 0))
        rows = [
            ("Name", self.name),
            ("Duration", format_time(duration)),
            ("WPM", f"{float(summary.get('wpm', 0)):.1f}"),
            ("Accuracy", f"{float(summary.get('accuracy_percent', 0)):.1f}%"),
            ("Total errors", str(summary.get("total_errors", 0))),
            ("Corrected errors", str(summary.get("corrected_errors", 0))),
            ("Remaining errors", str(summary.get("remaining_errors", 0))),
            ("Backspaces", str(summary.get("backspaces", 0))),
            (
                "Correct characters",
                f"{summary.get('correct_characters', 0)} / {summary.get('passage_characters', 0)}",
            ),
        ]
        for row, (label, value) in enumerate(rows, start=1):
            tk.Label(
                frame, text=label, bg=BLUE, fg=WHITE, font=("Helvetica", 12)
            ).grid(row=row, column=0, sticky="w", pady=4)
            tk.Label(
                frame, text=value, bg=BLUE, fg=WHITE, font=("Helvetica", 12, "bold")
            ).grid(row=row, column=1, sticky="w", pady=4)
        stats_row = len(rows) + 1
        if self.last_save_error:
            stats_text = f"Not saved: {self.last_save_error}"
        elif self.last_stats_path:
            stats_text = str(self.last_stats_path)
        else:
            stats_text = "Not saved"
        tk.Label(
            frame,
            text=f"Statistics file: {stats_text}",
            bg=BLUE,
            fg=WHITE,
            font=("Helvetica", 10),
            wraplength=820,
            justify="left",
        ).grid(row=stats_row, column=0, columnspan=2, sticky="w", pady=(16, 20))
        buttons = tk.Frame(frame, bg=BLUE)
        buttons.grid(row=stats_row + 1, column=0, columnspan=2, sticky="w")
        for text, command in (
            ("Type again", self.type_again),
            ("New user/file", self.show_start),
            ("Quit", self.root.destroy),
        ):
            tk.Button(
                buttons,
                text=text,
                command=command,
                bg=WHITE,
                fg=BLUE,
                activebackground=WHITE,
                activeforeground=BLUE,
                padx=12,
                pady=6,
            ).pack(side="left", padx=(0, 10))

    def type_again(self) -> None:
        if self.passage:
            self.start_session(self.passage)

    def update_status(self) -> None:
        if self.session is None:
            return
        self.status_var.set(
            f"{self.name}   Time {format_time(self.session.elapsed())}   "
            f"WPM {self.session.wpm():.1f}   Accuracy {self.session.accuracy:.1f}%   "
            f"Errors {self.session.total_errors}   Backspaces {self.session.backspaces}"
        )

    def refresh_status(self) -> None:
        if not self.active:
            return
        self.update_status()
        self.status_job = self.root.after(200, self.refresh_status)

    def blink_cursor(self) -> None:
        if not self.active:
            return
        self.cursor_visible = not self.cursor_visible
        self.update_typing_display()
        self.cursor_job = self.root.after(500, self.blink_cursor)

    def ensure_layout(self, columns: int) -> None:
        if self.session is None or self.layout_columns == columns:
            return
        rows: list[list[tuple[int, str]]] = []
        positions: dict[int, tuple[int, int]] = {}
        current: list[tuple[int, str]] = []
        for index, char in enumerate(self.session.passage):
            current.append((index, char))
            if char == "\n" or len(current) >= columns:
                row_index = len(rows)
                for column, (item_index, _) in enumerate(current):
                    positions[item_index] = (row_index, column)
                rows.append(current)
                current = []
        if current or not rows:
            row_index = len(rows)
            for column, (item_index, _) in enumerate(current):
                positions[item_index] = (row_index, column)
            rows.append(current)
        self.rows = rows
        self.positions = positions
        self.layout_columns = columns

    def update_typing_display(self) -> None:
        if not self.active or self.session is None or self.canvas is None or self.font is None:
            return
        self.update_status()
        width = self.canvas.winfo_width()
        height = self.canvas.winfo_height()
        if width <= 1 or height <= 1:
            return
        char_width = max(1, self.font.measure("M"))
        line_height = max(1, self.font.metrics("linespace"))
        columns = max(1, (width - 8) // char_width)
        visible_rows = max(1, (height - 8) // line_height)
        self.ensure_layout(columns)
        self.first_row = max(0, min(self.first_row, max(0, len(self.rows) - visible_rows)))
        if self.session.position < len(self.session.passage):
            cursor_row, _ = self.positions.get(self.session.position, (self.first_row, 0))
            if cursor_row < self.first_row:
                self.first_row = cursor_row
            elif cursor_row >= self.first_row + visible_rows:
                self.first_row = cursor_row - visible_rows + 1
        self.canvas.delete("all")
        for visible_index in range(visible_rows):
            row_index = self.first_row + visible_index
            if row_index >= len(self.rows):
                break
            y = 4 + visible_index * line_height
            for column, (index, expected) in enumerate(self.rows[row_index]):
                x = 4 + column * char_width
                is_cursor = index == self.session.position
                is_error = index in self.session.incorrect
                if is_error:
                    shown = display_char(self.session.typed.get(index, expected), typed=True)
                    color = RED
                else:
                    shown = display_char(expected)
                    color = WHITE
                if is_cursor and self.cursor_visible:
                    self.canvas.create_rectangle(
                        x, y, x + char_width, y + line_height, fill=WHITE, outline=WHITE
                    )
                    color = BLUE
                self.canvas.create_text(
                    x + 1, y + 1, anchor="nw", text=shown, fill=color, font=self.font
                )


def main() -> None:
    parser = argparse.ArgumentParser(description="WordPerfect-style typing trainer")
    parser.add_argument("--name", help="Start with this name")
    parser.add_argument("--passage", type=Path, help="Start with this passage file")
    parser.add_argument("--stats-dir", type=Path, default=DEFAULT_STATS_DIR)
    args = parser.parse_args()
    root = tk.Tk()
    app = TypingTrainerApp(root, args.stats_dir)
    if args.name:
        app.name_var.set(args.name)
    if args.passage:
        app.path_var.set(str(args.passage))
    root.mainloop()


if __name__ == "__main__":
    main()
