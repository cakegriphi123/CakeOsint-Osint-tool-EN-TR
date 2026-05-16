# CakeOsint EN

CakeOsint is a local/self-use OSINT client built on top of Maigret. It includes a terminal launcher, username and full-name variants, gaming platform checks, email/phone/domain/IP modules, and a blue HTML report.

Use it only on accounts, domains, images, IPs, and assets you own or are explicitly authorized to investigate.

## Quick Start

```bat
install.bat
CakeOsint.bat
```

Requirement: Python 3.10+ must be installed on Windows. If Windows says Python cannot be found, install it from https://www.python.org/downloads/ and enable `Add python.exe to PATH` during setup.

Manual setup:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe cakeos.py
```

The report is generated as:

```text
CakeOsint.html
```

## Features

- Username and full-name OSINT with case variants.
- Social media, developer/community, gaming, and other platform categories.
- Gaming checks for Steam, Xbox-related pages, Fortnite trackers, Roblox, Chess.com, Lichess, NameMC, and similar platforms.
- IMINT/GEOINT basics: EXIF, GPS, reverse geocoding when available, hashes, and image fingerprint values.
- Contact OSINT: email DNS/MX/SPF/DMARC/Gravatar and phone format hints.
- Network/domain OSINT: DNS, TLS, certificate transparency, and URLScan.
- Passive/safe cyber cards inspired by Subfinder, httpx, nuclei, and Amass workflows.
- Single blue HTML report with collapsible categories.

## Credits

CakeOsint is a rebranded and extended local client based on:

- Maigret: https://github.com/soxoj/maigret
- theHarvester: https://github.com/laramies/theHarvester
- SpiderFoot: https://github.com/smicallef/spiderfoot
- ProjectDiscovery nuclei: https://github.com/projectdiscovery/nuclei
- ProjectDiscovery subfinder: https://github.com/projectdiscovery/subfinder
- ProjectDiscovery httpx: https://github.com/projectdiscovery/httpx
- OWASP Amass: https://github.com/owasp-amass/amass

The bundled code keeps the upstream Maigret license. Check `LICENSE` and upstream repositories for full license details.

## Security Notes

- The client runs locally and writes reports to the current folder.
- The included checks are designed for public/passive OSINT and low-impact inspection.
- Do not run scans against third-party targets without permission.
- Remove generated reports before publishing if they contain personal data.
