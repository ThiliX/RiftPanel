"""Reads text in pictures with the reader built into Windows. Nothing leaves this PC."""

from __future__ import annotations

import logging
import os
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path

from PIL import Image

from ..imaging.processor import DecodedImage

log = logging.getLogger(__name__)

HEIGHT = 2000  # small print is misread below this
_SCRIPT = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=New-Object Text.UTF8Encoding $false
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
$task=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Wait-For($operation,$type){$t=$task.MakeGenericMethod($type).Invoke($null,@($operation));$null=$t.Wait();$t.Result}
$engine=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if($engine -eq $null){exit 3}
foreach($file in (Get-ChildItem -LiteralPath $env:RIFTPANEL_OCR -Filter *.jpg|Sort-Object Name)){
 '## '+$file.BaseName
 $stored=Wait-For ([Windows.Storage.StorageFile]::GetFileFromPathAsync($file.FullName)) ([Windows.Storage.StorageFile])
 $stream=Wait-For ($stored.OpenReadAsync()) ([Windows.Storage.Streams.IRandomAccessStreamWithContentType])
 $decoder=Wait-For ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $bitmap=Wait-For ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 (Wait-For ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])).Lines|%{$_.Text}
 $stream.Dispose()
}
"""


def read_pages(
    pictures: Iterable[Callable[[], DecodedImage]], cancelled: Callable[[], bool] = lambda: False
) -> list[list[str]]:
    """The lines of text on each picture. Empty when Windows can't read text."""
    if sys.platform != "win32":
        return []
    with tempfile.TemporaryDirectory(prefix="riftpanel-") as folder:
        count = 0
        for make in pictures:
            if cancelled():
                return []
            picture = make()
            image = Image.frombytes("RGBA", (picture.width, picture.height), picture.rgba).convert("RGB")
            if image.height < HEIGHT:
                image = image.resize((max(1, image.width * HEIGHT // image.height), HEIGHT))
            image.thumbnail((2400, 2400))  # the reader refuses larger pictures
            image.save(Path(folder, f"{count:05}.jpg"), quality=92)
            count += 1
        return _recognize(folder, count, cancelled)


def _recognize(folder: str, count: int, cancelled: Callable[[], bool]) -> list[list[str]]:
    powershell = Path(os.environ.get("SystemRoot", r"C:\Windows"), r"System32\WindowsPowerShell\v1.0\powershell.exe")
    try:
        process = subprocess.Popen(
            [str(powershell), "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={**os.environ, "RIFTPANEL_OCR": folder},
            creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
        )
    except OSError:
        log.info("Windows text reader unavailable")
        return []
    waited = 0.0
    while True:
        try:
            output, _ = process.communicate(timeout=0.5)
            break
        except subprocess.TimeoutExpired:
            waited += 0.5
            if cancelled() or waited > 30 + count * 2:
                process.kill()
                process.communicate()
                return []
    pages: list[list[str]] = []
    for line in output.decode("utf-8", "replace").splitlines():
        if line.startswith("## "):
            pages.append([])
        elif pages:
            pages[-1].append(line)
    return pages
