"""Puts two pipes where Chrome expects them, and then becomes Chrome.

Chrome reads orders from file number 3 and writes answers to number 4. Those numbers
cannot be chosen when a program is started from Python with threads around, so this
small program is started first. It is run as a file, with nothing of Voi loaded.
"""

import os
import sys


def main(words: list[str]) -> None:
    """Take two file numbers and a command, renumber, and run the command."""
    orders, answers = int(words[0]), int(words[1])
    # Out of the way first, in case one of them already is 3 or 4.
    orders, answers = (os.dup(os.dup(os.dup(one))) for one in (orders, answers))
    os.dup2(orders, 3)
    os.dup2(answers, 4)
    for number in (3, 4):
        os.set_inheritable(number, True)
    os.execv(words[2], words[2:])  # noqa: S606 (no shell, and that is the point)


if __name__ == "__main__":
    main(sys.argv[1:])
