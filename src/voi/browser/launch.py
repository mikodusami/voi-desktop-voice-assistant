"""Puts two pipes where Chrome expects them, and then becomes Chrome.

Chrome reads orders from file number 3 and writes answers to number 4. Those numbers
cannot be chosen when a program is started from Python with threads around, so this
small program is started first. It is run as a file, with nothing of Voi loaded.
"""

import os
import sys


def main(words: list[str]) -> None:
    """Take two file numbers and a command, renumber, and run the command."""
    given = int(words[0]), int(words[1])
    # Copies above 4 first, in case one of them already is 3 or 4. Copies made here are
    # closed by themselves when Chrome starts.
    spare = [os.dup(one) for one in given]
    while min(spare) <= 4:
        spare = [os.dup(one) for one in spare]
    orders, answers = spare
    os.dup2(orders, 3)
    os.dup2(answers, 4)
    for number in (3, 4):
        os.set_inheritable(number, True)
    # The originals were handed down to this program on purpose. Chrome needs only the
    # two at 3 and 4.
    for one in given:
        if one not in (3, 4):
            os.close(one)
    os.execv(words[2], words[2:])  # noqa: S606 (no shell, and that is the point)


if __name__ == "__main__":
    main(sys.argv[1:])
