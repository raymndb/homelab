# VMs

## 100 · docker-host

| setting   | value |
| --------- | ----- |
| OS        | Ubuntu Server 24.04 LTS |
| CPU       | 4 cores, type `host` |
| RAM       | 12 GB |
| disks     | `scsi0` 100 GB for the OS, `scsi1` 400 GB (ext4, label `media`) at `/srv/media`, `scsi2` 400 GB (ext4, label `photos`) at `/srv/photos` |
| network   | `ens18`, static `192.168.1.190/24`, gateway/DNS `192.168.1.1` |
| extras    | QEMU guest agent on, Tailscale, Docker (get.docker.com script) |
| snapshots | `clean-docker` (Docker + Jellyfin + Immich + Dockge working) |

data dirs (single copy on the NVMe until the ZFS mirror exists, so phone cloud backup stays on):
- `/srv/media/{movies,tv,music}`: Jellyfin library
- `/srv/photos`: Immich `UPLOAD_LOCATION`

stacks live in `~/homelab/stacks/<name>/` on the VM.

## 101 · dev

| setting   | value |
| --------- | ----- |
| OS        | Ubuntu 24.04 LTS cloud image, set up with cloud-init |
| CPU       | 6 cores, type `host` |
| RAM       | 10 GB, no ballooning |
| disk      | 100 GB, Discard + SSD emulation on |
| network   | static `192.168.1.191/24`, gateway/DNS `192.168.1.1` |
| user      | `raydev`, SSH key only |
| extras    | QEMU guest agent, Python 3.12, git, build-essential, PlatformIO (pipx), JupyterLab, Docker, Tailscale |
| snapshots | `clean-dev` |

- JupyterLab runs as the `jupyterlab` systemd service on `:8888`, venv in `~/venvs/jupyter`, notebooks in `~/projects`
- token is in `~/.jupyter/jupyter_server_config.py`
- PlatformIO udev rules installed, `raydev` is in `dialout`. USB passthrough still to do
- NetBox runs in Docker on `:8000`, from the upstream [netbox-docker](https://github.com/netbox-community/netbox-docker) repo with a port override

## planned

| VM     | purpose | notes |
| ------ | ------- | ----- |
| `apps` | Inbox Zero (own DB + Redis) | 2 cores, 4 GB, or just raise docker-host to 16 GB instead |
