#!/usr/bin/python3 -I
"""MATE launcher and authenticated helper for Steve's Extreme SSD."""

import fcntl
import os
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

POINT = "/mnt/extreme-ssd"
UUID_LINK = Path("/dev/disk/by-uuid/14FC-C1C5")
SYS_BLOCK = Path("/sys/dev/block")
MOUNTINFO = Path("/proc/self/mountinfo")
MOUNT = r"mnt-extreme\x2dssd.mount"
AUTOMOUNT = r"mnt-extreme\x2dssd.automount"
SERVICE = "wst.service"
STATE = Path("/run/wst-extreme-ssd-removal")
PENDING = STATE / "usb-device"
MASK = Path("/run/systemd/system") / MOUNT
INSTALLED = "/usr/local/libexec/wst-remove-extreme-ssd"
TITLE = "Safely Remove Extreme SSD"


class RemovalError(Exception):
    pass


def command(*args):
    result = subprocess.run(
        args, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RemovalError(
            detail or f"{' '.join(args)} exited with {result.returncode}"
        )
    return result.stdout


def systemctl(*args):
    return command("/usr/bin/systemctl", "--no-pager", *args)


def unit(unit_name, *properties):
    args = [f"--property={name}" for name in properties]
    return dict(
        line.split("=", 1)
        for line in systemctl("show", unit_name, *args).splitlines()
        if "=" in line
    )


@dataclass(frozen=True)
class Mount:
    identity: str
    parent: str
    device: str
    root: str
    point: str
    filesystem: str


def mounts():
    # Read the mount table without looking up POINT, which could trigger autofs.
    for line in MOUNTINFO.read_text(errors="surrogateescape").splitlines():
        left, right = line.split(" - ", 1)
        yield Mount(*left.split()[:5], right.split()[0])


def present(path):
    return os.path.lexists(path)


def volume():
    attributes = UUID_LINK.stat()
    if not stat.S_ISBLK(attributes.st_mode):
        raise RemovalError("UUID 14FC-C1C5 does not identify a block device.")
    device = f"{os.major(attributes.st_rdev)}:{os.minor(attributes.st_rdev)}"
    partition = (SYS_BLOCK / device).resolve(strict=True)
    for parent in partition.parents:
        info = parent / "uevent"
        if info.is_file() and "DEVTYPE=usb_device" in info.read_text().splitlines():
            return device, parent
    raise RemovalError("Could not identify the SSD's physical USB device.")


def real_mount(device=None, usb=None):
    devices = (
        {
            entry.name
            for entry in SYS_BLOCK.iterdir()
            if entry.resolve().is_relative_to(usb)
        }
        if usb is not None
        else set()
    )
    at_point = []
    for mount in mounts():
        if mount.point == POINT:
            at_point.append(mount)
        elif mount.point.startswith(POINT + "/") or mount.device in devices:
            raise RemovalError(
                f"Another filesystem or SSD mount is present at {mount.point}. "
                "Unmount it cleanly before trying again."
            )
    placeholders = [m for m in at_point if m.filesystem == "autofs"]
    real = [m for m in at_point if m.filesystem != "autofs"]
    if len(placeholders) > 1 or len(real) > 1:
        raise RemovalError(f"Unexpected stacked mounts at {POINT}.")
    if real and (
        real[0].filesystem != "exfat"
        or real[0].device != device
        or real[0].root != "/"
        or (placeholders and real[0].parent != placeholders[0].identity)
    ):
        raise RemovalError(f"Unexpected filesystem at {POINT}.")
    return bool(real)


def require_stopped():
    state = unit(SERVICE, "ActiveState", "MainPID", "Result")
    if state["MainPID"] != "0" or state["ActiveState"] not in ("inactive", "failed"):
        systemctl("stop", SERVICE)
        state = unit(SERVICE, "ActiveState", "MainPID", "Result")
        if state != {"ActiveState": "inactive", "MainPID": "0", "Result": "success"}:
            raise RemovalError(f"WST did not stop cleanly: {state}.")


def prepare():
    device, usb = volume()
    real_mount(device, usb)
    if present(PENDING):
        if PENDING.readlink() != usb:
            raise RemovalError("A removal is pending for a different USB connection.")
    elif present(MASK) or unit(MOUNT, "LoadState")["LoadState"] != "loaded":
        raise RemovalError(
            "The SSD mount already has an administrator override or is unavailable."
        )

    require_stopped()
    if not present(PENDING):
        PENDING.symlink_to(usb)
    # Block new mount jobs without stopping the autofs unit. In systemd 249,
    # stopping that unit can detach the entire mount stack.
    if not present(MASK):
        systemctl("mask", "--runtime", MOUNT)
    elif not MASK.is_symlink() or MASK.readlink() != Path("/dev/null"):
        raise RemovalError("The runtime mount override is unexpected.")
    state = unit(MOUNT, "LoadState", "Job")
    if state["LoadState"] != "masked" or state["Job"]:
        raise RemovalError("The mount is not blocked or has a pending job. Try again.")

    if real_mount(device, usb):
        try:
            command(
                "/usr/bin/umount", "--no-canonicalize", "--internal-only", "--", POINT
            )
        except RemovalError as error:
            raise RemovalError(
                f"{error}\nClose photo apps, file managers, sync tools and shells "
                "using the SSD, then retry."
            ) from error

    if real_mount(device, usb):
        raise RemovalError("The exFAT filesystem is still mounted.")
    if volume() != (device, usb):
        raise RemovalError("The USB connection changed during removal.")
    if unit(SERVICE, "MainPID")["MainPID"] != "0":
        raise RemovalError("WST is still running.")
    if unit(MOUNT, "LoadState", "Job") != {"LoadState": "masked", "Job": ""}:
        raise RemovalError("The mount block changed during removal.")
    return "The SSD is unmounted and automatic mounting is suspended. You can now disconnect it."


def rearm():
    if not present(PENDING):
        raise RemovalError("There is no pending SSD removal.")
    if present(PENDING.readlink()) or present(UUID_LINK):
        raise RemovalError(
            "Disconnect the Extreme SSD before rearming automatic mounting."
        )
    real_mount()

    if present(MASK):
        if not MASK.is_symlink() or MASK.readlink() != Path("/dev/null"):
            raise RemovalError("The runtime mount override is unexpected.")
        systemctl("unmask", "--runtime", MOUNT)
    if present(MASK) or unit(MOUNT, "LoadState")["LoadState"] != "loaded":
        raise RemovalError(
            "The SSD mount unit is unavailable after removing the runtime mask."
        )
    systemctl("start", AUTOMOUNT)
    if unit(AUTOMOUNT, "ActiveState")["ActiveState"] != "active":
        raise RemovalError("The automount unit did not become active.")
    PENDING.unlink()
    return "Automatic mounting is ready for the next connection. Start WST separately when needed."


def status():
    rows = [m.filesystem for m in mounts() if m.point == POINT]
    mount_state = ", ".join(rows) or "unmounted"
    automount = unit(AUTOMOUNT, "ActiveState")["ActiveState"]
    if unit(MOUNT, "LoadState")["LoadState"] == "masked":
        automount = f"suspended (mount blocked; trigger {automount})"
    wst = unit(SERVICE, "ActiveState")["ActiveState"]
    return (
        f"Mount at {POINT}: {mount_state}.\n"
        f"Automatic mounting: {automount}.\n"
        f"WST: {wst}."
    )


def describe_status():
    try:
        return status()
    except (RemovalError, OSError, KeyError, ValueError) as error:
        return f"Could not verify the resulting mount state: {error}"


def privileged(action):
    if os.geteuid() != 0:
        raise RemovalError("Authentication as an administrator is required.")
    STATE.mkdir(mode=0o755, exist_ok=True)
    with os.fdopen(
        os.open(STATE / "lock", os.O_CREAT | os.O_WRONLY, 0o600), "w"
    ) as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RemovalError(
                "Another SSD removal or rearm is in progress."
            ) from error
        return action()


def dialog(kind, message, ok=None, cancel=None):
    args = [
        "/usr/bin/zenity",
        f"--{kind}",
        "--no-markup",
        "--title",
        TITLE,
        "--text",
        message,
    ]
    if ok is not None:
        args += ["--ok-label", ok, "--cancel-label", cancel]
    return subprocess.run(args, check=False).returncode == 0


def authenticate(action):
    result = subprocess.run(
        ["/usr/bin/pkexec", INSTALLED, action],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode == 126:
        dialog("info", f"Authentication cancelled.\n\n{describe_status()}")
    elif result.returncode:
        detail = result.stderr.strip() or "Administrator authorization failed."
        dialog("error", f"{detail}\n\n{describe_status()}")
    else:
        return result.stdout.strip()
    return None


def graphical():
    if present(PENDING) and not present(UUID_LINK):
        prompt = "Rearm automatic mounting for the next SSD connection?"
    else:
        if not dialog(
            "question",
            "Running WST will be stopped. Close photography applications, file managers, "
            "sync tools and shells using the SSD. Keep the drive connected until the "
            "launcher confirms it is safe to unplug.",
            "Prepare to disconnect",
            "Cancel",
        ):
            dialog("info", f"Removal cancelled.\n\n{describe_status()}")
            return
        message = authenticate("prepare")
        if message is None:
            return
        prompt = f"{message}\n\nDisconnect the SSD before rearming automatic mounting."
    if dialog(
        "question",
        prompt,
        "Rearm automount",
        "Leave suspended",
    ):
        message = authenticate("rearm")
        if message:
            dialog("info", message)
    else:
        dialog(
            "info",
            f"Automatic mounting can be rearmed from this launcher.\n\n{describe_status()}",
        )


def main():
    try:
        if sys.argv[1:] == ["prepare"]:
            print(privileged(prepare))
        elif sys.argv[1:] == ["rearm"]:
            print(privileged(rearm))
        elif len(sys.argv) == 1 and os.geteuid() != 0:
            graphical()
        else:
            raise RemovalError("Use the desktop launcher to prepare removal or rearm.")
    except (RemovalError, OSError, KeyError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
