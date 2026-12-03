"""The installer's screens: start, already installed, progress, finished and failed."""

from __future__ import annotations

import msilib

WIDTH, HEIGHT = 340, 160
VISIBLE, ENABLED, MODAL, MINIMIZE, TRACK = 1, 2, 2, 4, 32
TEXT = 3 | 0x10000 | 0x20000  # visible, enabled, transparent, no "&" shortcuts
LAUNCH = 34 | 64 | 128  # run a program from a folder, without waiting for it


def _screen(db, name: str, heading: str, message: str, first: str, default: str, cancel: str, style=VISIBLE | MODAL):
    dialog = msilib.Dialog(db, name, 50, 50, WIDTH, HEIGHT, style, "[ProductName] Setup", first, default, cancel)
    dialog.text("Heading", 20, 18, WIDTH - 40, 24, TEXT, "{\\Heading}" + heading)
    dialog.text("Message", 20, 50, WIDTH - 40, 50, TEXT, message)
    return dialog


def _button(dialog, name: str, x: int, label: str, following: str, attributes=VISIBLE | ENABLED):
    return dialog.pushbutton(name, x, HEIGHT - 42, 80, 20, attributes, label, following)


def add_screens(db) -> None:
    msilib.add_data(db, "TextStyle", [
        ("Body", "Segoe UI", 9, None, 0), ("Heading", "Segoe UI", 14, None, 1),
    ])
    msilib.add_data(db, "Property", [
        ("DefaultUIFont", "Body"), ("ErrorDialog", "ErrorDlg"),
        ("DoneHeading", "RiftPanel is installed"),
        ("DoneMessage", "You can open it now, or later from the Start menu."),
    ])
    msilib.add_data(db, "CustomAction", [("OpenApp", LAUNCH, "INSTALLDIR", "[INSTALLDIR]RiftPanel.exe")])
    msilib.add_data(db, "ActionText", [
        ("InstallFiles", "Copying files", None), ("RemoveFiles", "Removing files", None),
        ("RemoveExistingProducts", "Replacing the older version", None),
    ])
    right, middle = WIDTH - 100, WIDTH - 190

    start = _screen(
        db, "StartDlg", "Install RiftPanel [ProductVersion]",
        "This installs RiftPanel for you only. Any older version is replaced, and your library is kept.",
        "Install", "Install", "Cancel",
    )
    _button(start, "Install", middle, "Install", "Cancel").event("EndDialog", "Return")
    _button(start, "Cancel", right, "Cancel", "Install").event("EndDialog", "Exit")

    present = _screen(
        db, "PresentDlg", "RiftPanel is already installed",
        "You can open it from the Start menu. Removing it keeps your library and your comics.",
        "Open", "Open", "Close",
    )
    opened = _button(present, "Open", 20, "Open RiftPanel", "Remove")
    opened.event("DoAction", "OpenApp", "1", 1)
    opened.event("EndDialog", "Exit", "1", 2)
    removing = _button(present, "Remove", middle, "Remove", "Close")
    removing.event("[DoneHeading]", "RiftPanel was removed", "1", 1)
    removing.event("[DoneMessage]", "Your library and your comics were kept.", "1", 2)
    removing.event("Remove", "ALL", "1", 3)
    removing.event("EndDialog", "Return", "1", 4)
    _button(present, "Close", right, "Close", "Open").event("EndDialog", "Exit")

    # Shown while files are copied, so it must not block.
    progress = _screen(
        db, "ProgressDlg", "Please wait", "This can take a minute.",
        "Cancel", "Cancel", "Cancel", VISIBLE | MINIMIZE | TRACK,
    )
    action = progress.text("Action", 20, 78, WIDTH - 40, 14, TEXT, "")
    action.mapping("ActionText", "Text")
    bar = progress.control("Bar", "ProgressBar", 20, 96, WIDTH - 40, 8, 65537, None, "", None, None)
    bar.mapping("SetProgress", "Progress")
    _button(progress, "Cancel", right, "Cancel", "Cancel").event("SpawnDialog", "CancelDlg")

    cancel = _screen(db, "CancelDlg", "Stop the setup?", "Nothing will be installed.", "No", "No", "No")
    _button(cancel, "Yes", middle, "Stop", "No").event("EndDialog", "Exit")
    _button(cancel, "No", right, "Continue", "Yes").event("EndDialog", "Return")

    done = _screen(
        db, "DoneDlg", "[DoneHeading]", "[DoneMessage]",
        "Close", "Close", "Close",
    )
    opened = _button(done, "Open", middle, "Open RiftPanel", "Close")
    opened.event("DoAction", "OpenApp", "1", 1)
    opened.event("EndDialog", "Return", "1", 2)
    _button(done, "Close", right, "Close", "Open").event("EndDialog", "Return")
    opened.condition("Hide", 'DoneHeading = "RiftPanel was removed"')

    failed = _screen(
        db, "FailedDlg", "Setup did not finish",
        "Nothing was changed. Close RiftPanel if it is open, then try again.", "Close", "Close", "Close",
    )
    _button(failed, "Close", right, "Close", "Close").event("EndDialog", "Exit")

    stopped = _screen(
        db, "StoppedDlg", "Setup was stopped", "Nothing was changed.", "Close", "Close", "Close",
    )
    _button(stopped, "Close", right, "Close", "Close").event("EndDialog", "Exit")

    # Windows fills this one in and shows only the buttons it needs.
    error = msilib.Dialog(
        db, "ErrorDlg", 50, 50, WIDTH, HEIGHT, VISIBLE | MODAL | 65536, "[ProductName] Setup",
        "ErrorText", None, None,
    )
    error.text("ErrorText", 20, 20, WIDTH - 40, 90, TEXT, "")
    for name, label in (("N", "No"), ("Y", "Yes"), ("A", "Cancel"), ("C", "Cancel"), ("I", "Ignore"),
                        ("O", "OK"), ("R", "Retry")):
        result = {"N": "No", "Y": "Yes", "A": "Abort", "C": "Cancel", "I": "Ignore", "O": "Ok", "R": "Retry"}[name]
        error.pushbutton(name, 0, HEIGHT - 42, 70, 20, VISIBLE | ENABLED, label, None).event(
            "EndDialog", "Error" + result
        )

    view = db.OpenView("DELETE FROM `InstallUISequence` WHERE `Sequence` < 0")
    view.Execute(None)
    view.Close()
    msilib.add_data(db, "InstallUISequence", [
        ("StartDlg", "NOT Installed", 1230),
        ("PresentDlg", "Installed AND NOT RESUME AND NOT Preselected", 1240),
        ("ProgressDlg", None, 1280),
        ("DoneDlg", None, -1),
        ("StoppedDlg", None, -2),
        ("FailedDlg", None, -3),
    ])
