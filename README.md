# Genmon (Python port)

Genmon is a small network-service monitor. It runs a list of checks, appends
each result to a per-test history log, and draws a compact PNG graph of the
last day or so.

This directory contains a Python 3 port of the original Perl Genmon 0.01.
This version uses a JSON configuration file instead of XML.

## Requirements

- Python 3.9 or newer
- [Pillow](https://python-pillow.org/) for PNG graph generation
- [dnspython](https://www.dnspython.org/) for DNS checks with explicit
  nameservers

The checks themselves use only the Python standard library. `ping` uses the
operating system's `ping` command, so that must be installed (it normally is).

## Install

```sh
cd python

python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -e .
```

If you do not want to install the package, install the dependencies and run it
as a module instead:

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -r requirements.txt
python3 -m genmon --help
```

## Quick start

1. Copy the example configuration and edit it:

   ```sh
   cp config.example.json config.json
   $EDITOR config.json
   ```

2. Run one pass manually:

   ```sh
   genmon --config config.json --verbose
   ```

   Or, without installing the console script:

   ```sh
   python3 -m genmon --config config.json --verbose
   ```

3. Check the results:

   ```sh
   ls data/ images/
   cat data/ping_loopback.log
   ```

   Each test gets a log file such as `data/ping_loopback.log` and a graph
   such as `images/ping_loopback.png`.

4. Optionally generate the static HTML index:

   ```sh
   genmon-index --config config.json
   ```

   This writes `images/index.html`, which lists every test and shows its
   graph. Without the console script, use
   `python3 -m genmon.index --config config.json`.

5. Once it works, schedule it with cron (see below).

The example configuration contains placeholder hostnames, credentials and a
DNS IP address. Replace them with your own values before relying on the
results. The `dns_example` test uses a fixed A-record IP and will report down
if `example.com` resolves to a different address.

## Running every five minutes with cron

Yes. Genmon is designed as a **one-shot sampler**, not a daemon. Each run
performs every check once, appends the results to the logs, and redraws the
graphs. The original Perl version was intended to be run from cron in exactly
the same way. Running it every five minutes gives 288 samples per day, which
matches the default graph scale reasonably well.

Run it as the user that should own the data and image directories. Use
absolute paths in cron, because cron's working directory and `PATH` are
minimal. For example, if the code lives in `/opt/genmon/python` and the
configuration is `/etc/genmon/config.json`:

```cron
*/5 * * * * cd /opt/genmon/python && .venv/bin/genmon --config /etc/genmon/config.json
```

If you want to keep a log of warnings:

```cron
*/5 * * * * cd /opt/genmon/python && .venv/bin/genmon --config /etc/genmon/config.json >> /var/log/genmon.log 2>&1
```

Cron will normally email any output to the cron user. To suppress mail for a
successful run, either redirect output as above or set `MAILTO=""` in the
crontab. Do not use `--verbose` in cron unless you want one line per test
every five minutes.

A typical production configuration uses absolute directories so that the
cron job's working directory does not matter:

```json
{
  "settings": {
    "data_dir": "/var/lib/genmon/data",
    "image_dir": "/var/www/genmon/images",
    "proxy": null,
    "timeout": 10
  }
}
```

Genmon creates those directories if they do not exist, but the cron user must
be able to write to them or to their parent directory. Your web server also
needs read access to the image directory.

If you prefer systemd, the same command works from a timer. A minimal timer
that runs every five minutes:

```ini
# /etc/systemd/system/genmon.timer
[Unit]
Description=Run Genmon every five minutes

[Timer]
OnBootSec=1min
OnCalendar=*:0/5
Persistent=true

[Install]
WantedBy=timers.target
```

```ini
# /etc/systemd/system/genmon.service
[Unit]
Description=Genmon network checks

[Service]
Type=oneshot
User=genmon
WorkingDirectory=/opt/genmon/python
ExecStart=/opt/genmon/python/.venv/bin/genmon --config /etc/genmon/config.json
```

Then `systemctl enable --now genmon.timer`.

## Configuration

The configuration is a JSON object with three top-level sections:

```json
{
  "settings": {
    "data_dir": "data",
    "image_dir": "images",
    "proxy": null,
    "timeout": 10,
    "retention_seconds": 90000
  },
  "graph": {
    "width": 500,
    "height": 60,
    "minutes_per_pixel": 3
  },
  "tests": {
    "ping_gateway": {
      "type": "ping",
      "hostname": "192.168.1.1"
    }
  }
}
```

Relative paths in `settings` are resolved relative to the configuration file,
not the current working directory. This makes cron jobs easier to write. The
`--data-dir` and `--image-dir` command-line options also resolve relative to
the configuration file.

### `settings`

| Key | Default | Meaning |
| --- | --- | --- |
| `data_dir` | `data` | Directory for `<test>.log` history files |
| `image_dir` | `images` | Directory for `<test>.png` graphs |
| `proxy` | `null` | Proxy URL for HTTP checks, e.g. `http://proxy:8080`. If omitted or `null`, the usual `http_proxy`/`https_proxy` environment variables are used |
| `timeout` | `10` | Default network timeout in seconds, used when a test does not set its own `timeout` |
| `retention_seconds` | graph range | How much history to keep. Defaults to `width * minutes_per_pixel * 60` (90000 seconds with the default graph) |

### `graph`

| Key | Default | Meaning |
| --- | --- | --- |
| `width` | `500` | Image width in pixels |
| `height` | `60` | Image height in pixels |
| `minutes_per_pixel` | `3` | Horizontal scale. With 500 px and 3 min/px, the graph covers 25 hours |

The graph uses the same layout and colours as the Perl version. The newest
sample is on the left, and older samples extend to the right. Green means OK,
yellow means slow/warning, and red means down.

### `tests`

`tests` is an object keyed by test name. Test names may contain letters,
digits, `.`, `_` and `-`; they are used as filenames, so other characters are
rejected. Every test has a `type` and type-specific options. Options may be
written inline or nested under an `options` object:

```json
"ping_gateway": {
  "type": "ping",
  "hostname": "192.168.1.1",
  "timeout": 5
}
```

```json
"ping_gateway": {
  "type": "ping",
  "options": {
    "hostname": "192.168.1.1",
    "timeout": 5
  }
}
```

The two forms are equivalent. Do not define the same option in both places.

## Supported checks

Every check returns one of:

- `1` — OK (green)
- `-1` — slow or warning (yellow)
- `0` — down or failed (red)

A configuration error, an unknown test type, or an unexpected exception is
logged as a warning and recorded as `0`, so one broken test does not prevent
the others from running.

### `http`

Fetch a URL and check that it responds.

| Option | Required | Meaning |
| --- | --- | --- |
| `url` | yes | URL to fetch |
| `success` | no | `connect` (default) or `match` |
| `match` | with `match` | Case-insensitive regular expression searched in the response body |
| `timeout` | no | Per-test timeout |

```json
"web": {
  "type": "http",
  "url": "https://example.com/",
  "success": "match",
  "match": "Example Domain"
}
```

Redirects are followed. Only a 2xx response counts as success. `match` is a
regular expression, not a literal substring.

### `ftp`

Connect to an FTP server, optionally log in and check that paths exist.

| Option | Required | Meaning |
| --- | --- | --- |
| `hostname` | yes | FTP server |
| `port` | no | Default `21` |
| `username` | no | Username; login happens only if both username and password are present |
| `password` | no | Password |
| `exists`, `exists1`, ... | no | Paths to verify with `LIST` after logging in |

```json
"ftp": {
  "type": "ftp",
  "hostname": "ftp.example.com",
  "username": "anonymous",
  "password": "guest@example.com",
  "exists": "/pub"
}
```

### `smtp`

Connect to an SMTP server and optionally compare its banner domain.

| Option | Required | Meaning |
| --- | --- | --- |
| `hostname` | yes | SMTP server |
| `port` | no | Default `25` |
| `success` | no | `connect` (default) or `domain` |
| `domain` | with `domain` | Expected domain from the 220 greeting, case-insensitive |

```json
"smtp": {
  "type": "smtp",
  "hostname": "mail.example.com",
  "success": "domain",
  "domain": "mail.example.com"
}
```

### `pop3`

Connect to a POP3 server and optionally log in.

| Option | Required | Meaning |
| --- | --- | --- |
| `hostname` | yes | POP3 server |
| `port` | no | Default `110` |
| `success` | no | `connect` (default) or `login` |
| `username` | with `login` | Username |
| `password` | with `login` | Password |

```json
"pop3": {
  "type": "pop3",
  "hostname": "mail.example.com",
  "success": "login",
  "username": "user",
  "password": "password"
}
```

### `dns`

Query a DNS server, optionally checking an A record.

| Option | Required | Meaning |
| --- | --- | --- |
| `nameserver1`, `nameserver2`, ... | no | Nameservers to use. If omitted, the system resolver is used |
| `success` | no | `connect` (default) or `A-match` |
| `hostname` | with `A-match` | Name to look up |
| `ip` | with `A-match` | Expected IPv4 address |
| `timeout` | no | Per-test timeout |

```json
"dns": {
  "type": "dns",
  "nameserver1": "1.1.1.1",
  "success": "A-match",
  "hostname": "example.com",
  "ip": "93.184.215.14"
}
```

`connect` checks that the DNS server responds (it looks up
`www.google.com`). `A-match` requires at least one A record to equal `ip`.
Nameserver values may be IP addresses or hostnames.

### `ping`

Ping a host once with the platform's `ping` command.

| Option | Required | Meaning |
| --- | --- | --- |
| `hostname` | yes | Host to ping |
| `timeout` | no | Per-test timeout |

### `telnet`

Open a TCP connection. Despite the historical name, it does not speak the
Telnet protocol; it simply verifies that a port accepts connections.

| Option | Required | Meaning |
| --- | --- | --- |
| `hostname` | yes | Host to connect to |
| `port` | yes | TCP port |
| `timeout` | no | Per-test timeout |

```json
"tcp_ssh": {
  "type": "telnet",
  "hostname": "192.168.1.10",
  "port": 22
}
```

### `loadavg`

Compare the local system load average against thresholds.

| Option | Required | Meaning |
| --- | --- | --- |
| `red` | yes | Load at or above this value is down (`0`) |
| `yellow` | yes | Load at or above this value is slow (`-1`) |
| `load` | no | Which load average to use: `0` = 1 min, `1` = 5 min (default), `2` = 15 min |

```json
"loadavg": {
  "type": "loadavg",
  "red": 4,
  "yellow": 2,
  "load": 1
}
```

## Output files

For a test named `ping_gateway`:

- `data/ping_gateway.log` contains one sample per line, newest first:

  ```text
  1727356800:1
  1727356500:1
  1727356200:0
  ```

  The format is `unix_timestamp:value`. It is compatible with the original
  Perl logs.

- `images/ping_gateway.png` is the graph. It is safe to serve from a web
  server; files are replaced atomically so visitors do not see partial
  images.

The log keeps `retention_seconds` of history. By default that is the same
range as the graph (25 hours with the default settings). Older entries are
pruned on each run.

## Static HTML index

`genmon-index` writes a static page listing every configured test, its graph,
and its most recent status. It reads the same `config.json` and writes
`<image_dir>/index.html` by default:

```sh
genmon-index --config config.json
```

The page uses relative links, so it works when served directly from the image
directory. To write it somewhere else:

```sh
genmon-index --config config.json --output /var/www/genmon/index.html
```

Options:

| Option | Meaning |
| --- | --- |
| `-c`, `--config` | Configuration file, default `config.json` |
| `-o`, `--output` | Output HTML file, default `<image_dir>/index.html` |
| `-t`, `--title` | Page title, default `Genmon status` |
| `--version` | Print the version |

If you use the index page, run it after each Genmon run:

```cron
*/5 * * * * cd /opt/genmon/python && .venv/bin/genmon --config /etc/genmon/config.json && .venv/bin/genmon-index --config /etc/genmon/config.json
```

The page reads the latest entry from each test's log to show OK, Slow, Down,
or No data. Missing graphs are shown as “No graph yet” rather than as broken
images.

## Command-line options

```text
genmon [-c CONFIG] [--only NAME] [-v] [--debug] [--no-images]
       [--data-dir DIR] [--image-dir DIR] [--version]
```

| Option | Meaning |
| --- | --- |
| `-c`, `--config` | Configuration file, default `config.json` |
| `--only NAME` | Run only that test and print its result. Useful for debugging |
| `-v`, `--verbose` | Print `name : value` for every test |
| `--debug` | Show debug messages and tracebacks |
| `--no-images` | Update logs but do not write PNG graphs |
| `--data-dir` | Override `settings.data_dir` |
| `--image-dir` | Override `settings.image_dir` |
| `--version` | Print the version |

For example, to check a single HTTP test without touching the graphs:

```sh
genmon --config config.json --only http_example --no-images --debug
```

## Testing the port

The test suite uses only the standard library's `unittest`; it does not
contact the internet.

```sh
cd python
python3 -m unittest discover -s tests -v
```

Some tests are skipped automatically when Pillow is not installed.

## Differences from the Perl version

The behaviour and output format are intentionally close, but a few things
changed:

- Configuration is JSON instead of XML, with configurable data and image
  directories instead of hard-coded paths.
- Graph generation uses Pillow instead of GD. The layout, scale and colours
  are the same, including the small hour labels.
- The Perl image code calculated a yellow colour for `-1` results but then
  accidentally drew `-1` as green. This port draws `-1` as yellow.
- Logs and images are written atomically, so a web server cannot serve a
  half-written file. The temporary `.old` log file is no longer used.
- The HTTP proxy is read from `settings.proxy` or the environment instead of
  being hard-coded in the script.
- DNS tests use dnspython and report a clear error if it is not installed.
- The `telnet` check now accepts hostnames as well as numeric IPv4 addresses.
- `loadavg` uses `os.getloadavg()` instead of parsing the output of
  `uptime`, which is more portable.
- Unknown test types and bad test configurations are logged as warnings and
  recorded as down, rather than aborting the whole run.

## Security notes

- The configuration can contain passwords. Restrict its permissions, for
  example `chmod 600 config.json`, and keep it out of version control.
- Test names are restricted to a safe filename character set, so a malicious
  configuration cannot use `../` to write outside the data and image
  directories.
- Genmon does not need to run as root. The `ping` command usually works as a
  normal user on modern systems; if your system requires extra privileges
  for ICMP, grant them to `ping` rather than running Genmon as root.
