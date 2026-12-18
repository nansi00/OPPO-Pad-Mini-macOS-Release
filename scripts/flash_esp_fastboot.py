#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Zero-Android GBL Fastboot updater for the custom `p17 unixnu_esp` partition.

Given an existing verified 1.00 GiB FAT32 `unixnu_esp` base image (.img or .img.gz)
and a new release `opd2515-macos-27.3-boot.img`, this tool:
  1. Extracts `kernel.macho*` from the release boot image (mtools).
  2. Updates the selected slot (`stable` or `next`) and `Drivers/DarwinBoot.efi`
     inside an output copy of the FAT32 `unixnu_esp` image without touching
     `scratch-data.img` or the other backup slot.
  3. Ensures `[ui] scale = 4` is present in `unixnu.toml` (so all 4 entries fit
     on OPD2515's 1680x2520 portrait screen without clipping).
  4. Verifies SHA-256 of every updated payload read back from the FAT32 image.
  5. Optionally verifies `fastboot getvar product == canoe` and
     `partition-size:unixnu_esp == 0x40000000`, flashes ONLY `unixnu_esp`, and
     reboots directly back into macOS (requires BDS 0x3d oneshot patch for
     0-button entry into GBL Fastboot).
"""

import argparse
import gzip
import hashlib
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_boot_payloads(boot_img: pathlib.Path, out_dir: pathlib.Path) -> dict[str, str]:
    raw = boot_img.read_bytes()
    if raw[:8] != b"ANDROID!":
        raise SystemExit(f"ERROR: {boot_img} is not an Android boot image")
    ksize, _, rsize, _, _, _, _, psize = struct.unpack_from("<8I", raw, 8)
    roff = ((psize + ksize + psize - 1) // psize) * psize
    ramdisk = raw[roff : roff + rsize]
    files = [
        "kernel.macho",
        "kernel.macho.adt",
        "kernel.macho.vroot",
        "kernel.macho.trustcache",
        "kernel.macho.gpuaddon",
    ]
    hashes: dict[str, str] = {}
    with tempfile.NamedTemporaryFile(suffix=".fat") as tf:
        tf.write(ramdisk)
        tf.flush()
        for name in files:
            dst = out_dir / name
            subprocess.run(
                ["mcopy", "-o", "-i", tf.name, f"::/EFI/UniXNU/Payloads/{name}", str(dst)],
                check=True,
            )
            hashes[name] = sha256_bytes(dst.read_bytes())
    return hashes


def ensure_ui_scale(toml_text: str, scale: int) -> str:
    if scale <= 0:
        return toml_text
    if re.search(r"^\[ui\]\s*$", toml_text, flags=re.M):
        if re.search(r"^scale\s*=", toml_text, flags=re.M):
            return re.sub(r"^scale\s*=\s*\d+", f"scale = {scale}", toml_text, count=1, flags=re.M)
        return re.sub(r"^(\[ui\]\s*)$", rf"\1\nscale = {scale}", toml_text, count=1, flags=re.M)
    return re.sub(
        r"^(\[kits\]\s*)$",
        f"[ui]\nscale = {scale}\n\\1",
        toml_text,
        count=1,
        flags=re.M,
    )


def fastboot_getvar(var: str) -> str:
    proc = subprocess.run(["fastboot", "getvar", var], capture_output=True, text=True)
    combined = (proc.stdout or "") + "\n" + (proc.stderr or "")
    for line in combined.splitlines():
        if line.startswith(f"{var}:"):
            return line.split(":", 1)[1].strip()
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description="Update and flash custom p17 unixnu_esp via GBL Fastboot")
    ap.add_argument("--base-esp", required=True, type=pathlib.Path, help="Existing 1 GiB FAT32 unixnu_esp .img or .img.gz")
    ap.add_argument("--boot-img", required=True, type=pathlib.Path, help="Uncompressed release opd2515-macos-27.3-boot.img")
    ap.add_argument("--darwinboot", type=pathlib.Path, help="Optional updated releases/efi/DarwinBoot.efi")
    ap.add_argument("--slot", choices=("stable", "next"), default="stable", help="Slot prefix macos-<slot> to update")
    ap.add_argument("--scale", type=int, default=4, help="Ensure [ui] scale in unixnu.toml (0 = leave unchanged)")
    ap.add_argument("--out", required=True, type=pathlib.Path, help="Output updated 1 GiB FAT32 image path")
    ap.add_argument("--flash", action="store_true", help="Flash ONLY custom partition `unixnu_esp` via GBL Fastboot")
    ap.add_argument("--reboot", action="store_true", help="Reboot device after successful flash")
    args = ap.parse_args()

    for tool in ("mcopy", "mtype"):
        if not shutil.which(tool):
            raise SystemExit(f"ERROR: `{tool}` (mtools) is required in PATH")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    if args.base_esp.suffix == ".gz":
        with gzip.open(args.base_esp, "rb") as fin, open(args.out, "wb") as fout:
            shutil.copyfileobj(fin, fout, 4 * 1024 * 1024)
    else:
        shutil.copyfile(args.base_esp, args.out)

    img_size = args.out.stat().st_size
    if img_size != 0x40000000:
        raise SystemExit(f"ERROR: expected 1.00 GiB (0x40000000) base ESP image, got {img_size:#x}")

    with tempfile.TemporaryDirectory() as td:
        td_path = pathlib.Path(td)
        hashes = extract_boot_payloads(args.boot_img, td_path)
        expected: dict[str, str] = {}
        for suf in ("", ".adt", ".vroot", ".trustcache", ".gpuaddon"):
            src_name = f"kernel.macho{suf}"
            dst_path = f"::/EFI/UniXNU/Payloads/macos-{args.slot}.macho{suf}"
            subprocess.run(["mcopy", "-o", "-i", str(args.out), str(td_path / src_name), dst_path], check=True)
            expected[dst_path] = hashes[src_name]

        if args.darwinboot:
            db_hash = sha256_bytes(args.darwinboot.read_bytes())
            dst_db = "::/EFI/UniXNU/Drivers/DarwinBoot.efi"
            subprocess.run(["mcopy", "-o", "-i", str(args.out), str(args.darwinboot), dst_db], check=True)
            expected[dst_db] = db_hash

        if args.scale > 0:
            cur_toml = subprocess.check_output(["mtype", "-i", str(args.out), "::/EFI/UniXNU/unixnu.toml"]).decode("utf-8")
            new_toml = ensure_ui_scale(cur_toml.replace("\r\n", "\n"), args.scale)
            toml_file = td_path / "unixnu.toml"
            toml_file.write_text(new_toml, encoding="utf-8", newline="\n")
            subprocess.run(["mcopy", "-o", "-i", str(args.out), str(toml_file), "::/EFI/UniXNU/unixnu.toml"], check=True)

        print("==> Verifying updated files inside FAT32 image...")
        for img_path, exp in expected.items():
            got = sha256_bytes(subprocess.check_output(["mtype", "-i", str(args.out), img_path]))
            if got != exp:
                raise SystemExit(f"ERROR: SHA-256 mismatch for {img_path}: got {got}, expected {exp}")
            print(f"  OK {img_path} ({got[:16]}...)")

    print(f"OK: Prepared verified 1.00 GiB unixnu_esp image -> {args.out}")
    if not args.flash:
        return 0

    if not shutil.which("fastboot"):
        raise SystemExit("ERROR: `fastboot` not found in PATH")
    prod = fastboot_getvar("product")
    if prod != "canoe":
        raise SystemExit(f"ERROR: expected GBL Fastboot product=canoe, got '{prod}'")
    part_sz = fastboot_getvar("partition-size:unixnu_esp").lower()
    if part_sz != "0x40000000":
        raise SystemExit(f"ERROR: expected partition-size:unixnu_esp=0x40000000, got '{part_sz}'")

    print("==> Flashing ONLY custom partition `unixnu_esp`...")
    subprocess.run(["fastboot", "flash", "unixnu_esp", str(args.out)], check=True)
    if args.reboot:
        subprocess.run(["fastboot", "reboot"], check=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
