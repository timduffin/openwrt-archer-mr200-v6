# OpenWrt 25.12.6 for the Archer MR200 V6 with calibration at 0xFF0000

This unofficial build is for a specific 16 MiB flash layout. The Archer MR200 V6 model label alone does not establish compatibility. The tested board has an MT7628, 64 MiB RAM and an EN25QH128A SPI flash chip. Its factory Wi-Fi calibration is in the final 64 KiB at `0xFF0000`. The upstream V6 device tree uses `0xFE0000`. Using the wrong calibration data can affect RF operation.

## Check the flash layout first

Boot the official V6 initramfs over serial and Ethernet using the device author's installation notes. Make a private backup of the entire original 16 MiB flash and compare its SHA-256 on the router and the computer. A whole-chip device named `spi0.0` is available on the affected unit after the factory-header parser fails. Determine what each MTD device represents before reading it. Full backups can contain credentials, identifiers and unit-specific calibration bytes.

On the tested unit the stock bootloader ends at `0x020000`. The kernel and root filesystem occupy `0x020000` through `0xFBFFFF`. Stock config and romfile start at `0xFC0000` and `0xFD0000`. The entire block at `0xFE0000` is erased. The EEPROM records at `0xFF0000` and `0xFF8000` begin with bytes `28 76` and `63 76` respectively. Confirm these boundaries and valid calibration data on the individual unit. Keep the factory backup private and retain serial access.

[Upstream device support and installation notes](https://github.com/openwrt/openwrt/commit/9c8ac97e70fdad528387d203571176b9328f94ef) · [Factory-header parsing report](https://github.com/openwrt/openwrt/pull/15610#issuecomment-7078462102)

## Install on a matching unit

1. Verify the two local images with `cd 25.12.6 && shasum -a 256 -c SHA256SUMS`. The file ending in `initramfs-kernel.bin` is the temporary RAM boot image. The file ending in `squashfs-sysupgrade.bin` is for permanent installation from OpenWrt. Use the serial/TFTP procedure, keeping both images out of the TP-Link web updater.
2. Connect a 3.3 V TTL serial adapter with common ground and crossed RX/TX. Leave the adapter's VCC output disconnected from the router. Use 115200 baud, 8N1, without flow control. Connect a LAN port directly to the TFTP host. Use the serial boot menu's option 4 to reach U-Boot.
3. Check the bootloader's IP and TFTP server address against the direct Ethernet link. Place the corrected initramfs image in the TFTP directory under the short name `mr200-ram.bin`. At U-Boot, run `tftpboot 0x80000000 mr200-ram.bin`. Confirm a complete transfer, then run `bootm 0x80000000`. These commands load and start the image in RAM.
4. In OpenWrt, check `cat /proc/mtd` and the kernel boot log. The firmware partition must start at `0x20000` and be `0xFA0000` bytes long. Radio must start at `0xFF0000`. Confirm both radios with `iw phy`, check the wired connection, and test the modem if LTE is required. Stop if the results differ.
5. Copy the corrected sysupgrade image to `/tmp/mr200.bin`. Verify its SHA-256 on the router and run `sysupgrade -T /tmp/mr200.bin`. After a successful validation, `sysupgrade -n /tmp/mr200.bin` replaces the factory operating system and starts a fresh OpenWrt configuration. Use stable power throughout.
6. Let U-Boot start from flash. Confirm `ubus call system board`, the SquashFS root and writable overlay in `mount`, both radios, and the wired management interface. Set an administrator password before connecting the router to a shared network. Future upgrades need the matching radio layout.

## Rebuild

The build uses only the two official release binaries, Python 3 with liblzma, and OpenWrt's host utility `mktplinkfw2`. No factory dump is an input. Obtain the upstream initramfs and sysupgrade images for the exact target in the link below. The script verifies their pinned SHA-256 values before processing them.

From this directory, supply the directory containing the upstream binaries and an absolute path to the host utility. The third argument below is an example path.

```sh
python3 build.py /path/to/official-images ./rebuilt /path/to/mktplinkfw2
(cd rebuilt && shasum -a 256 -c SHA256SUMS)
diff 25.12.6/SHA256SUMS rebuilt/SHA256SUMS
```

The build reproduced here used Python 3.9.6, liblzma 5.4.3 and firmware-utils commit `97cc2ff9c306630cbb45772c7faa4c01ea4bee18`. Other compressor versions may produce different hashes. Before building the corrected permanent image, the script requires the packager to reproduce the upstream firmware body byte for byte.

Both images move the device-tree radio partition to `0xFF0000`. Only the RAM image skips the incompatible factory subpartition parser. The permanent image retains the OpenWrt TP-Link parser, uses the original SquashFS payload, and carries updated package checksums and variant metadata. These locally produced images have no upstream release signature.

[Official 25.12.6 target files](https://downloads.openwrt.org/releases/25.12.6/targets/ramips/mt76x8/) · [OpenWrt 25.12.6 source and licenses](https://github.com/openwrt/openwrt/tree/v25.12.6) · [Firmware packaging source](https://github.com/openwrt/firmware-utils/tree/97cc2ff9c306630cbb45772c7faa4c01ea4bee18)

## Results on the tested router

The Mac and U-Boot agreed on the RAM image CRC32 (`db116356`). Before flashing, the router's SHA-256 for the permanent image matched the local checksum and `sysupgrade -T` returned zero. After installation, U-Boot selected SPI flash at `0xbc020000`. The router reported OpenWrt 25.12.6, revision `r33311-981c978eff`, kernel 6.12.112 and a SquashFS root. After first-boot initialization, `/dev/mtdblock4` mounted read-write as JFFS2 at `/overlay` with about 8.8 MiB available.

The wired client received a DHCP address and reached LuCI at 192.168.1.1. The router joined a 2.4 GHz Wi-Fi uplink, and a wired client resolved DNS and reached an HTTPS site through it. A Mac detected the extender SSID on both 2.4 and 5 GHz. Downstream wireless client throughput and LTE internet service remain unverified. SHA-256 checks of the bootloader, config, romfile and radio partitions after flashing matched the same regions of the private factory backup.

The repeater settings survived a controlled reboot. On two other occasions the router returned to OpenWrt defaults and lost those settings. The trigger remains unknown.

These observations apply to one router. The calibration address should be checked on additional board variants before proposing a change to the default upstream profile.
