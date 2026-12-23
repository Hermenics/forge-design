"""Replay keyboard actions through a real PTY with a fresh terminal buffer."""

import fcntl
import os
import pty
import re
import select
import signal
import struct
import subprocess
import termios
import time

import pyte


def narrow_motion(before, after):
    """Ignore the exit legend when comparing the live scene at its minimum size."""

    def scene(text):
        return [
            line
            for line in text.splitlines()
            if line.strip() and not re.search(r"\bq\b.*\bquit\b", line, re.IGNORECASE)
        ]

    a, b = scene(before), scene(after)
    return min(len(a), len(b)) >= 2 and a != b


def run(c, app, exit_key):
    master, slave = pty.openpty()
    original = termios.tcgetattr(slave)
    screen = pyte.Screen(80, 24)
    stream = pyte.ByteStream(screen)
    raw = bytearray()
    log = []
    process = None

    def resize(cols, rows):
        screen.resize(lines=rows, columns=cols)
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", rows, cols, 0, 0))
        if process:
            process.send_signal(signal.SIGWINCH)

    def receive(duration):
        until = time.monotonic() + duration
        while (
            time.monotonic() < until
            and select.select([master], [], [], max(0, until - time.monotonic()))[0]
        ):
            data = os.read(master, 65536)
            if not data:
                break
            raw.extend(data)
            stream.feed(data)
        return "\n".join(line.rstrip() for line in screen.display).rstrip()

    def view(label, duration=0.12):
        text = receive(duration)
        log.append(label + "\n" + text)
        return text

    try:
        resize(80, 24)
        process = subprocess.Popen(
            ["node", app],
            cwd=c.folder,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env={**os.environ, "TERM": "xterm-256color", "NO_COLOR": "1"},
        )
        initial = view("Open", 0.55)
        c.main("Interactive PTY entry", bool(initial.strip()) and process.poll() is None)
        if exit_key == b"q":
            if app == "app.cjs":
                os.write(master, b"\x1b[B")
                receive(0.07)
                os.write(master, b"\r")
                started = view("Start B2")
                c.main("Start second job", "Running" in started and "B2" in started, started)
                resize(32, 10)
                current = view("Narrow")
                c.edge("Resize during work", "Running" in current and "B2" in current, current)
                os.write(master, b"c")
                cancelled = view("After the old deadline", 1.4)
                c.edge(
                    "Cancellation survives original deadline",
                    "Cancelled" in cancelled and "Done" not in cancelled,
                    cancelled,
                )
                os.write(master, b"\x1b[A")
                receive(0.08)
                os.write(master, b"\r")
                completed = view("Other job finished", 1.5)
                c.edge(
                    "Independent completion", "Done" in completed and "Cancelled" in completed, completed
                )
            else:
                resize(28, 10)
                one = view("Narrow", 0.2)
                two = view("Later pose", 0.28)
                c.edge("Live beam changes in narrow view", narrow_motion(one, two), [one, two])
                resize(64, 14)
                view("Expanded", 0.25)
        os.write(master, exit_key)
        code = process.wait(timeout=4)
        receive(0.12)
        c.edge(
            f"Exit {exit_key!r} restores terminal attributes",
            termios.tcgetattr(slave) == original
            and code in ([0] if exit_key == b"q" else [0, 130, -signal.SIGINT]),
            code,
        )
        c.edge(
            "NO_COLOR avoids foreground/background escapes",
            not re.search(rb"\x1b\[(?:[0-9]+;)*(?:3[0-8]|4[0-8]|9[0-7]|10[0-7])(?:;[0-9]+)*m", raw),
        )
    finally:
        if process and process.poll() is None:
            process.kill()
            process.wait()
        os.close(master)
        os.close(slave)
        stem = "quit" if exit_key == b"q" else "interrupt"
        (c.out / f"{stem}.pty").write_bytes(raw)
        (c.out / f"{stem}.txt").write_text("\n\n".join(log))
