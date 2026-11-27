# my homelab!

started as an HP office PC turned into a Proxmox VE server. on 11/12/26 i swapped it out for my old SFX gaming PC (i7-12700K, 32 GB DDR5, 1 TB NVMe), which is way more machine than the HP would've been even after upgrades. the plan is one host running two VMs, one being a Docker host for services, the other being a dev box for ML and embedded work. this repo exists for a few main reasons: to track everything in the lab, to contain every upgrade, change, and/or issue I've ran into, and to allow the whole lab to be rebuilt if need be

> **status as of 11/20/26:** Proxmox VE 9 running headless, reachable on LAN and via Tailscale. `docker-host` runs Jellyfin, Immich, Dockge, Samba, Uptime Kuma, Scrutiny and Homepage; `dev` runs JupyterLab and PlatformIO. next up: the 12 TB drives for a ZFS mirror.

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
            dockge["Dockge<br/>stack management"]
            samba["Samba<br/>file shares (planned)"]
            kuma["Uptime Kuma + Scrutiny<br/>alerts (planned)"]
        end
        dev["dev VM (planned)<br/>Python, JupyterLab,<br/>PlatformIO, VS Code Remote-SSH"]
        zfs[("ZFS mirror 'tank' (planned)<br/>2 × 12 TB: media, photos, backups")]
        dh --> zfs
        dev --> zfs
    end

    repo -- "git pull to deploy" --> dh
    devices -- "LAN or Tailscale" --> host
```

## current HW

**repurposed SFX gaming PC, no GPU** (in service since 11/12/26). full details and the retired HP specs are in [docs/hardware.md](docs/hardware.md).

| Part    | Installed                 | Notes                                            |
| ------- | ------------------------- | ------------------------------------------------ |
| CPU     | Intel Core i7-12700K      | 12 cores / 20 threads, UHD 770 iGPU w/ Quick Sync |
| RAM     | 32 GB DDR5-6000           | room for several VMs                             |
| Storage | 1 TB NVMe SSD             | Proxmox + VMs                                    |
| PSU     | 650 W SFX                 | headroom for a GPU later                         |
| Case    | SSUPD Meshroom S v2       | fits 2 × 3.5" drives behind the motherboard      |
| Cooling | Arctic Liquid Freezer 240 AIO |                                              |

**to buy:** 2 × WD Red Plus 12 TB (WD120EFBX) for a ZFS mirror, 2 × 90° angled SATA cables, a SATA power cable

## network setup

see [docs/network.md](docs/network.md)

| setting      | val                                      |
| ------------ | ---------------------------------------- |
| proxmox host | `homelab.home`, `192.168.1.188/24`, web UI on `https://192.168.1.188:8006` |
| docker-host  | `192.168.1.190/24`                       |
| gateway/DNS  | `192.168.1.1` (Fios router)              |
| remote       | Tailscale on the host and on docker-host. no ports are forwarded on the router |
| connection   | ethernet only |

## progress so far

**phase 0: prep and hardware**
- [x] picked Proxmox VE as the base OS
- [x] inventoried the HP Pavilion 590
- [x] made the Proxmox bootable USB
- [x] swapped to the SFX PC instead of upgrading the HP
- [ ] buy 2 × WD Red Plus 12 TB, angled SATA cables and a SATA power cable
- [ ] install the drives

**phase 1: install**
- [x] fixed the BIOS clock
- [x] Proxmox VE 9 installed on the NVMe with a static IP
- [x] web UI reachable
- [x] BIOS updated, VT-x/VT-d on, Restore on AC Power Loss on

**phase 2: make it a real server**
- [x] no-subscription repo + updates
- [x] running headless in its permanent spot on wired ethernet
- [x] tailscale on the proxmox host
- [x] tailscale key expiry disabled for the host and docker-host
- [ ] reserve .188, .190 and .191 in the router
- [ ] admin user with SSH keys & SSH password login turned off
- [ ] check temperatures under load

**phase 3: services**
- [x] `docker-host` VM created (Ubuntu 24.04, 4 cores, 100 GB, static .190)
- [x] docker installed
- [x] tailscale on docker-host
- [x] jellyfin deployed and setup wizard finished
- [x] immich installed, admin set up, phone backup on
- [x] dockge installed, docker.sock mount fixed, deploying stacks from my phone works
- [x] took the `clean-docker` snapshot
- [x] raise docker-host RAM to 12 GB
- [ ] create the ZFS mirror `tank` and move `/srv/photos` and `/srv/media` onto it
- [ ] add real media and stream to the TV
- [ ] jellyfin hardware transcoding (iGPU passthrough)
- [x] samba file share
- [x] point samba at `/srv/media`
- [x] homepage dashboard
- [ ] kuma status page for the homepage widget

**phase 4: people**
- [ ] partner: tailscale invite, jellyfin + immich accounts
- [ ] family: jellyfin accounts, share docker-host in tailscale
- [ ] shared password vault with emergency access

**phase 5: life tools**
- [ ] Actual Budget + ntfy + daily notifier
- [ ] SimpleFIN bank sync
- [ ] Inbox Zero email sorter (label-only for the first week)

**phase 6: dev and ML**
- [x] `dev` VM (Python, JupyterLab, PlatformIO)
- [ ] connect from VS Code Remote-SSH

**phase 7: reliability and docs**
- [x] Uptime Kuma + Scrutiny monitoring
- [x] scrutiny collector cron on the host
- [ ] nightly proxmox backups & one restore tested
- [ ] off-site or offline copy of photos (3-2-1)
- [x] github repo with README
- [x] commit every compose file (never `.env`)
- [ ] commit the build log

## services

| service                   | where        | why                                             | status |
| ------------------------- | ------------ | ----------------------------------------------- | ------ |
| Tailscale                 | host + docker-host | remote access, no open ports              | **running** |
| Jellyfin                  | docker-host  | media streaming (`:8096`)                       | **running** (software transcoding for now) |
| Plex                      | docker-host  | for the TV, which has no jellyfin app (`:32400`, LAN only) | **running** |
| Immich                    | docker-host  | photo library with phone auto backup (`:2283`)  | **running** |
| Dockge                    | docker-host  | manage compose stacks from my phone             | **running** |
| Samba                     | docker-host  | network shares and PC backups                   | **running** |
| Uptime Kuma + Scrutiny    | docker-host  | service uptime alerts and disk SMART health     | **running** |
| Homepage                  | docker-host  | one dashboard for everything (`:3010`)          | **running** |
| Actual Budget + ntfy      | docker-host  | budgeting with a daily phone notification       | planned |
| Inbox Zero                | docker-host or new VM | email sorting                          | planned |
| JupyterLab + PlatformIO   | dev VM       | ML notebooks & my ESP32 project builds (`:8888`) | **running** |
| Portainer, Home Assistant, Gitea, a local LLM | tbd | extras once the basics are stable | later |

compose files live in [stacks/](stacks/). real secrets stay in `.env` files on the server only.

## roadblocks thus far

full write-ups are in [docs/runbooks/](docs/runbooks/), and the day-by-day notes are in [docs/build-log.md](docs/build-log.md)

| issue | cause | fix |
| ------- | ----- | --- |
| Installer aborted: `Unable to set up timer: out of range` | the BIOS clock had a badly wrong date (i hadn't used this pc since I bought it secondhand. it had the year set to 2177 lol) which broke the DHCP timers. | i set the date and time in the BIOS (F10) then reran the installer. luckily the cmos battery wasn't dead, which was what i was worried about. |
| installer pre filled an IPv6 address | the ISP hands out IPv6, and the installer picked it up | i entered a static IPV4 address in the LAN subnet by hand after pinging it to check it was free |
| `apt update` returned `401 Unauthorized` from `enterprise.proxmox.com` | a fresh install turns on the paid enterprise repos | I disabled the `pve` and `ceph-squid` enterprise repos and added the No-Subscription repo. |
| Proxmox was installed on the HP's only drive, a slow HDD | didn't check the drive type before installing (`lsblk` showed `ROTA 1`) | didn't build anything on it. swapped the whole machine for my old SFX PC and reinstalled on its NVMe with the same network settings |
| locked out of the new ubuntu VM | clicked through the installer's profile screen and forgot the creds | VM was empty so i reinstalled and wrote the creds down this time |
| `sudo: command not found` | i was SSH'd into the proxmox host, not the VM | `exit`, then SSH into docker-host (`192.168.1.190`) |
| docker `permission denied` on `docker.sock` | new group membership only applies to new logins | logged out and back in (or `newgrp docker`) |
| jellyfin `sent an invalid response` | browser used `https://` but jellyfin serves plain HTTP | used `http://<ip>:8096`. tailscale already encrypts the traffic |
| Jellyfin wizard: "error processing this request" when creating the user | likely a half-finished wizard from an earlier attempt | `docker compose down`, deleted the `config` and `cache` folders, `docker compose up -d`, redid the wizard in one sitting |

## repo layout

```
homelab/
├── README.md
├── docs/
│   ├── hardware.md        # inventory and upgrade log
│   ├── network.md         # IPs, hostnames, Tailscale
│   ├── build-log.md       # day-by-day setup log
│   └── runbooks/          # "how I fixed X" notes
├── proxmox/
│   └── vms.md             # VM specs (cores, RAM, disks)
├── stacks/                # one folder per Docker Compose stack
│   ├── dockge/
│   ├── homepage/
│   ├── immich/
│   ├── jellyfin/
│   ├── plex/
│   ├── samba/
│   ├── scrutiny/
│   └── uptimekuma/
└── .gitignore             # ignores .env and data folders
```
