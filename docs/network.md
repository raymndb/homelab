# network

LAN is `192.168.1.0/24` behind the Fios router. everything is wired ethernet; proxmox can't bridge VM traffic over Wi-Fi.

| machine       | hostname       | LAN IP              | access |
| ------------- | -------------- | ------------------- | ------ |
| router        |                | `192.168.1.1`       | gateway + DNS |
| proxmox host  | `homelab.home` | `192.168.1.188/24`  | `https://192.168.1.188:8006` |
| docker-host (VM 100) | `docker-host` | `192.168.1.190/24` | SSH, services below |
| dev (VM 101)  | `dev`          | `192.168.1.191/24`  | SSH, services below |

all three IPs are set statically on the machines. **todo:** reserve .188, .190 and .191 in the router's DHCP settings (pointed at the new hardware's MAC).

## services on docker-host

| service  | port   | URL |
| -------- | ------ | --- |
| Jellyfin | `8096` | `http://192.168.1.190:8096` |
| Navidrome | `4533` | `http://192.168.1.190:4533` |
| Immich   | `2283` | `http://192.168.1.190:2283` |
| Dockge   | `5001` | `http://192.168.1.190:5001` |
| Samba    | `445`  | `\\192.168.1.190\shared` |
| Uptime Kuma | `3001` | `http://192.168.1.190:3001` |
| Scrutiny | `8080` | `http://192.168.1.190:8080` |
| Homepage | `3010` | `http://192.168.1.190:3010` |
| ntfy     | `8090` | `http://192.168.1.190:8090` |

## services on dev

| service  | port   | URL |
| -------- | ------ | --- |
| JupyterLab | `8888` | `http://192.168.1.191:8888` |
| NetBox   | `8000` | `http://192.168.1.191:8000` |

proxmox is `https://`, but most self-hosted apps are plain `http://` unless a reverse proxy adds HTTPS.

## remote access

- Tailscale on the proxmox host and inside both VMs. no ports are forwarded on the router.
- key expiry is disabled for the proxmox host and docker-host.
- remotely, use each machine's `100.x` Tailscale IP from the Tailscale admin console in place of the LAN IP.
- SSH works the same way: `ssh <user>@<tailscale-ip>`, no jump host needed.
