# build log

a running record of building my Proxmox VE homelab: what i did, what broke, and how i fixed it. problems are written up in [runbooks/](runbooks/).

## 2026-11-02: planning and placement

1. picked **Proxmox VE** as the base OS, with Docker VMs on top.
2. checked networking: proxmox needs **wired ethernet**. it can't bridge VM traffic over Wi-Fi, and the installer auto-configures from a wired DHCP lease.
3. the ethernet drop is in another room, so the plan was to install there, note the IP, shut down cleanly, and move the PC. the static IP carries over since it's the same LAN.
4. picked a drawer for its permanent spot, front and back open for airflow (front intake, rear exhaust).

## 2026-11-04: bootable USB and first install

1. downloaded the Proxmox VE ISO and flashed it to a USB drive (balenaEtcher, or Rufus in **DD Image** mode).
2. plugged in ethernet, booted from USB, started the graphical installer.
3. installer aborted with `Unable to set up timer: out of range` ([runbook](runbooks/01-installer-timer-out-of-range.md)). fixed the BIOS clock and reran it.
4. management network screen: picked the wired NIC, set an FQDN hostname, and replaced the pre-filled IPv6 address with a static IPv4 ([runbook](runbooks/02-installer-prefilled-ipv6.md)).

   | setting | value |
   | ------- | ----- |
   | IP (CIDR) | `192.168.1.188/24` |
   | gateway | `192.168.1.1` |
   | DNS | `192.168.1.1` |
   | web UI | `https://192.168.1.188:8006` |

5. install finished; logged into the web UI from my laptop. headless from here on.
6. switched to the no-subscription repo and updated ([runbook](runbooks/03-enterprise-repo-401.md)).
7. shut down from the web UI, moved it to the drawer (ethernet first, then power). web UI came straight back at the same IP.
8. installed Tailscale on the host (`curl -fsSL https://tailscale.com/install.sh | sh`, then `tailscale up`) + the app on my laptop and phone. web UI loads remotely over the host's Tailscale IP. no port forwarding.
9. drive check: `lsblk -d -o name,rota,size,model` showed `ROTA 1`, so proxmox was on a spinning HDD. didn't build anything on it.

## 2026-11-12: current hardware

1. moved to my old SFX PC (i7-12700K, 32 GB DDR5, 1 TB NVMe).
2. fresh proxmox install on the NVMe with the same settings: `homelab.home`, `192.168.1.188/24`, gateway/DNS `192.168.1.1`.
3. moved it to the drawer on wired ethernet; web UI came back at the same address.
4. redid on the new machine: no-subscription repo, Tailscale (deleted the old `homelab` entry first, new 100.x IP), key expiry off, BIOS Restore on AC Power Loss.

## 2026-11-13: docker-host VM and Docker

1. downloaded the Ubuntu Server 24.04 LTS ISO into proxmox (local → ISO Images → Download from URL).
2. created VM 100 `docker-host`: 4 cores (type host), 8 GB RAM, 100 GB disk (Discard + SSD emulation), QEMU agent on.
3. installed ubuntu with a static IPv4 (ens18 → Edit IPv4 → Manual: `192.168.1.190/24`, gateway/DNS `192.168.1.1`). the first install got redone ([runbook](runbooks/04-locked-out-of-ubuntu-vm.md)).
4. SSH'd in from my laptop, installed updates, `qemu-guest-agent` and Docker (get.docker.com script). first tried it on the proxmox host by accident ([runbook](runbooks/05-sudo-command-not-found.md)).
5. added my user to the `docker` group; needed a fresh login before it worked ([runbook](runbooks/06-docker-sock-permission-denied.md)).
6. **jellyfin deployed:** created `/srv/media/{movies,tv,music}` and [stacks/jellyfin/compose.yml](../stacks/jellyfin/compose.yml), then `docker compose up -d`.
7. installed Tailscale inside docker-host too so jellyfin is reachable remotely ([runbook](runbooks/07-jellyfin-invalid-response.md)). hardware transcoding (iGPU passthrough) is deferred; the 12700K transcodes in software for now.

## 2026-11-17: jellyfin finished, immich + dockge

1. jellyfin's setup wizard errored at the create-user step ("There was an error processing this request"). likely a half-finished wizard from an earlier remote attempt. resetting the `config` and `cache` folders fixed it and the wizard completed.
2. **immich:** downloaded the official `docker-compose.yml` and `example.env` into `~/homelab/stacks/immich`, set `UPLOAD_LOCATION=/srv/photos`, a letters-and-numbers `DB_PASSWORD`, and `TZ=America/New_York`, then `docker compose up -d`. web UI on port 2283; the phone app backs up over Tailscale. reset the admin password, logged in on my phone, turned on backup.
3. until the hard drives and backups exist, photos have a single copy on the NVMe, so phone cloud backup stays on.
4. **dockge:** installed for managing stacks from my phone. fixed its `docker.sock` mount so jellyfin and immich show up in it, reset the dockge password, and deploying new stacks from my phone works.
5. took the `clean-docker` snapshot of docker-host.

## 2026-11-20: dashboard, monitoring, dev VM

1. by now Samba, Uptime Kuma and Scrutiny were running too. scrutiny's dashboard stayed empty until i switched to the `latest-omnibus` image; the older one couldn't identify NVMe drives.
2. scrutiny's collector runs on the proxmox host every 15 minutes from cron.
3. **homepage:** deployed on `:3010` with LAN and Tailscale tiles for each service.
4. raised docker-host to 12 GB RAM.
5. **dev VM:** built VM 101 from the Ubuntu 24.04 cloud image (6 cores, 10 GB RAM, 100 GB disk) with Python, PlatformIO and JupyterLab. snapshot `clean-dev`.

## 2026-11-26: samba and the ESP32 project

1. moved my ESP32 project onto the dev VM, edited over VS Code Remote-SSH.
2. pointed samba at `/srv/media` so files i copy over show up in jellyfin.
3. fixed immich's timezone. `.env` changes need `docker compose up -d`, a restart keeps the old environment.

## 2026-11-28: more storage, jellyfin on the TV

1. ubuntu's installer had only given `/` half of docker-host's disk. grew it with `lvextend -r -l +100%FREE /dev/ubuntu-vg/ubuntu-lv`.
2. added a 400 GB virtual disk for `/srv/media` so movies can't fill up `/`.
3. tried plex for the fire tv, but it never connected: the router's DNS won't resolve `plex.direct`. removed it and used the astra app, which is a jellyfin client.

## 2026-11-29: temps

1. load tested the host: 25°C idle, 63°C peak on all 20 threads.

## december 2026: ntfy and NetBox

1. **ntfy:** running on docker-host (`:8090`) for phone notifications, plus a small relay that polls my own app, so nothing is exposed to the internet.
2. **NetBox:** running on the dev VM (`:8000`) in Docker.
3. Tailscale on the dev VM too.

## 2026-12-28: a disk for photos

1. added a 400 GB virtual disk for `/srv/photos` and moved immich onto it, so there's room for my google photos library.
2. still one copy on the NVMe, so cloud backup stays on until there's a second one.

## 2026-12-28: navidrome

1. **navidrome:** running on docker-host (`:4533`), a spotify stand-in with an account per person.
2. wrote `import_playlists.py`, which rebuilds spotify playlists from CSV exports using the songs i have.
3. last.fm needs a key, and new ones need a month of last.fm pro since december.

## decisions

| decision | choice | why |
| -------- | ------ | --- |
| base OS  | Proxmox VE | VMs and containers side by side, snapshots, ZFS |
| network  | wired ethernet only | proxmox bridges can't run over Wi-Fi |
| location | drawer, front and back open | out of the way; front-to-back airflow |
| remote access | Tailscale | no ports opened on the router |
| storage  | 2 × WD Red Plus 12 TB, ZFS mirror | quiet, CMR, full second copy |
