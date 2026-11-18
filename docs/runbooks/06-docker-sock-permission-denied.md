# docker "permission denied" on docker.sock

- **when:** 2026-11-13, right after `sudo usermod -aG docker $USER`.
- **symptom:** `docker run hello-world` failed with `permission denied while trying to connect to the docker API at unix:///var/run/docker.sock`.
- **cause:** a new group membership only applies to new login sessions.
- **fix:** log out and SSH back in (or `newgrp docker`), then rerun.
