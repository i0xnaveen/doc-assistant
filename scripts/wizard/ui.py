"""Small terminal helpers for the setup wizard: numbered menus, text and hidden (secret) prompts."""
import getpass
import sys


def _c(text: str, code: str) -> str:
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def bold(t: str) -> str: return _c(t, "1")
def green(t: str) -> str: return _c(t, "32")
def yellow(t: str) -> str: return _c(t, "33")
def red(t: str) -> str: return _c(t, "31")
def cyan(t: str) -> str: return _c(t, "36")


def header(title: str) -> None:
    print(f"\n{bold(cyan('== ' + title + ' =='))}\n")


def info(msg: str) -> None: print(f"  {cyan('->')} {msg}")
def ok(msg: str) -> None: print(f"  {green('OK')} {msg}")
def warn(msg: str) -> None: print(f"  {yellow('!')} {msg}")
def fail(msg: str) -> None: print(f"  {red('X')} {msg}")


def _arrow_menu(prompt: str, options: list[str], default: int) -> int:
    """Up/Down (or k/j) to move, Enter to confirm, a number key jumps to that option."""
    import os
    import termios
    import tty

    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    sel, typed = default, ""

    def draw(first: bool) -> None:
        if not first:
            sys.stdout.write(f"\x1b[{len(options)}A")
        for i, opt in enumerate(options):
            line = f"{i + 1}. {opt}"
            sys.stdout.write("\x1b[2K\r" + (f"  {green('>')} {bold(cyan(line))}" if i == sel else f"    {line}") + "\n")
        sys.stdout.flush()

    print(f"{bold(prompt)}  (up/down to move, Enter to confirm)")
    sys.stdout.write("\x1b[?25l")  # hide the cursor while the menu is shown
    try:
        tty.setcbreak(fd)
        draw(True)
        while True:
            ch = os.read(fd, 1)
            if ch in (b"\r", b"\n"):
                break
            if ch == b"\x03":
                raise KeyboardInterrupt
            if ch == b"\x1b":
                seq = os.read(fd, 2)
                ch = {b"[A": b"k", b"[B": b"j"}.get(seq, b"")
            if ch == b"k":
                sel, typed = (sel - 1) % len(options), ""
            elif ch == b"j":
                sel, typed = (sel + 1) % len(options), ""
            elif ch.isdigit():
                typed += ch.decode()
                if typed.isdigit() and 1 <= int(typed) <= len(options):
                    sel = int(typed) - 1
                else:
                    typed = ch.decode() if 1 <= int(ch) <= len(options) else ""
                    if typed:
                        sel = int(typed) - 1
            draw(False)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        sys.stdout.write("\x1b[?25h")
    sys.stdout.write(f"\x1b[{len(options)}A\x1b[J{prompt}: {green(options[sel])}\n")  # collapse to the choice
    sys.stdout.flush()
    return sel


def choose(prompt: str, options: list[str], default: int = 0) -> int:
    """Pick one option, returns its 0-based index. Arrow keys in a terminal; numbered list otherwise."""
    try:
        if sys.stdin.isatty() and sys.stdout.isatty():
            return _arrow_menu(prompt, options, default)
    except ImportError:  # no termios (Windows): use the numbered list
        pass
    for i, opt in enumerate(options, 1):
        print(f"  {green('*') if i - 1 == default else ' '} {i}. {opt}")
    while True:
        raw = input(f"\n{prompt} [{default + 1}]: ").strip()
        if not raw:
            return default
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return int(raw) - 1
        print(f"  Please enter a number from 1 to {len(options)}.")


def ask(prompt: str, default: str = "", required: bool = False) -> str:
    suffix = f" [{default}]" if default else ""
    while True:
        value = input(f"{prompt}{suffix}: ").strip()
        if value:
            return value
        if default or not required:
            return default
        print("  This is required.")


def ask_secret(prompt: str, have_saved: bool = False) -> str | None:
    """Hidden input (nothing is echoed). Returns None to keep an already-saved key."""
    hint = " (Enter keeps the saved key)" if have_saved else ""
    while True:
        value = getpass.getpass(f"{prompt}{hint}: ").strip()
        if value:
            return value
        if have_saved:
            return None
        print("  The key cannot be empty.")


def confirm(prompt: str, default: bool = True) -> bool:
    suffix = "[Y/n]" if default else "[y/N]"
    while True:
        raw = input(f"{prompt} {suffix}: ").strip().lower()
        if not raw:
            return default
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print("  Please answer y or n.")
