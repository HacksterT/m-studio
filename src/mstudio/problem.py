"""What is wrong with a file, and where."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Problem:
    line: int
    message: str


class StudioError(Exception):
    """Something is wrong, said in words to be shown as they are."""


class ParseError(Exception):
    """A file could not be read. Carries every problem found, not only the first."""

    def __init__(self, problems: list[Problem]):
        self.problems = problems
        super().__init__("; ".join(f"line {p.line}: {p.message}" for p in problems))
