# network

LAN is `192.168.1.0/24` behind the Fios router. everything is wired ethernet; proxmox can't bridge VM traffic over Wi-Fi.

| machine       | hostname       | LAN IP              | access |
| ------------- | -------------- | ------------------- | ------ |
| router        |                | `192.168.1.1`       | gateway + DNS |
| proxmox host  | `homelab.home` | `192.168.1.188/24`  | `https://192.168.1.188:8006` |
| docker-host (VM 100) | `docker-host` | `192.168.1.190/24` | SSH, services below |
| dev (VM 101)  | `dev`          | `192.168.1.191/24`  | SSH, JupyterLab `http://192.168.1.191:8888` |

all three IPs are set statically on the machines. **todo:** reserve .188, .190 and .191 in the router's DHCP settings (pointed at the new hardware's MAC).

## services on docker-host

| service  | port   | URL |
| -------- | ------ | --- |
| Jellyfin | `8096` | `http://192.168.1.190:8096` |
| Plex     | `32400` | `http://192.168.1.190:32400/web` (host network, LAN only) |
| Immich   | `2283` | `http://192.168.1.190:2283` |
| Dockge   | `5001` | `http://192.168.1.190:5001` |
| Samba    | `445`  | `\\192.168.1.190\shared` |
| Uptime Kuma | `3001` | `http://192.168.1.190:3001` |
| Scrutiny | `8080` | `http://192.168.1.190:8080` |
| Homepage | `3010` | `http://192.168.1.190:3010` |

proxmox is `https://`, but most self-hosted apps are plain `http://` unless a reverse proxy adds HTTPS.

## remote access

- Tailscale on the proxmox host and inside docker-host. no ports are forwarded on the router.
- key expiry is disabled for both machines.
- remotely, use each machine's `100.x` Tailscale IP from the Tailscale admin console in place of the LAN IP.
- to SSH into docker-host from outside the house, jump through the host:
  ```
  ssh -J root@<proxmox-tailscale-ip> <user>@192.168.1.190
  ```
