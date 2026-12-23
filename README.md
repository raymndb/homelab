# my homelab!

one small Proxmox VE server (my old SFX gaming PC: i7-12700K, 32 GB DDR5, 1 TB NVMe) running two VMs: `docker-host` for services, and `dev` for ML and embedded work. this repo tracks everything in the lab, every change or issue i run into, and has what i need to rebuild it.

## architecture

```mermaid
flowchart TB
    repo["GitHub: homelab repo<br/>compose files, configs, docs"]
    devices["my devices<br/>phone, laptop, TV"]

    subgraph host["SFX PC (i7-12700K) · Proxmox VE 9"]
        direction TB
        subgraph dh["docker-host VM (Ubuntu 24.04 + Docker Compose)"]
            jellyfin["Jellyfin<br/>music, TV, movies"]
            immich["Immich<br/>photo library"]
            samba["Samba<br/>file share"]
            manage["Homepage + Dockge<br/>dashboard, stack management"]
            monitor["Uptime Kuma + Scrutiny<br/>uptime, disk health"]
            ntfy["ntfy<br/>phone notifications"]
        end
        subgraph dev["dev VM (Ubuntu 24.04)"]
            jupyter["JupyterLab + PlatformIO<br/>ML and ESP32 projects"]
            netbox["NetBox<br/>network docs"]
        end
        nvme[("1 TB NVMe<br/>VM disks, media, photos")]
        zfs[("ZFS mirror 'tank' (planned)<br/>2 × 12 TB: media, photos, backups")]
        dh --> nvme
        dev --> nvme
        dh -.-> zfs
    end

    repo -- "stacks copied over" --> dh
    devices -- "LAN or Tailscale" --> host
```

everything is wired ethernet, and remote access is Tailscale only, with no ports forwarded on the router.

## services

| service | where | why | status |
| ------- | ----- | --- | ------ |
| Tailscale | host + both VMs | remote access, no open ports | **running** |
| Jellyfin | docker-host | media streaming (`:8096`), astra app on the fire tv | **running** (software transcoding for now) |
| Immich | docker-host | photo library with phone auto backup (`:2283`) | **running** |
| Samba | docker-host | file share for the media library (`:445`) | **running** |
| Homepage | docker-host | one dashboard for everything (`:3010`) | **running** |
| Dockge | docker-host | manage compose stacks from my phone (`:5001`) | **running** |
| Uptime Kuma | docker-host | service uptime (`:3001`) | **running** (status page not set up yet) |
| Scrutiny | docker-host | disk SMART health (`:8080`) | **running** |
| ntfy | docker-host | phone notifications (`:8090`) | **running** |
| JupyterLab + PlatformIO | dev | ML notebooks (`:8888`) & my ESP32 project builds | **running** |
| NetBox | dev | network documentation (`:8000`) | **running** |
| Actual Budget | docker-host | budgeting | planned |
| Inbox Zero | docker-host or new VM | email sorting | planned |

compose files live in [stacks/](stacks/). real secrets stay in `.env` files on the server only.

## roadblocks thus far

full write-ups are in [docs/runbooks/](docs/runbooks/)

| issue | cause | fix |
| ------- | ----- | --- |
| Installer aborted: `Unable to set up timer: out of range` | the BIOS clock had a badly wrong date (secondhand pc, it had the year set to 2177 lol) which broke the DHCP timers | set the date and time in the BIOS then reran the installer |
| installer pre filled an IPv6 address | the ISP hands out IPv6, and the installer picked it up | entered a static IPv4 address in the LAN subnet by hand after pinging it to check it was free |
| `apt update` returned `401 Unauthorized` from `enterprise.proxmox.com` | a fresh install turns on the paid enterprise repos | disabled the `pve` and `ceph-squid` enterprise repos and added the No-Subscription repo |
| Proxmox was first installed on a slow HDD | didn't check the drive type before installing (`lsblk` showed `ROTA 1`) | didn't build anything on it, reinstalled on an NVMe with the same network settings |
| locked out of the new ubuntu VM | clicked through the installer's profile screen and forgot the creds | VM was empty so i reinstalled and wrote the creds down this time |
| `sudo: command not found` | i was SSH'd into the proxmox host, not the VM | `exit`, then SSH into docker-host (`192.168.1.190`) |
| docker `permission denied` on `docker.sock` | new group membership only applies to new logins | logged out and back in (or `newgrp docker`) |
| jellyfin `sent an invalid response` | browser used `https://` but jellyfin serves plain HTTP | used `http://<ip>:8096`. tailscale already encrypts the traffic |
| Jellyfin wizard: "error processing this request" when creating the user | likely a half-finished wizard from an earlier attempt | `docker compose down`, deleted the `config` and `cache` folders, `docker compose up -d`, redid the wizard in one sitting |

## docs

- [hardware](docs/hardware.md): parts and the storage plan
- [network](docs/network.md): IPs, ports, remote access
- [VMs](proxmox/vms.md): cores, RAM, disks
- [build log](docs/build-log.md): day-by-day notes
