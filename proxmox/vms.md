# VMs

## 100 · docker-host

| setting   | value |
| --------- | ----- |
| OS        | Ubuntu Server 24.04 LTS |
| CPU       | 4 cores, type `host` |
| RAM       | 8 GB (**todo:** raise to 12 GB, Immich wants at least 6 GB) |
| disk      | 100 GB, Discard + SSD emulation on |
| network   | `ens18`, static `192.168.1.190/24`, gateway/DNS `192.168.1.1` |
| extras    | QEMU guest agent on, Tailscale, Docker (get.docker.com script) |
| snapshots | `clean-docker` (Docker + Jellyfin + Immich + Dockge working) |

data dirs (single copy on the NVMe until the ZFS mirror exists, so phone cloud backup stays on):
- `/srv/media/{movies,tv,music}`: Jellyfin library
- `/srv/photos`: Immich `UPLOAD_LOCATION`

stacks live in `~/homelab/stacks/<name>/` on the VM.

## planned

| VM     | purpose | notes |
| ------ | ------- | ----- |
| `dev`  | Python, JupyterLab, PlatformIO, VS Code Remote-SSH | USB passthrough for flashing ESP32s |
| `apps` | Inbox Zero (own DB + Redis) | 2 cores, 4 GB, or just raise docker-host to 16 GB instead |
