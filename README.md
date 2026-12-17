# OpenWrt for the TP-Link Archer MR200 v6

This unofficial OpenWrt 25.12.6 build supports the 16 MiB board layout with Wi-Fi calibration at `0xFF0000`. It was tested on one router. Check your unit's flash layout before choosing an image.

- Follow the [layout checks, installation instructions and rebuild notes](release/README.md).
- Download the RAM image, permanent sysupgrade image and `SHA256SUMS` from the [25.12.6 firmware release](https://github.com/timduffin/openwrt-archer-mr200-v6/releases/tag/v25.12.6-radio-ff0000).
- To verify a download against the repository manifest, place both images in `release/25.12.6/` and run `(cd release/25.12.6 && shasum -a 256 -c SHA256SUMS)`.

The test unit provided internet access over Ethernet using a Wi-Fi uplink. It also returned to OpenWrt's factory settings on two occasions. The cause remains unknown.
