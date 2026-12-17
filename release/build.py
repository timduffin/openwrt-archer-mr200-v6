"""Reproduce the two MR200 v6 images from the pinned OpenWrt 25.12.6 binaries."""
import argparse
import hashlib
import json
import lzma
from pathlib import Path
import struct
import subprocess
import tempfile
import zlib

PREFIX = "openwrt-25.12.6-ramips-mt76x8-tplink_archer-mr200-v6"
RAM = "initramfs-kernel.bin"
FLASH = "squashfs-sysupgrade.bin"
HASHES = {
    RAM: "df14e4631687c8b2738ab2079baf30082d21cb6fec0c3936e5339ff9d6013142",
    FLASH: "536e2c3f18d176ff9ec536bf845d5c54941f29f90e73b3dad7ddc184343cc8ac",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def device_tree(image, migration):
    """Edit the appended FDT in place, keeping all structure offsets stable."""
    result = bytearray(image)
    base = image.rindex(bytes.fromhex("d00dfeed"))
    header = struct.unpack_from(">10I", image, base)
    require(base + header[1] == len(image), "Unexpected appended DTB length")
    pos = base + header[2]
    strings = base + header[3]
    nodes = []
    changes = []
    while True:
        start = pos
        token, = struct.unpack_from(">I", image, pos)
        pos += 4
        if token == 1:  # FDT_BEGIN_NODE
            end = image.index(0, pos)
            name = image[pos:end].decode()
            nodes.append(name)
            if name == "partition@fe0000":
                result[pos:end] = b"partition@ff0000"
                changes.append("radio node name")
            pos = (end + 4) & ~3
        elif token == 2:
            nodes.pop()
        elif token == 3:  # FDT_PROP
            size, key = struct.unpack_from(">II", image, pos)
            pos += 8
            end = pos + size
            key += strings
            name = image[key:image.index(0, key)].decode()
            value = image[pos:end]
            if nodes[-1] == "partition@fe0000" and name == "reg":
                require(value == struct.pack(">II", 0xfe0000, 0x10000), "Unexpected radio range")
                result[pos:end] = struct.pack(">II", 0xff0000, 0x10000)
                changes.append("radio range")
            pos = (end + 3) & ~3
            if migration and nodes[-1] == "firmware@20000" and name == "compatible":
                require(value == b"tplink,firmware\x00", "Unexpected firmware parser")
                result[start:pos] = struct.pack(">I", 4) * ((pos - start) // 4)
                changes.append("factory-header parser")
        elif token == 9:
            break
        else:
            require(token == 4, "Unknown FDT token")
    expected = ["radio node name", "radio range"]
    if migration:
        expected.append("factory-header parser")
    require(sorted(changes) == sorted(expected), "Incorrect device tree changes")
    return bytes(result)


def package(source, tool):
    ko, kl, ro, rl = struct.unpack_from(">4I", source, 0x74)
    compressed = source[ko:ko + kl]
    rootfs = source[ro:ro + rl]
    magic, crc, type_id, size = struct.unpack(">4I", source[-16:])
    require((magic, type_id) == (0x46577830, 0x01000000), "Unexpected fwtool trailer")
    require(crc == (zlib.crc32(source[:-16]) ^ 0xffffffff), "Bad source metadata CRC")
    original_body = source[:-size]
    meta = json.loads(source[len(original_body) + 8:-16])
    kernel = device_tree(lzma.decompress(compressed, format=lzma.FORMAT_ALONE), False)
    filters = [dict(id=lzma.FILTER_LZMA1, dict_size=1 << 22, lc=1, lp=2, pb=2)]
    encoded = lzma.compress(kernel, format=lzma.FORMAT_ALONE, filters=filters)
    require(encoded[:5] == compressed[:5], "LZMA settings differ")
    encoded = encoded[:5] + struct.pack("<Q", len(kernel)) + encoded[13:]
    require(lzma.decompress(encoded, format=lzma.FORMAT_ALONE) == kernel, "LZMA verification failed")
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        (tmp / "rootfs").write_bytes(rootfs)
        command = [tool, "-F", "16Mmtk", "-H", "0x20000006", "-W", "0x6", "-w", "0x6",
                   "-T", "3", "-V", "ver. 2.0", "-e", "-a", "0x4", "-s", "-j",
                   "-k", "kernel", "-r", "rootfs", "-o", "body"]
        for baseline, content in [(True, compressed), (False, encoded)]:
            (tmp / "kernel").write_bytes(content)
            subprocess.run(command, cwd=tmp, check=True)
            body = (tmp / "body").read_bytes()
            if baseline:
                require(body == original_body, "Packager did not reproduce the official image")
    ko, kl, ro, rl = struct.unpack_from(">4I", body, 0x74)
    require(body[ko:ko + kl] == encoded and body[ro:ro + rl] == rootfs, "Payload mismatch")
    meta["mr200_variant"] = "unofficial-radio-ff0000"
    metadata = bytes(8) + json.dumps(meta, separators=(",", ":")).encode() + b"\n"
    blob = body + metadata
    return blob + struct.pack(">4I", magic, zlib.crc32(blob) ^ 0xffffffff, type_id, len(metadata) + 16)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("upstream", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("mktplinkfw2", help="absolute path to the OpenWrt host utility")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    sums = []
    for suffix in [RAM, FLASH]:
        source = (args.upstream / f"{PREFIX}-{suffix}").read_bytes()
        require(hashlib.sha256(source).hexdigest() == HASHES[suffix], "Incorrect upstream image")
        image = device_tree(source, True) if suffix == RAM else package(source, args.mktplinkfw2)
        name = f"{PREFIX}-radio-ff0000-{suffix}"
        (args.output / name).write_bytes(image)
        sums.append(f"{hashlib.sha256(image).hexdigest()}  {name}\n")
    (args.output / "SHA256SUMS").write_text("".join(sums))


if __name__ == "__main__":
    main()
