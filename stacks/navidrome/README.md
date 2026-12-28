# navidrome

my own spotify (`:4533`). plays what's in `/srv/media/music`, one account per person, each with their own playlists and last.fm

it only plays files i have. moving a playlist over moves the list, not the songs

## setup

1. on docker-host, in `~/homelab/stacks/navidrome`: `mkdir -p data backups && docker compose up -d`
2. open `http://192.168.1.190:4533` right away. the first account made there is the admin
3. add music with samba, in `\\192.168.1.190\shared\music`. best as `artist/album/song`. it shows up within seconds

## last.fm

1. get a key at https://www.last.fm/api/account/create. an old key works. a new one needs last.fm pro since dec 2026, but it keeps scrobbling after pro ends, so one month is enough
2. `cp .env.example .env`, fill in the key and secret, `docker compose up -d`
3. each person: personal settings → scrobble to last.fm. free last.fm accounts are fine

no pro: ListenBrainz is free and needs no key, just each person's token in the same settings page

## playlists from spotify

1. export them as CSV at https://exportify.app and put the files on docker-host
2. `python3 import_playlists.py --user ray --dry-run *.csv` shows how many songs match
3. run it without `--dry-run` to make the playlists

songs i don't have go in `missing-<user>.csv`, which works as a shopping list. after adding music, run it again: it fills the gaps and keeps songs added by hand. songs removed by hand come back

for someone else's playlists, use their `--user` and password

## family

1. settings → users → + in the web UI, not as admin
2. share docker-host with them in Tailscale, same as for jellyfin
3. they use `http://100.70.69.42:4533` in a browser, or in a phone app that speaks subsonic: Substreamer (iPhone, Android) or Amperfy (iPhone)

## restore

backs up accounts, playlists and plays to `backups/` at 4 am, keeps 7. not the music

`docker compose stop`, then `docker compose run --rm navidrome backup restore --backup-file /backups/<file>`, then `docker compose up -d`
