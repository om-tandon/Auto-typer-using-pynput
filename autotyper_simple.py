"""
Simple auto typer.

Setup:   pip install pynput

Usage:
  1. Run the script and paste your text into the terminal.
  2. Type END on its own line and press Enter.
  3. Click into the place where you want the text typed.
  4. Press HOME to start typing, END to stop.
  5. When it finishes (or you stop it), the terminal asks for the next text.
     Paste it and type END, or just type END to reuse the previous text.
     Press F10 (or Ctrl+C in the terminal) to quit.
"""

import os
import random
import threading
import time

from pynput import keyboard

# ---------------- Settings ----------------
START_KEY = keyboard.Key.home
STOP_KEY = keyboard.Key.end
QUIT_KEY = keyboard.Key.f10

START_DELAY = 0.3     # seconds to wait after pressing the start key
TYPE_DELAY = 0.0      # seconds between characters (0 = as fast as possible)
JITTER = 0.0          # random extra delay per character (0 = none)
NEWLINE_DELAY = 0.02  # pause after each Enter so the IDE can auto-indent
TAB_SIZE = 4          # width of a tab character in your pasted text
# ------------------------------------------

controller = keyboard.Controller()
stop_flag = threading.Event()
is_typing = threading.Event()
ready = threading.Event()      # text is loaded, so the start key works
finished = threading.Event()   # a typing run has ended (done or stopped)
text = ""


def read_pasted_text():
    print("Paste your text below, then type END on its own line and press Enter.")
    if text:
        print("(Just type END to reuse the previous text.)")
    print()
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "END":
            break
        lines.append(line)
    return "\n".join(lines).rstrip().lstrip("\n")


def pause():
    delay = TYPE_DELAY + (random.uniform(0, JITTER) if JITTER else 0)
    if delay > 0:
        time.sleep(delay)


def interrupted():
    if stop_flag.is_set():
        print("Stopped.")
        return True
    return False


def indent_width(line):
    """Width of a line's leading whitespace, in columns."""
    body = line.lstrip(" \t")
    return len(line[: len(line) - len(body)].expandtabs(TAB_SIZE))


def detect_indent_unit(lines):
    """Guess how many columns make up one indent level in the pasted text."""
    unit = None
    prev = None
    for line in lines:
        if not line.strip():
            continue
        if prev is not None and prev.rstrip().endswith(":"):
            step = indent_width(line) - indent_width(prev)
            if step > 0:
                unit = step if unit is None else min(unit, step)
        prev = line
    return unit or TAB_SIZE


def new_line():
    """Press Enter, then select whatever indentation the IDE auto-added."""
    controller.tap(keyboard.Key.enter)
    time.sleep(NEWLINE_DELAY)  # let the IDE finish auto-indenting
    with controller.pressed(keyboard.Key.shift):
        controller.tap(keyboard.Key.home)


def indent(levels):
    """Wipe the selected auto-indent, then press Tab once per indent level.
    The IDE inserts its own indentation (tabs or spaces, whatever it's set to)."""
    controller.type(" ")                     # replaces the selected auto-indent
    controller.tap(keyboard.Key.backspace)   # remove that space again
    for _ in range(levels):
        controller.tap(keyboard.Key.tab)
        pause()


def type_text():
    try:
        print(f"Typing in {START_DELAY} second(s)...")
        time.sleep(START_DELAY)

        lines = text.split("\n")
        unit = detect_indent_unit(lines)

        for i, line in enumerate(lines):
            body = line.lstrip(" \t")

            if i > 0:
                if interrupted():
                    return
                new_line()
                levels = indent_width(line) // unit
                if body and levels:
                    indent(levels)

            for char in body:
                if interrupted():
                    return
                controller.type(char)
                pause()

        print("Done.")
    finally:
        is_typing.clear()
        finished.set()


def start():
    if not ready.is_set() or is_typing.is_set():
        return  # no text loaded yet, or already typing
    is_typing.set()
    stop_flag.clear()
    # Run in a thread so the key listener stays responsive
    threading.Thread(target=type_text, daemon=True).start()


def on_press(key):
    if key == START_KEY:
        start()
    elif key == STOP_KEY:
        stop_flag.set()
    elif key == QUIT_KEY:
        print("\nBye.")
        os._exit(0)  # exits even while the terminal is waiting for input


if __name__ == "__main__":
    listener = keyboard.Listener(on_press=on_press)
    listener.start()

    try:
        while True:
            new_text = read_pasted_text()
            if new_text:
                text = new_text
            elif not text:
                print("Nothing was pasted.\n")
                continue

            finished.clear()
            ready.set()
            print(f"\nLoaded {len(text)} characters.")
            print("Click where you want it typed, then press HOME. (END stops, F10 quits.)\n")

            # Wait until this run ends; short timeout keeps Ctrl+C working on Windows
            while not finished.wait(0.2):
                pass
            ready.clear()
            print()
    except KeyboardInterrupt:
        print("\nBye.")
