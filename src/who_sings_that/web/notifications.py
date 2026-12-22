"""Optional local notify publisher. Only the sender thread waits for the CLI."""

import logging
import os
import subprocess
from queue import Full, Queue, ShutDown
from threading import Thread

from who_sings_that.application.projections import MembershipSynchronization

CLI = "/usr/local/bin/notify"
LOGGER = logging.getLogger(__name__)


class Publisher:
    def __init__(self) -> None:
        self._pending: Queue[tuple[str, str, str | None, str]] = Queue(maxsize=32)
        self._enabled = False
        try:
            if os.access(CLI, os.X_OK):
                Thread(target=self._drain, daemon=True, name="wst-notify").start()
                self._enabled = True
        except Exception:  # noqa: BLE001 - optional notification failure boundary
            LOGGER.warning("Could not start notification sender")

    def close(self) -> None:
        self._pending.shutdown(immediate=True)

    def submit(
        self, transition: MembershipSynchronization, *, created: bool, peer: str | None
    ) -> None:
        if not self._enabled:
            return
        before = transition.prior_public
        after = transition.update.public
        if after is None:
            return
        game_id = after.game_session_id
        if created:
            host = next(p for p in after.participants if p.is_songmaster)
            job = (
                "game_created",
                str(game_id),
                peer,
                f"New game created by {host.display_name}.",
            )
        else:
            # Membership is append-only, including players who disconnected or
            # switched names. A rebind cannot increase the roster in this FIFO step.
            if before is None or len(after.participants) <= len(before.participants):
                return
            participant_id = transition.recipient.recipient.public_participant_id
            player = next(
                p
                for p in after.participants
                if p.public_participant_id == participant_id
            )
            # Recovery may have promoted the new arrival during this transition.
            host = next(p for p in before.participants if p.is_songmaster)
            job = (
                "player_joined",
                f"{game_id}:{player.public_participant_id}",
                peer,
                f"{player.display_name} joined {host.display_name}'s game.",
            )
        try:
            self._pending.put_nowait(job)
        except Full, ShutDown:
            LOGGER.warning("Notification dropped event=%s", job[0])

    def _drain(self) -> None:
        while True:
            try:
                event, key, peer, message = self._pending.get()
            except ShutDown:
                return
            try:
                args = [
                    CLI,
                    "--source",
                    "wst",
                    "--event",
                    event,
                    "--key",
                    key,
                    "--stdin",
                    "--quiet",
                ]
                if peer:
                    args.extend(["--peer-ip", peer])
                subprocess.run(
                    args,
                    input=message.encode(),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=2,
                    check=True,
                )
            except Exception:  # noqa: BLE001 - optional notification failure boundary
                LOGGER.warning("Notification unconfirmed event=%s", event)
            finally:
                self._pending.task_done()
