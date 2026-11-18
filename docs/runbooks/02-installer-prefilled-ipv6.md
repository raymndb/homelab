# installer pre-filled an IPv6 address

- **when:** 2026-11-04, on the Management Network Configuration screen.
- **symptom:** the IP Address (CIDR) field showed a long IPv6 address (`2600:4040:…`) instead of a `192.168.x.x` IPv4 address.
- **cause:** the ISP hands out IPv6 addresses, and the installer picked that up instead of an IPv4 one.
- **fix:** ran `ipconfig` on my main PC to find the LAN subnet and gateway (`192.168.1.1`), pinged `.188` to make sure nothing answered, then entered `192.168.1.188/24` by hand with the router as gateway and DNS.
- **lesson:** use a short, memorable IPv4 address for the management interface. easier to type, bookmark and reserve in the router.
