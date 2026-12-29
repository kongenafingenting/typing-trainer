# typing-trainer

A small WordPerfect-style typing practice app for macOS. It uses a blue background, white text, a blinking block cursor, and red incorrect characters. It requires Python 3.10 or newer and only uses the Python standard library.

## Run on your Mac

1. Install Python 3 from [python.org](https://www.python.org/downloads/macos/) if you do not already have it. Python.org installations include Tkinter.
2. Save the project files in a folder on your Mac.
3. Create a UTF-8 text file containing the passage you want to type, or use the included `sample_passage.txt`.
4. Open Terminal in the project folder and run:

   ```bash
   python3 typing_trainer.py
   ```

5. Enter your name, choose your passage file, and select **Start typing**.

You can also start with a name and passage directly:

```bash
python3 typing_trainer.py --name Henrik --passage sample_passage.txt
```

If your Python installation does not include Tkinter, install it with Homebrew:

```bash
brew install python-tk
```

## Controls

- Type the displayed character exactly, including upper and lower case. The timer starts with your first character.
- An incorrect character appears in red and the cursor moves forward. Keep typing to carry on, or press Backspace to correct it.
- Press Enter for a new line and Tab for a tab character.
- Press Esc to finish the current session early and save the partial results.
- The session summary appears when the passage is complete or when you press Esc.

## Statistics

Each session is appended to a JSON Lines file in `~/typing-trainer-stats`. The file name is based on your name, such as `henrik.jsonl`, so different household members have separate statistics files. Each record includes the duration, WPM, accuracy, total errors, corrected errors, remaining errors, backspaces, and an error log.

WPM is calculated as correct characters divided by five, divided by elapsed minutes. Accuracy is correct character key presses divided by all character key presses. Total errors includes mistakes that were later corrected.

Use `--stats-dir` to choose a different statistics folder:

```bash
python3 typing_trainer.py --stats-dir ~/Documents/typing-stats
```

## Tests

Run the standard-library test suite from the project folder:

```bash
python3 -m unittest discover -s tests -v
```
