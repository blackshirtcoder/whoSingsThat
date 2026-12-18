"""Exercise the launcher against a simulated systemd and Linux mount table."""

from types import SimpleNamespace

import pytest

from tools import remove_extreme_ssd as remove


@pytest.fixture
def ssd(tmp_path, monkeypatch):
    usb = tmp_path / "usb-device"
    usb.mkdir()
    block = tmp_path / "block"
    block.mkdir()
    (block / "8:17").symlink_to(usb / "partition")
    link = tmp_path / "uuid"
    link.touch()
    pending = tmp_path / "pending"
    mask = tmp_path / "mask"
    table = tmp_path / "mountinfo"
    placeholder = f"21 1 0:50 / {remove.POINT} rw - autofs systemd-1 rw\n"
    exfat = f"22 21 8:17 / {remove.POINT} rw - exfat /dev/sdb1 rw\n"
    table.write_text(placeholder + exfat)
    machine = SimpleNamespace(
        calls=[],
        service="active",
        result="success",
        automount="active",
        job="",
        table=table,
        placeholder=placeholder,
        exfat=exfat,
        usb=usb,
        uuid=link,
        pending=pending,
        mask=mask,
        busy=False,
        unmount_leaves_exfat=False,
        fail_arm=False,
    )
    monkeypatch.setattr(remove, "SYS_BLOCK", block)
    monkeypatch.setattr(remove, "MOUNTINFO", table)
    monkeypatch.setattr(remove, "UUID_LINK", link)
    monkeypatch.setattr(remove, "PENDING", pending)
    monkeypatch.setattr(remove, "MASK", mask)

    def volume():
        assert link.exists()
        return "8:17", usb

    def unit(name, *properties):
        values = {
            remove.SERVICE: {
                "ActiveState": machine.service,
                "MainPID": "42" if machine.service == "active" else "0",
                "Result": machine.result,
            },
            remove.MOUNT: {
                "LoadState": "masked" if mask.is_symlink() else "loaded",
                "Job": machine.job,
            },
            remove.AUTOMOUNT: {"ActiveState": machine.automount},
        }[name]
        return {key: values[key] for key in properties}

    def systemctl(*args):
        machine.calls.append(args)
        if args == ("stop", remove.SERVICE):
            machine.service = "inactive" if machine.result == "success" else "failed"
        elif args == ("mask", "--runtime", remove.MOUNT):
            mask.symlink_to("/dev/null")
        elif args == ("unmask", "--runtime", remove.MOUNT):
            mask.unlink()
        elif args == ("start", remove.AUTOMOUNT):
            if machine.fail_arm:
                raise remove.RemovalError("could not start trigger")
            machine.automount = "active"
        else:
            pytest.fail(f"Unexpected systemctl operation: {args}")

    def umount(*args):
        machine.calls.append(args)
        assert args == (
            "/usr/bin/umount",
            "--no-canonicalize",
            "--internal-only",
            "--",
            remove.POINT,
        )
        assert machine.service == "inactive"
        assert mask.is_symlink()
        if machine.busy:
            raise remove.RemovalError("target is busy")
        if not machine.unmount_leaves_exfat:
            table.write_text(placeholder)

    monkeypatch.setattr(remove, "volume", volume)
    monkeypatch.setattr(remove, "unit", unit)
    monkeypatch.setattr(remove, "systemctl", systemctl)
    monkeypatch.setattr(remove, "command", umount)
    return machine


def test_clean_removal_and_rearm(ssd):
    assert "now disconnect" in remove.prepare()
    assert ssd.calls == [
        ("stop", remove.SERVICE),
        ("mask", "--runtime", remove.MOUNT),
        ("/usr/bin/umount", "--no-canonicalize", "--internal-only", "--", remove.POINT),
    ]
    assert ssd.table.read_text() == ssd.placeholder
    assert "suspended" in remove.status()

    ssd.uuid.unlink()
    ssd.usb.rmdir()
    ssd.automount = "failed"
    assert "next connection" in remove.rearm()
    assert ssd.calls[-2:] == [
        ("unmask", "--runtime", remove.MOUNT),
        ("start", remove.AUTOMOUNT),
    ]
    assert not ssd.pending.is_symlink()
    assert not ssd.mask.is_symlink()
    assert ssd.service == "inactive"


def test_busy_drive_keeps_mount_blocked_and_can_retry(ssd):
    ssd.busy = True
    with pytest.raises(remove.RemovalError, match="target is busy"):
        remove.prepare()
    assert ssd.exfat in ssd.table.read_text()
    assert ssd.mask.is_symlink() and ssd.pending.is_symlink()
    assert "exfat" in remove.status() and "suspended" in remove.status()
    ssd.busy = False
    assert "now disconnect" in remove.prepare()


def test_unsuccessful_wst_stop_prevents_mask_and_unmount(ssd):
    ssd.result = "timeout"
    with pytest.raises(remove.RemovalError, match="WST did not stop cleanly"):
        remove.prepare()
    assert ssd.calls == [("stop", remove.SERVICE)]
    assert ssd.exfat in ssd.table.read_text()
    assert not ssd.mask.is_symlink()


def test_successful_umount_command_without_kernel_confirmation_fails(ssd):
    ssd.unmount_leaves_exfat = True
    with pytest.raises(remove.RemovalError, match="still mounted"):
        remove.prepare()


def test_pending_mount_job_prevents_unmount(ssd):
    ssd.job = "42"
    with pytest.raises(remove.RemovalError, match="pending job"):
        remove.prepare()
    assert ssd.calls == [("stop", remove.SERVICE), ("mask", "--runtime", remove.MOUNT)]


@pytest.mark.parametrize(
    "change",
    [
        lambda ssd: ssd.exfat.replace("8:17", "8:33"),
        lambda ssd: ssd.exfat.replace("22 21", "22 1"),
        lambda ssd: ssd.exfat + ssd.exfat.replace(remove.POINT, "/media/other"),
        lambda ssd: (
            ssd.exfat + ssd.exfat.replace(remove.POINT, remove.POINT + "/nested")
        ),
    ],
    ids=["wrong-device", "wrong-stack", "elsewhere", "nested"],
)
def test_unexpected_mount_aborts_without_changes(ssd, change):
    ssd.table.write_text(ssd.placeholder + change(ssd))
    with pytest.raises(remove.RemovalError, match="[Uu]nexpected|Another filesystem"):
        remove.prepare()
    assert ssd.calls == []


@pytest.mark.parametrize("remaining", ["usb", "uuid", "exfat"])
def test_rearm_refuses_until_disconnected_and_exfat_absent(ssd, remaining):
    remove.prepare()
    if remaining != "uuid":
        ssd.uuid.unlink()
    if remaining != "usb":
        ssd.usb.rmdir()
    if remaining == "exfat":
        ssd.table.write_text(ssd.placeholder + ssd.exfat)
    calls = ssd.calls.copy()
    with pytest.raises(remove.RemovalError, match="Disconnect|Unexpected filesystem"):
        remove.rearm()
    assert ssd.calls == calls
    assert ssd.mask.is_symlink() and ssd.pending.is_symlink()


def test_failed_rearm_retains_pending_state_for_retry(ssd):
    remove.prepare()
    ssd.uuid.unlink()
    ssd.usb.rmdir()
    ssd.fail_arm = True
    with pytest.raises(remove.RemovalError, match="could not start trigger"):
        remove.rearm()
    assert ssd.pending.is_symlink()
    ssd.fail_arm = False
    assert "next connection" in remove.rearm()


def test_unrelated_existing_runtime_mask_is_never_adopted(ssd):
    ssd.mask.symlink_to("/dev/null")
    with pytest.raises(remove.RemovalError, match="administrator override"):
        remove.prepare()
    with pytest.raises(remove.RemovalError, match="no pending"):
        remove.rearm()
    assert ssd.calls == []
    assert ssd.mask.is_symlink()


def test_cancel_before_confirmation_never_requests_authentication(ssd, monkeypatch):
    shown = []
    monkeypatch.setattr(
        remove, "dialog", lambda kind, *args: shown.append(kind) or False
    )
    monkeypatch.setattr(remove, "authenticate", lambda action: pytest.fail(action))
    remove.graphical()
    assert shown == ["question", "info"]
    assert not ssd.pending.is_symlink()


def test_cancelling_rearm_retains_suspended_state(ssd, monkeypatch):
    answers = iter((True, False, True))
    calls = []

    def authenticate(action):
        calls.append(action)
        return remove.prepare()

    monkeypatch.setattr(remove, "dialog", lambda *args: next(answers))
    monkeypatch.setattr(remove, "authenticate", authenticate)
    remove.graphical()
    assert calls == ["prepare"]
    assert ssd.mask.is_symlink()


def test_reads_physical_usb_ancestor_from_sysfs(tmp_path, monkeypatch):
    controller = tmp_path / "controller"
    usb = controller / "usb-port"
    interface = usb / "interface"
    partition = interface / "part"
    partition.mkdir(parents=True)
    (usb / "uevent").write_text("DEVTYPE=usb_device\n")
    (interface / "uevent").write_text("DEVTYPE=usb_interface\n")
    block = tmp_path / "block"
    block.mkdir()
    (block / "8:17").symlink_to(partition)
    uuid = SimpleNamespace(stat=lambda: SimpleNamespace(st_mode=0o60660, st_rdev=2065))

    monkeypatch.setattr(remove, "SYS_BLOCK", block)
    monkeypatch.setattr(remove, "UUID_LINK", uuid)
    assert remove.volume() == ("8:17", usb)


def test_privileged_action_rejects_unprivileged_caller(monkeypatch):
    monkeypatch.setattr(remove.os, "geteuid", lambda: 1000)
    with pytest.raises(remove.RemovalError, match="administrator"):
        remove.privileged(
            lambda: pytest.fail("operation reached without authentication")
        )
