# unkernel-fun · `ux`, the app explorer for unkernel

`ux` is a terminal catalog of Linux programs for [unkernel](https://unkernel.dev),
the real Linux kernel compiled to WebAssembly and running in a browser tab.
Type `ux` and you get a full-screen ASCII interface: categories on the left,
programs on the right, details below. Press Enter to run a program. If it
isn't installed, `ux` installs it with `apk` (Alpine) or `apt` (Debian) first.

It also includes a **network diagnostics suite designed for unkernel's
network**. Classic `ping` and `traceroute` mostly fail inside the browser, so
`ux` measures things in ways that work there.

```
 ▣ ux · unkernel app explorer               Alpine Linux v3.24  net: online 41 ms via proxy
┌─ Categories ───────┐ ┌─ Network Diagnostics ─────────────────────────────────────────┐
│ 1 Network Diag  16 │ │ ★ Network overview     Interfaces, addresses, gate… built-in  │
│ 2 Network Tools 17 │ │ ★ Connectivity check   One-shot health check: gate… built-in  │
│ 3 Games         14 │ │ ★ Ping (TCP/TLS)       Latency and loss to any hos… built-in  │
│ 4 System         7 │ │ ★ Traceroute           Shows your local path (VM, … built-in  │
│ 5 Files & Edit   7 │ │ ★ DNS lookup           Real DNS answers (A, AAAA, … built-in  │
│ ...                │ │ ...                                                           │
└────────────────────┘ └───────────────────────────────────────────────────────────────┘
┌─ Details ─────────────────────────────────────────────────────────────────────────────┐
│ Traceroute  built in                                                                  │
│ Shows your local path (VM, gateway, Wisp proxy, target) then a real hop-by-hop ...    │
│ $ ux trace                                                                            │
└───────────────────────────────────────────────────────────────────────────────────────┘
 Enter run   / search   Tab pane   i install   ? help   q quit
```

## Install (inside unkernel)

Open the Terminal on unkernel.dev and paste:

```sh
curl -fsSL https://raw.githubusercontent.com/davidgeller/unkernel-fun/main/install.sh | sh
```

The installer adds `python3` if needed (about 3 seconds on unkernel), puts
`ux` and an `apps` alias in `/usr/local/bin`, and opens the catalog. After
that, type `ux`. Your unkernel disk is saved in the browser, so it stays
installed across reloads.

> The raw.githubusercontent.com URL only works while this repository is
> **public**. To host it somewhere else, serve `install.sh` and `ux` from any
> HTTPS URL and set `UX_URL` to the `ux` URL (`UX_URL=https://… sh install.sh`).
> A short domain makes the one-liner even shorter: `curl -sL ux.example | sh`.

Requirements: Alpine (the default) or Debian, and Python 3.8+ with curses.
`ux` uses only the standard library and is a single file.

## Keys

| Key | Action |
| --- | --- |
| ↑ ↓ / j k | move |
| ← → / h l | switch pane; on narrow screens, switch category |
| 1–9 | jump to category |
| Enter | run (offers to install first) |
| i | install without running |
| / | search every category · Esc clears |
| r | rescan installed programs |
| mouse | click to select, click again to run |
| ? | help · q quit |

The layout adapts down to 40×12, so it works on phones.

## How unkernel's network works

On unkernel.dev, the guest uses Linux's real TCP/IP stack, but the browser
can't open raw sockets. Every TCP connection is carried over a WebSocket to a
[Wisp](https://github.com/MercuryWorkshop/wisp-protocol) proxy. From the
unkernel README's *Known limits*:

- **No ICMP beyond the gateway.** `ping 8.8.8.8` gets no reply.
- **No UDP beyond DHCP and DNS.** `dig @1.1.1.1` and traceroute's UDP probes fail.
- **Placeholder DNS.** Every name resolves to an address in `198.18.0.0/15`,
  and the proxy resolves the real name when you connect.
- **No IPv6, no inbound connections.**

How `ux` works around each limit:

| Normal tool | Why it fails in unkernel | What `ux` does |
| --- | --- | --- |
| `ping` | ICMP stops at the gateway | **`ux ping`** times a TLS handshake (port 443) or an HTTP request (port 80). Both need a real round trip to the far end, unlike a bare TCP connect, which the local stack may answer itself. Reports min/avg/max/mdev and loss. `--icmp` uses the real ping (gateway only). |
| `traceroute`, `mtr` | TTLs and ICMP never cross the WebSocket proxy | **`ux trace`** shows the path it can see (VM → gateway → Wisp proxy → target, with timings). It then runs a **real traceroute or mtr from a [Globalping](https://globalping.io) probe** (`--from Seattle`, `--from Germany`, `--from AS13335`). |
| `dig`, `nslookup` | The local resolver gives placeholders, and UDP/53 is blocked | **`ux dns`** queries DNS-over-HTTPS (Cloudflare, falling back to Google) and also shows the local resolver's placeholder. |
| "ping from everywhere" | n/a | **`ux world ping 1.1.1.1 --from Europe --limit 5`** runs ICMP from several probes and shows a table. Also supports `traceroute`, `mtr`, `dns`, `http`. |
| `curl -w` | works | **`ux http URL`** draws a waterfall: DNS, connect, TLS, server wait, download. Shows headers and follows redirects. |
| `openssl s_client` | works | **`ux tls host`** shows the certificate, issuer, names, an expiry countdown with a lifetime bar, protocol, cipher and ALPN. |
| `nmap -sT` | works, but the proxy can make closed ports look open | **`ux scan host -p 1-1024`** runs a threaded connect scan, grabs banners, and warns when the proxy seems to answer for the target. |
| speedtest | works | **`ux speed`**: latency, jitter, download and upload, measured against speed.cloudflare.com. |
| `whois` | works (TCP/43) | **`ux whois`** follows registry referrals and summarizes the record (`--full` for all of it). |
| `ip`, `netstat`, `ifstat` | work | **`ux info`**, **`ux conns`**, **`ux ifstat`** (live sparklines), **`ux check`** (health check with latency bars), **`ux myip`** (shows the *proxy's* public IP), **`ux ipcalc`**. |

Every tool runs from the catalog (with a small form for its arguments) or
directly from the shell:

```sh
ux check
ux ping github.com -c 10
ux trace example.com --from Tokyo
ux trace example.com --mtr
ux dns example.com -t MX -t TXT
ux http https://example.com
ux tls example.com
ux scan scanme.nmap.org
ux speed --mb 25
ux game snake
ux --help
```

Globalping is a free public service with an hourly limit per IP address.
Everyone using the same unkernel proxy shares that limit, so `ux` reports
rate limiting clearly instead of failing silently.

## Catalog

| Category | What's in it |
| --- | --- |
| Network Diagnostics | the 16 built-in tools above |
| Network Tools | curl, nmap, dig, netcat, socat, ssh, tcpdump, iperf3, mtr, traceroute, whois, httpie, iftop, nload, openssl, lynx, w3m |
| Games | built in: **Snake**, **Mines**, **Merge** (sliding tiles). From packages: nethack, bastet, nsnake, ninvaders, moon-buggy, greed, nudoku, frotz, angband, crawl, bsd-games |
| System | htop, btop, fastfetch, ncdu, lsof, strace, tmux |
| Files & Editors | mc, nnn, ranger, nano, micro, vim, emacs |
| Dev & Languages | python3, node, git, gcc, lua, sqlite3, jq |
| Fun & Toys | cmatrix, sl, figlet, cowsay, fortune, asciiquarium |
| Chat & Web | irssi, weechat, newsboat, aria2 |

Each package entry lists its Alpine and Debian package names. A package that
doesn't exist for your distro shows as `n/a`. If an install fails (some
packages live only in Alpine's `testing` repository), `ux` tells you and
returns to the catalog.

### Adding your own apps

Create `~/.config/ux/catalog.json`:

```json
{
  "categories": [
    {
      "name": "My Stuff",
      "desc": "Things I use",
      "items": [
        {"name": "btop", "desc": "Pretty monitor", "apk": "btop", "apt": "btop"},
        {"name": "dig MX", "desc": "Mail servers", "apk": "bind-tools", "bin": "dig",
         "cmd": ["dig", "+short", "MX"], "args": [["Domain", "example.com", ""]], "pause": true}
      ]
    }
  ]
}
```

`args` entries are `[label, default, flag]`. If `flag` is `""`, the value is
split like shell words. If `flag` is `null`, the value is passed as one
argument. A flag such as `"-p"` passes `-p VALUE`. Items added to an existing
category name are appended to it.

## Development

```sh
python3 -m unittest discover tests     # offline tests (network calls are mocked)
./ux                                   # works on any Linux, not only unkernel
```

Files: `ux` (the whole app), `install.sh`, `tests/test_ux.py`.
