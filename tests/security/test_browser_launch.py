"""The little program that hands Chrome its two pipes (R13.2, R18.1)."""

import json
import os
import subprocess
import sys

from voi.browser import launch

_CHROME = (
    "import json, os;"
    " print(json.dumps(sorted(int(n) for n in os.listdir('/dev/fd'))));"
    " os.write(4, os.read(3, 5))"
)
"""Plays Chrome: lists its open file numbers and answers through the pipes."""


def test_chrome_gets_its_pipes_and_nothing_else() -> None:
    """Orders at 3, answers at 4, and none of the numbers it was given on the way."""
    orders, answers = os.pipe(), os.pipe()
    given = (orders[0], answers[1])
    os.write(orders[1], b"hello")
    try:
        done = subprocess.run(  # noqa: S603 (fixed test program)
            [
                *(sys.executable, "-I", launch.__file__, *map(str, given)),
                *(sys.executable, "-I", "-c", _CHROME),
            ],
            pass_fds=given,
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        assert os.read(answers[0], 5) == b"hello"
    finally:
        for number in (*orders, *answers):
            os.close(number)
    # The usual three, the two pipes, and the folder that was listed.
    assert json.loads(done.stdout) == [0, 1, 2, 3, 4, 5]
