# my homelab!

> **update 11/17/26:** the lab moved off the HP and onto my old SFX PC (i7-12700K, 32 GB DDR5, 1 TB NVMe) on 11/12, since the HP's only drive turned out to be a slow HDD. Proxmox is reinstalled on the NVMe with the same network settings. the `docker-host` VM is up with Docker, and Jellyfin is deployed. Immich is in progress. next steps are storage drives, backups, and the dev VM.

currently, this is an HP office PC turned into a Proxmox VE server, with intent to upgrade hardware. The plan is one host running two VMs, one being a Docker host for services, the other being a dev box for ML and embedded work. this repo exists for a few main reasons: to track everything in the lab, to contain every upgrade, change, and/or issue I've ran into, and to allow the whole lab to be rebuilt if need be

> **status as of 11/4/26:** Proxmox is installed and the server is running headless. web UI is working on LAN and remotely via Tailscale. my next steps are to move the install from the HDD to a new NVMe SSD and to add more RAM.

## target architecture..

*updated 11/17/26: new host, and Tailscale now runs on docker-host too*

```mermaid
flowchart TB
    repo["GitHub: homelab repo<br/>compose files, configs, docs"]
    devices["Your devices<br/>phone, laptop, TV"]

    subgraph host["SFX PC (i7-12700K) · Proxmox VE"]
        direction TB
        subgraph dh["docker-host VM (Ubuntu + Docker Compose)"]
            jellyfin["Jellyfin<br/>music, TV, movies"]
            immich["Immich<br/>photo library"]
            samba["Samba<br/>file shares"]
            kuma["Uptime Kuma + Scrutiny<br/>service and disk alerts"]
        end
        dev["dev VM<br/>Python, JupyterLab,<br/>PlatformIO, VS Code Remote-SSH"]
        zfs[("ZFS pool on HDDs<br/>media, photos, backups")]
        dh --> zfs
        dev --> zfs
    end

    repo -- "git pull to deploy" --> dh
    devices -- "LAN or Tailscale" --> host
```

## current HW

**repurposed SFX PC, no GPU** (in service since 11/12/26)

| Part    | Installed                 | Notes                                               |
| ------- | ------------------------- | --------------------------------------------------- |
| CPU     | Intel Core i7-12700K      | 12 cores / 20 threads, UHD 770 with Quick Sync      |
| RAM     | 32 GB DDR5-6000           | room for several VMs                                |
| Storage | 1 TB NVMe SSD             | Proxmox + VMs. media and photo drives still to add  |
| PSU     | 650 W SFX                 | headroom for a GPU later                            |
| Case    | SSUPD Meshroom S V2       | tight on 3.5" drive space                           |
| Cooling | Arctic Liquid Freezer 240 |                                                     |
| Network | Gigabit ethernet          | wired only                                          |

**upgrades planned:** two matching CMR hard drives as a ZFS mirror for media, photos, and backups

### previous HW (retired 11/12/26)

**HP Pavilion Desktop 590-p0xxx** (mini tower)

| Part      | Installed                                   | Upgrade room                                              |
| --------- | ------------------------------------------- | --------------------------------------------------------- |
| CPU       | Intel Core i3-8100 (4 cores, UHD 630 with Quick Sync) | LGA1151, H370 chipset: 8th/9th-gen i5/i7        |
| RAM       | 8 GB DDR4 (1 stick)                         | 2 slots, 32 GB max                                        |
| Storage   | 1 TB HDD (Proxmox was on it)                | Free M.2 2280 (NVMe), free 2.5" bay, 5.25" bay            |
| Expansion | None                                        | PCIe x16 and PCIe x1, both free                           |
| Network   | Gigabit ethernet                            | Wi-Fi card in M.2 2230 (Proxmox doesn't use it)           |
| PSU       | 180 W or 310 W (label never checked)        | Decides whether a slot-powered GPU will fit               |

~~**upgrades OTW:** 1 TB NVMe SSD, a second 8 GB DDR4 stick~~ (not needed, swapped the whole machine instead)

## network setup

| setting      | val                                      |
| ------------ | ---------------------------------------- |
| host         | `pve.home.arpa`, static IPv4 on the LAN  |
| management   | Proxmox web UI on port `8006`            |
| remote       | Tailscale on the Proxmox host. no ports are forwarded on the router |
| connection   | ethernet only |

**added 11/17/26:**

| setting      | val                                      |
| ------------ | ---------------------------------------- |
| docker-host  | VM 100, Ubuntu Server 24.04, static IPv4 on the LAN (4 cores, 8 GB RAM, 100 GB disk) |
| services     | Jellyfin on port `8096`, Immich on port `2283` |
| remote       | Tailscale on docker-host too, so services are reachable away from home |

## progress so far

- [x] hardware inventory
- [x] Proxmox VE 9 installed with a static IP & web UI reachable
- [x] changed to the no-subscription update repo and updated
- [x] running headless in its permanent physical spot in my apt
- [x] tailscale remote access working
- [x] ~~NVMe and RAM upgrade &~~ Proxmox reinstalled on the drive (11/12, on the new machine's NVMe)
- [ ] check bios is updated, VT-x/VT-d on, and After Power Loss is On
- [ ] check servers IP is reserved in my routers DHCP settings
- [ ] admin user with SSH keys & SSH password login turned off
- [ ] check temperatures under load
- [x] `docker-host` VM up with Docker installed (11/13)
- [ ] ZFS pool created and mounted
- [ ] jellyfin streaming to the tv (deployed and set up 11/17, no media on it yet)
- [ ] phone photos backing up to immich (in progress)
- [ ] `dev` VM reachable from vscode
- [ ] monitoring and nightly backups running & one restore tested

**added 11/17/26:**

- [ ] turn off Tailscale key expiry for the server and the VM
- [ ] buy and install storage drives
- [ ] jellyfin hardware transcoding (iGPU passthrough to the VM)

## planned services 


| order | service                   | where        | why                                             |
| ----- | ------------------------- | ------------ | ----------------------------------------------- |
| 1     | Tailscale                 | Proxmox host | remote access                    (**done**)     |
| 2     | Samba                     | docker-host  | network shares and PC backups                   |
| 3     | Jellyfin                  | docker-host  | media streaming w transcoding    (**done 11/17**, software transcoding for now) |
| 4     | Immich                    | docker-host  | photo library with phone auto backup (**in progress**) |
| 5     | Uptime Kuma + Scrutiny    | docker-host  | service uptime alerts and disk SMART health     |
| 6     | JupyterLab + PlatformIO   | dev VM       | ML notebooks & my ESP32 project builds over USB passthrough |
| Later | Portainer, Home Assistant, Gitea, a local LLM | tbd | extras once the basics are stable |

## roadblocks thus far

full write-ups will go in `docs/runbooks/` later

| issue | cause | fix |
| ------- | ----- | --- |
| Installer aborted: `Unable to set up timer: out of range` | the BIOS clock had a badly wrong date (i hadn't used this pc since I bought it secondhand. it had the year set to 2177 lol) which broke the DHCP timers. | i set the date and time in the BIOS (F10) then reran the installer. luckily the cmos battery wasn't dead, which was what i was worried about. |
| installer pre filled an IPv6 address | the ISP hands out IPv6, and the installer picked it up | i entered a static IPV4 address in the LAN subnet by hand after pinging it to check it was free |
| `apt update` returned `401 Unauthorized` from `enterprise.proxmox.com` | a fresh install turns on the paid enterprise repos | I disabled the `pve` and `ceph-squid` enterprise repos and added the No-Subscription repo. |

**added 11/17/26:**

| issue | cause | fix |
| ------- | ----- | --- |
| Proxmox was installed on the HP's only drive, a slow HDD | didn't check the drive type before installing (`lsblk` showed `ROTA 1`) | didn't build anything on it. swapped the whole machine for my old SFX PC and reinstalled on its NVMe with the same network settings |
| locked out of the new Ubuntu VM | clicked through the installer's Profile screen and forgot the login | the VM was empty, so i deleted it and reinstalled, writing the credentials down this time |
| `sudo: command not found` | i had SSH'd into the Proxmox host instead of the VM. Proxmox runs as root and has no `sudo` | `exit`, then SSH to the VM. check the prompt first: `root@...` is the hypervisor, `user@docker-host` is the VM |
| docker `permission denied` on `docker.sock` | new `docker` group membership only applies to new login sessions | logged out and back in |
| browser: "sent an invalid response" opening Jellyfin | the browser used `https://` but Jellyfin serves plain HTTP on `8096` | typed the full `http://` address. Tailscale already encrypts the traffic |
| Jellyfin wizard: "error processing this request" when creating the user | likely a half-finished wizard from an earlier attempt | `docker compose down`, deleted the `config` and `cache` folders, `docker compose up -d`, redid the wizard in one sitting |

## planned repo layout 

```
homelab/
├── README.md
├── docs/
│   ├── hardware.md        # inventory and upgrade log
│   ├── network.md         # IPs, Tailscale names
│   └── runbooks/          # "how I fixed X" notes
├── proxmox/
│   └── vms.md             # VM specs (cores, RAM, disks)
├── stacks/                # one folder per Docker Compose stack
│   ├── samba/compose.yml
│   ├── jellyfin/compose.yml
│   ├── immich/compose.yml
│   └── monitoring/compose.yml
├── scripts/               # setup and backup scripts
├── .env.example           # variable names, no real values
└── .gitignore             # ignores .env and data folders
```
