"""Offline optical transcription adapters. Each attempt owns its raw exports."""

import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

from ..symbolic import MAX_XML, unpack_xml


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def save_json(path, data):
    tmp = path.with_suffix(".tmp-" + uuid.uuid4().hex)
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    tmp.replace(path)


def executable(engine):
    override = os.environ.get("CHOPIN_" + engine.upper())
    name = override or shutil.which(engine) or shutil.which(engine.capitalize())
    if name:
        candidates = [Path(name).absolute()]
    else:
        installed = Path.home() / ".local" / "opt" / "chopin-studio"
        legacy = Path(__file__).resolve().parents[3] / "output" / "digital-studio-tools"
        candidates = (
            [installed / "audiveris/bin/Audiveris", legacy / "opt/audiveris/bin/Audiveris"]
            if engine == "audiveris"
            else [installed / "homr/bin/homr", legacy / "homr-env/bin/homr"]
        )
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return path.resolve() if engine == "homr" else path
    raise ValueError(f"Configure CHOPIN_{engine.upper()} with the installed executable")


def run(args, folder, cancelled, timeout, *, offline=False, legacy_java_sort=False):
    """Run in the worker's capped scope. Kill the process tree on every exit."""
    if cancelled():
        raise InterruptedError("Cancelled")
    env = {
        **os.environ,
        "XDG_CONFIG_HOME": str(folder / "config"),
        "XDG_CACHE_HOME": str(folder / "cache"),
        "XDG_DATA_HOME": str(folder / "data"),
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
        "_JAVA_OPTIONS": "-Xmx1400m -XX:ActiveProcessorCount=1 -Djava.awt.headless=true",
    }
    if legacy_java_sort:
        env["_JAVA_OPTIONS"] += " -Djava.util.Arrays.useLegacyMergeSort=true"
    command = [str(value) for value in args]
    if offline:
        command = [
            sys.executable,
            str(Path(__file__).with_name("offline.py")),
            *command,
        ]
    with (folder / "engine.log").open("ab") as output:
        proc = subprocess.Popen(
            command,
            cwd=folder,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=output,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
        start = time.monotonic()
        try:
            while proc.poll() is None:
                if cancelled():
                    raise InterruptedError("Cancelled")
                if time.monotonic() - start > timeout:
                    raise TimeoutError("Processing time limit reached")
                time.sleep(0.25)
            if proc.returncode:
                raise ValueError(f"Engine exited with status {proc.returncode}")
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()


def render(source, first, last, folder, settings, cancelled):
    from PIL import Image, ImageFilter, ImageOps
    from pypdf import PdfReader

    pages = PdfReader(source).pages
    if not 1 <= first <= last <= len(pages) or last - first >= 64:
        raise ValueError("Select 1–64 pages within the PDF")
    size = int(settings.get("pixels", 2400))
    rotate = int(settings.get("rotate", 0))
    crop = settings.get("crop", [0, 0, 1, 1])
    if not 1000 <= size <= 3600 or rotate not in (0, 90, 180, 270):
        raise ValueError("Unsupported page size or rotation")
    if len(crop) != 4 or not (
        0 <= crop[0] < crop[2] <= 1 and 0 <= crop[1] < crop[3] <= 1
    ):
        raise ValueError("Invalid fractional crop")
    geometry = []
    for number in range(first, last + 1):
        page = pages[number - 1]
        prefix = folder / f"page-{number:04d}"
        run(
            [
                "pdftoppm",
                "-f",
                number,
                "-l",
                number,
                "-scale-to",
                size,
                "-gray",
                "-singlefile",
                "-png",
                source,
                prefix,
            ],
            folder,
            cancelled,
            90,
        )
        path = prefix.with_suffix(".png")
        with Image.open(path) as raw:
            img = raw.convert("L").rotate(rotate, expand=True)
            box = tuple(round(v * img.size[i % 2]) for i, v in enumerate(crop))
            if box[0] >= box[2] or box[1] >= box[3]:
                raise ValueError("Crop contains no pixels")
            img = ImageOps.autocontrast(img.crop(box))
            from .preprocessing import deskew, staff_regions

            angle = 0
            if settings.get("deskew"):
                img, angle = deskew(img)
            trim = None
            if settings.get("trim"):
                trim = img.point(lambda x: 255 if x < 180 else 0).getbbox()
                if trim:
                    img = img.crop(trim)
            if settings.get("denoise"):
                img = img.filter(ImageFilter.MedianFilter(3))
            img.save(path)
            geometry.append(
                dict(
                    page=number,
                    pdf_box=list(map(float, page.mediabox)),
                    pdf_rotation=page.rotation,
                    raster=raw.size,
                    rotation=rotate,
                    crop=box,
                    deskew_degrees=angle,
                    trim=trim,
                    estimated_staff_regions=staff_regions(img),
                    processed=img.size,
                    sha256=digest(path),
                )
            )
    return geometry


def transcribe(engine, pages, folder, cancelled, *, legacy_java_sort=False):
    from PIL import Image
    from contextlib import ExitStack

    program = executable(engine)
    if engine == "audiveris":
        with ExitStack() as stack:
            images = [stack.enter_context(Image.open(path)) for path in pages]
            images[0].save(
                folder / "score.tif",
                save_all=True,
                append_images=images[1:],
                compression="tiff_lzw",
            )
        run(
            [program, "-version"],
            folder,
            cancelled,
            45,
            offline=True,
            legacy_java_sort=legacy_java_sort,
        )
        version = (folder / "engine.log").read_text(errors="replace").splitlines()
        metadata = {
            "version": next(
                (
                    v.split(":", 1)[1].strip()
                    for v in version
                    if v.startswith("- Version:")
                ),
                "unknown",
            ),
            "legacy_java_sort": legacy_java_sort,
        }
        command = [
            program,
            "-batch",
            "-swap",
            "-export",
            "-output",
            folder,
            "--",
            "score.tif",
        ]
    else:
        from importlib.metadata import distributions

        sites = list(program.parent.parent.glob("lib/python*/site-packages"))
        packages = {
            d.metadata["Name"].lower(): d.version
            for site in sites
            for d in distributions(path=[str(site)])
        }
        weights = {
            p.name: digest(p)
            for site in sites
            for p in (site / "homr").glob("*/*.onnx")
        }
        if packages.get("homr") != "0.7.1" or len(weights) < 3:
            raise ValueError("Install homr 0.7.1 and initialize the CPU models first")
        metadata = {
            "version": packages["homr"],
            "models": weights,
            "onnxruntime": packages.get("onnxruntime"),
        }
        for path in pages:
            shutil.copyfile(path, folder / path.name)
        # The isolated Python runner configures ONNX's thread pool for this one-core job.
        command = [
            program.parent / "python",
            Path(__file__).with_name("homr_cpu.py"),
            "--no-title",
            "--gpu",
            "no",
            *[path.name for path in pages],
        ]
    save_json(folder / "engine.json", metadata)
    start = time.monotonic()
    run(
        command,
        folder,
        cancelled,
        max(300, 300 * len(pages)),
        offline=True,
        legacy_java_sort=legacy_java_sort,
    )
    outputs = [
        p for p in folder.rglob("*") if p.suffix.lower() in (".mxl", ".musicxml")
    ]
    if len(outputs) != 1:
        raise ValueError(f"Expected one work export, found {len(outputs)}")
    path = outputs[0]
    if path.stat().st_size > MAX_XML:
        raise ValueError("Engine export exceeds size limit")
    xml = unpack_xml(path.read_bytes(), path.suffix)
    from defusedxml.ElementTree import fromstring

    if fromstring(xml).find(".//note/pitch") is None:
        raise ValueError("Engine returned no pitched notes")
    (folder / "normalized.xml").write_bytes(xml)
    return {
        **metadata,
        "elapsed_seconds": round(time.monotonic() - start, 1),
        "raw": path.relative_to(folder).as_posix(),
        "raw_sha256": digest(path),
        "xml_sha256": hashlib.sha256(xml).hexdigest(),
    }
