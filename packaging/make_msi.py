"""Write a per-user MSI installer (no administrator rights needed) with msilib."""

from __future__ import annotations

import warnings
from pathlib import Path

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    import msilib
    from msilib import schema, sequence

# Identifies RiftPanel across versions. Never change it, or upgrades stop working.
UPGRADE_CODE = "{7C1B0D6E-52E0-4E0B-9A55-7D3D8C2F6B41}"
NO_ELEVATION = 8  # summary flag: never ask for administrator rights
COMPRESSED = 2


def build_msi(app: Path, output: Path, version: str, icon: Path) -> None:
    output.unlink(missing_ok=True)
    db = msilib.init_database(
        str(output), schema, "RiftPanel", msilib.gen_uuid(), version, "RiftPanel"
    )
    msilib.add_tables(db, sequence)
    # This installer only shows a progress window, so the dialog steps are not used.
    for table, unused in (
        ("InstallUISequence", ("PrepareDlg", "WhichUsersDlg", "SelectFeaturesDlg", "MaintenanceTypeDlg", "ProgressDlg")),
    ):
        for action in unused:
            view = db.OpenView(f"DELETE FROM `{table}` WHERE `Action` = '{action}'")
            view.Execute(None)
            view.Close()

    msilib.add_data(db, "Property", [
        ("UpgradeCode", UPGRADE_CODE),
        ("ARPPRODUCTICON", "RiftPanel.ico"),
        ("ARPNOMODIFY", "1"),
        # Copy every file on upgrade. Otherwise unchanged files are skipped, then
        # removed along with the old version.
        ("REINSTALLMODE", "amus"),
        ("SecureCustomProperties", "OLDERFOUND;NEWERFOUND"),
    ])
    msilib.add_data(db, "Icon", [("RiftPanel.ico", msilib.Binary(str(icon)))])
    # 0: below this version (replaced); 2: above it (detected only, installation stops).
    msilib.add_data(db, "Upgrade", [
        (UPGRADE_CODE, None, version, None, 0, None, "OLDERFOUND"),
        (UPGRADE_CODE, version, None, None, 2, None, "NEWERFOUND"),
    ])
    msilib.add_data(db, "LaunchCondition", [
        ("NOT NEWERFOUND", "A newer version of RiftPanel is already installed."),
    ])
    # Look for other versions before checking the condition above (the default order is reversed).
    for table in ("InstallExecuteSequence", "InstallUISequence"):
        view = db.OpenView(f"UPDATE `{table}` SET `Sequence` = 260 WHERE `Action` = 'LaunchConditions'")
        view.Execute(None)
        view.Close()
    view = db.OpenView("UPDATE `InstallExecuteSequence` SET `Sequence` = 1450 WHERE `Action` = 'RemoveExistingProducts'")
    view.Execute(None)
    view.Close()

    cab = msilib.CAB("riftpanel")
    root = msilib.Directory(db, cab, None, str(app.parent), "TARGETDIR", "SourceDir")
    local = msilib.Directory(db, cab, root, str(app.parent), "LocalAppDataFolder", ".:Local")
    programs = msilib.Directory(db, cab, local, str(app.parent), "ProgramsDir", "Programs")
    target = msilib.Directory(db, cab, programs, "RiftPanel", "INSTALLDIR", "RIFTPA~1|RiftPanel")
    msilib.add_data(db, "Directory", [("ProgramMenuFolder", "TARGETDIR", ".")])
    feature = msilib.Feature(db, "App", "RiftPanel", "The RiftPanel comic reader", 1, directory="INSTALLDIR")
    feature.set_current()

    def add(folder: msilib.Directory, path: Path, number: list[int]) -> None:
        files = sorted(p for p in path.iterdir() if p.is_file())
        if files:
            number[0] += 1
            folder.start_component(f"Files{number[0]}", feature, 0)
            for file in files:
                folder.add_file(file.name)
        for child in sorted(p for p in path.iterdir() if p.is_dir()):
            number[0] += 1
            short = folder.make_short(child.name)
            name = child.name if short == child.name else f"{short}|{child.name}"
            add(msilib.Directory(db, cab, folder, child.name, f"Dir{number[0]}", name), child, number)

    target.start_component("Main", feature, 0, keyfile="RiftPanel.exe")
    key = target.add_file("RiftPanel.exe")
    msilib.add_data(db, "Shortcut", [(
        "StartMenu", "ProgramMenuFolder", "RIFTPA~1|RiftPanel", "Main", f"[#{key}]",
        None, "Read your comics", None, "RiftPanel.ico", 0, 1, "INSTALLDIR",
    )])
    for child in sorted(p for p in app.iterdir() if p.is_dir()):
        short = target.make_short(child.name)
        name = child.name if short == child.name else f"{short}|{child.name}"
        add(msilib.Directory(db, cab, target, child.name, "Internal", name), child, [0])

    cab.commit(db)
    summary = db.GetSummaryInformation(5)
    summary.SetProperty(msilib.PID_WORDCOUNT, COMPRESSED | NO_ELEVATION)
    summary.Persist()
    db.Commit()
