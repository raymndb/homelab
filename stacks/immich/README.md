# immich

photo library with phone auto-backup. web UI on `http://192.168.1.190:2283`.

uses the **official** `docker-compose.yml` and `example.env` from the Immich releases page, downloaded into `~/homelab/stacks/immich` on docker-host. the compose file is used as-is; all local settings live in `.env` (never committed). see [.env.example](.env.example) for the values i changed.

```
cd ~/homelab/stacks/immich && docker compose up -d
```

notes:
- immich needs at least 6 GB RAM on the VM.
- `UPLOAD_LOCATION=/srv/photos` is a single copy on the NVMe until the ZFS mirror exists, so phone cloud backup stays on for now.
- use only letters and numbers in `DB_PASSWORD`.
