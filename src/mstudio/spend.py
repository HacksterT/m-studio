"""The spending record, and the check that every paid request passes before it is sent.

spend.jsonl is only ever added to. A request is written as `sent` with its estimate before it
goes, and as `settled` with its real cost after. One that never settles keeps counting at its
estimate, because the money may have moved.
"""

import fcntl
import json
import math
import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import IO

from mstudio.approvals import Scope, require_approval
from mstudio.problem import StudioError

FILE = "spend.jsonl"
CENT = 0.01


class OverLimit(StudioError):
    """The request would pass the approved limit. Nothing was sent."""


@dataclass(frozen=True)
class Entry:
    id: str
    what: str  # said to a person: "clip E01-S02 take 1"
    estimate_usd: float
    request_id: str | None = None
    status: str = "sent"
    cost_usd: float | None = None  # None until settled, or if the service never said

    @property
    def settled(self) -> bool:
        return self.status != "sent"

    @property
    def counts_usd(self) -> float:
        return self.estimate_usd if self.cost_usd is None else self.cost_usd


@dataclass(frozen=True)
class Budget:
    """One approved limit and everything spent against it."""

    scope: Scope

    @property
    def path(self) -> Path:
        return self.scope.folder / FILE

    def entries(self) -> list[Entry]:
        if not self.path.is_file():
            return []
        with self.path.open(encoding="utf-8") as file:
            fcntl.flock(file, fcntl.LOCK_SH)
            return self._replay(file)

    def spent(self) -> float:
        return sum(e.counts_usd for e in self.entries())

    def reserve(self, what: str, estimate_usd: float) -> str:
        """Allow one paid request and record it as sent, or refuse. Returns its id.

        The check and the record share one lock, so shots rendering side by side cannot each
        see room for themselves and pass the limit together.
        """
        if not _is_cost(estimate_usd):
            raise StudioError(f"{what} has no usable estimate, so it was not sent")
        with self._locked() as file:
            approval = require_approval(self.scope)
            spent = sum(e.counts_usd for e in self._replay(file))
            if spent + estimate_usd > approval.limit_usd + 1e-9:
                raise OverLimit(
                    f"{what} would pass the limit of {self.scope.name}, so it was not sent:"
                    f" {dollars(spent)} spent, {dollars(estimate_usd)} for this,"
                    f" {dollars(approval.limit_usd)} approved"
                )
            entry = uuid.uuid4().hex[:12]
            self._add(file, event="sent", id=entry, what=what, estimate_usd=estimate_usd)
            return entry

    def accept(self, entry: str, request_id: str) -> None:
        """Note the service's id for a request that finishes later."""
        with self._locked() as file:
            self._add(file, event="accepted", id=entry, request_id=request_id)

    def settle(self, entry: str, status: str, cost_usd: float | None) -> None:
        """Record how a request ended. The first ending stands.

        A cost the service did not give stays unknown, and counts at the estimate.
        """
        with self._locked() as file:
            known = {e.id: e for e in self._replay(file)}
            if entry not in known:
                raise StudioError(f"{entry} is not in {self.path}")
            if not known[entry].settled:
                cost = cost_usd if _is_cost(cost_usd) else None
                self._add(file, event="settled", id=entry, status=status, cost_usd=cost)

    def for_request(self, request_id: str) -> Entry:
        for entry in self.entries():
            if entry.request_id == request_id:
                return entry
        raise StudioError(f"request {request_id} is not in {self.path}")

    @contextmanager
    def _locked(self) -> Iterator[IO[str]]:
        with self.path.open("a+", encoding="utf-8") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            yield file

    def _add(self, file: IO[str], **record: object) -> None:
        at = datetime.now().astimezone().isoformat(timespec="seconds")
        file.write(json.dumps({"at": at, **record}, ensure_ascii=False) + "\n")
        file.flush()
        os.fsync(file.fileno())

    def _replay(self, file: IO[str]) -> list[Entry]:
        file.seek(0)
        entries: dict[str, Entry] = {}
        for n, line in enumerate(file, start=1):
            try:
                record = json.loads(line)
                event, key = record["event"], record["id"]
                if event == "sent":
                    if key in entries or not _is_cost(record["estimate_usd"]):
                        raise ValueError
                    entries[key] = Entry(key, record["what"], record["estimate_usd"])
                elif event == "accepted":
                    entries[key] = replace(entries[key], request_id=record["request_id"])
                elif event == "settled":
                    cost = record["cost_usd"]
                    if cost is not None and not _is_cost(cost):
                        raise ValueError
                    entries[key] = replace(entries[key], status=record["status"], cost_usd=cost)
                else:
                    raise ValueError
            except (KeyError, TypeError, ValueError):
                # Skipping it could hide a charge, so nothing is spent until it is mended.
                raise StudioError(f"{self.path}:{n}: cannot be read. Mend it first") from None
        return list(entries.values())


def dollars(amount: float) -> str:
    """$9.80, or $0.0004 for the voiceover lines that cost less than a cent."""
    return f"${amount:.4f}" if 0 < amount < CENT else f"${amount:.2f}"


def _is_cost(value: object) -> bool:
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
        and value >= 0
    )
