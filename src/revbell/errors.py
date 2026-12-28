class InvalidChange(ValueError):
    """A change Revbell cannot apply, raised on the line that proposes it.

    Left alone, it stops the handler, and none of its changes are kept. Catch it to go on without
    that change.
    """


class InvalidParams(ValueError):
    """Settings that do not fit what the script declares. The handler does not run."""

    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems
