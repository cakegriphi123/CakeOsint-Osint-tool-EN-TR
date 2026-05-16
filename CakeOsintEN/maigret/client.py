"""
CakeOsint modular OSINT client.
"""

import argparse
import json
import os
import queue
import re
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from datetime import datetime
from html import escape
from pathlib import Path
from urllib.parse import quote_plus, urlencode, urlparse
import hashlib


APP_NAME = "CakeOsint"
SHORT_NAME = "CakeOs"

LOGO = r"""
   ______      __        ____        _____       __
  / ____/___ _/ /_____  / __ \____  / ___/____  / /_
 / /   / __ `/ //_/ _ \/ / / / __ \ \__ \/ __ \/ __/
/ /___/ /_/ / ,< /  __/ /_/ / /_/ /___/ / /_/ / /_
\____/\__,_/_/|_|\___/\____/\____//____/\____/\__/
"""

CORE_DIR = Path(__file__).resolve().parents[1]
TOOLS_DIR = CORE_DIR / "tools"
CAKEOS_MAX_CONNECTIONS = int(os.environ.get("CAKEOS_MAX_CONNECTIONS", "10"))
CAKEOS_TIMEOUT = int(os.environ.get("CAKEOS_TIMEOUT", "18"))
CAKEOS_RETRIES = int(os.environ.get("CAKEOS_RETRIES", "0"))
CAKEOS_MAX_USERNAME_TARGETS = int(os.environ.get("CAKEOS_MAX_USERNAME_TARGETS", "32"))
CAKEOS_DIRECT_TIMEOUT = int(os.environ.get("CAKEOS_DIRECT_TIMEOUT", "8"))
CAKEOS_DIRECT_USERNAME_LIMIT = int(os.environ.get("CAKEOS_DIRECT_USERNAME_LIMIT", "12"))
LIVE_PROFILE_FILENAME = "cakeos_live_profiles.jsonl"

GAMING_SITE_NAMES = {
    "steam",
    "steam (by id)",
    "steam (group)",
    "steamdb.info",
    "steamidfinder",
    "steamid",
    "xbox gamertag",
    "psnprofiles.com",
    "playstationtrophies",
    "twitch",
    "roblox",
    "ubisoft",
    "minecraft",
    "planetminecraft",
    "minecraft-statistic",
    "fortnitetracker",
    "epic games",
    "epic games / fortnite",
    "tracker.gg fortnite",
    "gamerdvr",
    "trueachievements",
    "namemc",
    "gog",
    "itch.io",
    "chess",
    "chess.com",
    "lichess",
}

SOCIAL_TAGS = {"social", "photo", "video", "messaging", "streaming"}
DEV_TAGS = {"coding", "dev", "software", "technology"}

CYBER_TOOLS = {
    "CakeNuclei": {
        "source": "https://github.com/projectdiscovery/nuclei",
        "purpose": "Template-based security checks for authorized targets",
    },
    "CakeSubfinder": {
        "source": "https://github.com/projectdiscovery/subfinder",
        "purpose": "Pasif subdomain kesfi",
    },
    "CakeHttpx": {
        "source": "https://github.com/projectdiscovery/httpx",
        "purpose": "HTTP service profiling",
    },
    "CakeAmass": {
        "source": "https://github.com/owasp-amass/amass",
        "purpose": "Atak yuzeyi ve varlik haritalama",
    },
}

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def ask(prompt, default=None):
    suffix = f" [{default}]" if default else ""
    value = input(f"{prompt}{suffix}: ").strip()
    return value or default


def ask_yes_no(prompt, default=True):
    default_label = "E" if default else "H"
    while True:
        value = ask(f"{prompt} (E/H)", default_label).lower()
        if value in ("e", "evet", "y", "yes"):
            return True
        if value in ("h", "hayir", "n", "no"):
            return False
        print("Lutfen E veya H yazin.")


def hide_path(target):
    if os.name != "nt":
        return
    try:
        subprocess.run(
            ["attrib", "+h", str(target)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=2,
        )
    except (OSError, subprocess.TimeoutExpired):
        pass


def safe_clean_output_dir(output_dir):
    output_dir = output_dir.resolve()
    if output_dir.name != ".cakeos-data":
        raise RuntimeError("Beklenmeyen rapor klasoru.")
    if output_dir.exists():
        archive_dir = output_dir / "archive" / datetime.now().strftime("%Y%m%d_%H%M%S")
        archive_dir.mkdir(parents=True, exist_ok=True)
        for old_report in output_dir.glob("report_*_simple.json"):
            shutil.move(str(old_report), str(archive_dir / old_report.name))
        live_file = output_dir / LIVE_PROFILE_FILENAME
        if live_file.exists():
            shutil.move(str(live_file), str(archive_dir / live_file.name))
    output_dir.mkdir(parents=True, exist_ok=True)
    hide_path(output_dir)


def choose_main_module():
    print("Ne yapmak istiyorsun?")
    print("  1) OSINT")
    print("  2) IP Tracker")
    print("  3) Cyber Security Tools")

    while True:
        choice = ask("Choice", "1")
        if choice in ("1", "2", "3"):
            return choice
        print("Lutfen 1, 2 veya 3 secin.")


def choose_osint_module():
    print("Which OSINT mode do you want to use?")
    print("  1) Username / full name")
    print("  2) IMINT - photo EXIF, GPS and reverse image search")
    print("  3) Email / phone OSINT")
    print("  4) Network / domain OSINT")
    print("  5) CakeOsintHarvester - domain/email sources")
    print("  6) CakeOsintSpiderFoot - broad OSINT framework")
    print("  7) Create a report template for all modules")

    while True:
        choice = ask("Choice", "1")
        if choice in {str(i) for i in range(1, 8)}:
            return choice
        print("Lutfen 1-7 arasinda bir secim yapin.")


def choose_cyber_tool():
    print("Hangi cyber security tool calissin?")
    print("  1) CakeSubfinder - pasif subdomain kesfi")
    print("  2) CakeHttpx - HTTP servis profili")
    print("  3) CakeNuclei - guvenli baslik/TLS kontrolu")
    print("  4) CakeAmass - pasif varlik haritasi")
    print("  5) Tool status cards")

    while True:
        choice = ask("Choice", "1")
        if choice in ("1", "2", "3", "4", "5"):
            return choice
        print("Lutfen 1-5 arasinda bir secim yapin.")


def choose_username_mode():
    print("Username search type:")
    print("  1) Search exact username")
    print("  2) Search possible accounts from full name")
    print("  3) Ikisini birlikte ara")

    while True:
        choice = ask("Choice", "2")
        if choice in ("1", "2", "3"):
            return choice
        print("Lutfen 1, 2 veya 3 secin.")


def collect_username_inputs(mode):
    usernames = []
    full_names = []

    if mode in ("1", "3"):
        raw_usernames = ask("Username(s), separated by spaces or commas")
        if raw_usernames:
            usernames = [
                item.strip()
                for item in raw_usernames.replace(",", " ").split()
                if item.strip()
            ]

    if mode in ("2", "3"):
        while True:
            full_name = ask("Isim soyisim")
            if full_name:
                full_names.append(full_name)
            if not ask_yes_no("Baska isim eklemek ister misin?", False):
                break

    return usernames, full_names


def case_variants(username):
    variants = [
        username,
        username.lower(),
        username.upper(),
        username[:1].upper() + username[1:].lower() if username else username,
    ]
    deduped = []
    seen = set()
    for variant in variants:
        if variant and variant not in seen:
            seen.add(variant)
            deduped.append(variant)
    return deduped


def expand_username_targets(usernames, full_names):
    targets = []
    for username in usernames:
        targets.extend(case_variants(username))
    try:
        from maigret.maigret import generate_name_username_variants

        for full_name in full_names:
            for variant in generate_name_username_variants(full_name):
                targets.extend(case_variants(variant))
    except Exception:
        pass

    deduped = []
    seen = set()
    for target in targets:
        if target and target not in seen:
            seen.add(target)
            deduped.append(target)
    return deduped


def build_username_command(
    usernames,
    full_names,
    include_social_media,
    specific_sites,
    output_dir,
    no_autoupdate,
):
    command = [
        sys.executable,
        "-m",
        "maigret.maigret",
        "--folderoutput",
        str(output_dir),
        "-J",
        "simple",
        "--no-color",
        "--no-progressbar",
        "--timeout",
        str(CAKEOS_TIMEOUT),
        "-n",
        str(CAKEOS_MAX_CONNECTIONS),
        "--retries",
        str(CAKEOS_RETRIES),
        "--no-recursion",
    ]
    command.append("--include-gaming-sites")
    command.extend(usernames)
    for full_name in full_names:
        command.extend(["--name", full_name])
    for site in specific_sites:
        command.extend(["--site", site])
    if not include_social_media and not specific_sites:
        command.append("--exclude-popular-socials")
    if no_autoupdate:
        command.append("--no-autoupdate")
    return command


def clean_core_output(line):
    if "RuntimeWarning:" in line and "found in sys.modules" in line:
        return ""
    if 'Too many errors of type "' in line:
        return "[!] Some sites timed out or failed to answer; CakeOsint is continuing with the results it found.\n"
    if "You can see detailed site check errors" in line:
        return ""
    return (
        line.replace("Maigret", SHORT_NAME)
        .replace("maigret", SHORT_NAME.lower())
        .replace(".maigret", ".cakeos")
        .replace("theHarvester", "CakeOsintHarvester")
        .replace("SpiderFoot", "CakeOsintSpiderFoot")
        .replace("spiderfoot", "cakeosint-spiderfoot")
    )


def stop_process_gracefully(process, grace_seconds=2):
    if process.poll() is not None:
        return process.returncode
    try:
        if os.name == "nt" and hasattr(signal, "CTRL_BREAK_EVENT"):
            process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            process.terminate()
        return process.wait(timeout=grace_seconds)
    except Exception:
        try:
            process.terminate()
            return process.wait(timeout=1)
        except Exception:
            process.kill()
            return process.wait(timeout=1)


def drain_process_output(process, line_callback=None):
    if not process.stdout:
        return
    for line in process.stdout:
        cleaned_line = clean_core_output(line)
        if line_callback:
            line_callback(cleaned_line.rstrip())
        print(cleaned_line, end="")


def profile_card_from_item(site_name, item, username):
    if not isinstance(item, dict):
        item = {"status": item, "username": username}
    status = item.get("status") or {}
    if not isinstance(status, dict):
        status = {"raw_status": status}
    ids = status.get("ids") or {}
    rows = [
        ("Searched username", item.get("username") or username),
        ("Platform", site_name),
        ("Profile URL", item.get("url_user") or status.get("url") or ""),
        ("Tags", ", ".join(status.get("tags") or [])),
        ("HTTP", item.get("http_status")),
        ("Rank", item.get("rank")),
    ]
    if item.get("source") == "live":
        rows.append(("Source", "Live interim record"))
    rows.extend((key, value) for key, value in ids.items())
    tags = status.get("tags") or []
    category = categorize_account(site_name, tags)
    return {
        "module": category,
        "title": item.get("username") or username,
        "subtitle": site_name,
        "url": item.get("url_user") or status.get("url") or "",
        "rows": rows,
        "tags": tags,
        "raw": item,
        "site_name": site_name,
        "searched_username": item.get("username") or username,
        "category": category,
    }


def run_core(
    command,
    cwd,
    stop_after_seconds=None,
    line_callback=None,
    live_profile_path=None,
):
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    env["PYTHONLEGACYWINDOWSSTDIO"] = "0"
    if live_profile_path:
        env["CAKEOS_LIVE_PROFILE_PATH"] = str(live_profile_path)
    creationflags = 0
    if os.name == "nt" and hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
        creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
    process = subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        creationflags=creationflags,
    )
    assert process.stdout is not None
    started = datetime.now()
    stopped_early = False

    stdout_queue = queue.Queue()

    def read_stdout():
        try:
            for child_line in process.stdout:
                stdout_queue.put(child_line)
        finally:
            stdout_queue.put(None)

    reader = threading.Thread(target=read_stdout, daemon=True)
    reader.start()

    def emit_line(raw_line):
        cleaned_line = clean_core_output(raw_line)
        if line_callback:
            line_callback(cleaned_line.rstrip())
        print(cleaned_line, end="")

    def flush_stdout_queue():
        while True:
            try:
                pending_line = stdout_queue.get_nowait()
            except queue.Empty:
                break
            if pending_line is not None:
                emit_line(pending_line)

    try:
        while True:
            try:
                line = stdout_queue.get(timeout=0.1)
            except queue.Empty:
                line = None
            if line:
                emit_line(line)
            if process.poll() is not None:
                flush_stdout_queue()
                break
            if stop_after_seconds:
                elapsed = (datetime.now() - started).total_seconds()
                if elapsed >= stop_after_seconds:
                    stopped_early = True
                    print("\nTime limit reached; stopping safely while keeping collected data...\n")
                    stop_process_gracefully(process, grace_seconds=8)
                    break
        returncode = process.wait(timeout=5)
    except KeyboardInterrupt:
        stopped_early = True
        print("\nStop requested; exiting with live-saved data...\n")
        returncode = stop_process_gracefully(process, grace_seconds=1)
    except subprocess.TimeoutExpired:
        process.kill()
        returncode = 124
    reader.join(timeout=1)
    flush_stdout_queue()
    return returncode, stopped_early


def read_username_profiles(output_dir):
    cards = []
    seen = set()
    for json_file in sorted(output_dir.glob("report_*_simple.json")):
        username = json_file.name.removeprefix("report_").removesuffix("_simple.json")
        try:
            data = json.loads(json_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = {}
        if not isinstance(data, dict):
            data = {}

        for site_name, item in data.items():
            card = profile_card_from_item(site_name, item, username)
            key = (
                card.get("site_name"),
                (card.get("searched_username") or "").lower(),
                card.get("url"),
            )
            if key not in seen:
                cards.append(card)
                seen.add(key)

    live_file = output_dir / LIVE_PROFILE_FILENAME
    if live_file.exists():
        for line in live_file.read_text(encoding="utf-8", errors="replace").splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(item, dict):
                continue
            site_name = item.get("site_name") or item.get("site") or "Live Record"
            username = item.get("username") or "unknown"
            card = profile_card_from_item(site_name, item, username)
            key = (
                card.get("site_name"),
                (card.get("searched_username") or "").lower(),
                card.get("url"),
            )
            if key not in seen:
                cards.append(card)
                seen.add(key)
    return cards


def categorize_account(site_name, tags):
    normalized_site = site_name.lower()
    normalized_tags = {str(tag).lower() for tag in tags}
    if normalized_site in GAMING_SITE_NAMES or "gaming" in normalized_tags:
        return "Gaming Accounts"
    if normalized_tags.intersection({"dating", "marriage"}):
        return "Dating / Marriage"
    if "adult" in normalized_tags:
        return "Adult Platforms"
    if normalized_tags.intersection(SOCIAL_TAGS):
        return "Social Media"
    if normalized_tags.intersection(DEV_TAGS) or normalized_site in {"github", "gitlab", "bitbucket"}:
        return "Developer / Forum"
    if normalized_tags.intersection({"forum", "community", "discussion"}):
        return "Developer / Forum"
    return "Other Platforms"


def build_tracker_cards(cards):
    profile_cards = [card for card in cards if card.get("site_name")]
    if not profile_cards:
        return []

    by_username = {}
    for card in profile_cards:
        username = card.get("searched_username") or card.get("title")
        by_username.setdefault(username, []).append(card)

    tracker_cards = []
    for username, items in sorted(by_username.items()):
        categories = {}
        urls = []
        linked_fields = {}
        for item in items:
            item_category = item.get("category") or item.get("module", "Other Platforms")
            categories.setdefault(item_category, []).append(
                item.get("site_name")
            )
            if item.get("url"):
                urls.append(item["url"])
            raw = item.get("raw") or {}
            status = raw.get("status") if isinstance(raw, dict) else {}
            if not isinstance(status, dict):
                status = {}
            for key, value in (status.get("ids") or {}).items():
                linked_fields.setdefault(key, set()).add(render_value(value))

        rows = [
            ("Username variant", username),
            ("Found platform count", len(items)),
            (
                "Kategori dagilimi",
                "; ".join(
                    f"{category}: {len(sites)}"
                    for category, sites in sorted(categories.items())
                ),
            ),
            (
                "Oyun platformlari",
                ", ".join(sorted(categories.get("Gaming Accounts", []))) or "Bulunmadi",
            ),
            (
                "Sosyal platformlar",
                ", ".join(sorted(categories.get("Social Media", []))) or "Bulunmadi",
            ),
        ]
        if linked_fields:
            rows.append(
                (
                    "Connection hints",
                    "; ".join(
                        f"{key}: {', '.join(sorted(values))}"
                        for key, values in linked_fields.items()
                    ),
                )
            )
        else:
            rows.append(
                (
                    "Connection hints",
                    "No shared ID/link data was extracted from platforms; correlation is based on the same username appearance.",
                )
            )
        rows.append(("Profile URLs", "; ".join(urls[:20])))
        tracker_cards.append(
            {
                "module": "Tracker",
                "title": username,
                "subtitle": "Passive cross-platform correlation",
                "rows": rows,
                "tags": ["TRACKER", "CORRELATION"],
            }
        )
    return tracker_cards


def direct_game_card(username, platform, url, status, note, raw=None):
    return {
        "module": "Gaming Accounts",
        "title": username,
        "subtitle": platform,
        "url": url,
        "rows": [
            ("Platform", platform),
            ("Username variant", username),
            ("Status", note),
            ("HTTP", status),
        ],
        "tags": ["GAMING", "DIRECT"],
        "site_name": platform,
        "searched_username": username,
        "category": "Gaming Accounts",
        "raw": raw or {},
    }


def direct_public_profile_card(username, platform, url, status, note, category, tags, raw=None):
    return {
        "module": category,
        "title": username,
        "subtitle": platform,
        "url": url,
        "rows": [
            ("Platform", platform),
            ("Username variant", username),
            ("Status", note),
            ("HTTP", status),
        ],
        "tags": tags + ["DIRECT", "PUBLIC_PROFILE"],
        "site_name": platform,
        "searched_username": username,
        "category": category,
        "raw": raw or {},
    }


def sensitive_public_probe_cards(usernames):
    """Check only public profile URL patterns; no login/private scraping."""
    cards = []
    probes = [
        (
            "Tinder",
            lambda value: f"https://tinder.com/@{quote_plus(value)}",
            ["tinder"],
            ["looking for someone", "not found", "page not found", "404"],
            "Dating / Marriage",
            ["DATING"],
        ),
        (
            "OnlyFans",
            lambda value: f"https://onlyfans.com/{quote_plus(value)}",
            ["onlyfans"],
            ["page not found", "user not found", "404"],
            "Adult Platforms",
            ["ADULT"],
        ),
        (
            "Pornhub",
            lambda value: f"https://www.pornhub.com/users/{quote_plus(value)}",
            ["pornhub"],
            ["page not found", "user not found", "404"],
            "Adult Platforms",
            ["ADULT"],
        ),
        (
            "XHamster",
            lambda value: f"https://xhamster.com/users/{quote_plus(value)}",
            ["xhamster"],
            ["page not found", "user not found", "404"],
            "Adult Platforms",
            ["ADULT"],
        ),
        (
            "XVideos",
            lambda value: f"https://www.xvideos.com/profiles/{quote_plus(value)}",
            ["xvideos"],
            ["profile not found", "page not found", "404"],
            "Adult Platforms",
            ["ADULT"],
        ),
        (
            "ManyVids",
            lambda value: f"https://www.manyvids.com/Profile/{quote_plus(value)}",
            ["manyvids"],
            ["profile not found", "page not found", "404"],
            "Adult Platforms",
            ["ADULT"],
        ),
        (
            "BestMuslim Public Profiles",
            lambda value: "https://bestmuslim.com/profiles",
            ["profile", "muslim"],
            [],
            "Dating / Marriage",
            ["DATING", "MARRIAGE"],
        ),
        (
            "UmmahMarriage Public Directory",
            lambda value: "https://ummahmarriage.com/",
            ["profile", "marriage"],
            [],
            "Dating / Marriage",
            ["DATING", "MARRIAGE"],
        ),
        (
            "NikkahGram Public Profiles",
            lambda value: "https://nikkahgram.com/profiles/",
            ["profile", "nikkah"],
            [],
            "Dating / Marriage",
            ["DATING", "MARRIAGE"],
        ),
        (
            "1Nikah Public Profiles",
            lambda value: "https://1nikah.com/",
            ["profile", "nikah"],
            [],
            "Dating / Marriage",
            ["DATING", "MARRIAGE"],
        ),
        (
            "MeetNikah Public Profiles",
            lambda value: "https://meetnikah.com/",
            ["profile", "nikah"],
            [],
            "Dating / Marriage",
            ["DATING", "MARRIAGE"],
        ),
    ]

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            f"{APP_NAME}/1.0"
        ),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }
    direct_timeout = max(3, min(CAKEOS_DIRECT_TIMEOUT, 6))
    for username in usernames[:min(CAKEOS_DIRECT_USERNAME_LIMIT, 6)]:
        username_lower = username.lower()
        for platform, url_factory, markers, negative_markers, category, tags in probes:
            url = url_factory(username)
            text, status, error = http_text(url, timeout=direct_timeout, headers=headers)
            if error and not text:
                continue
            lowered = text.lower()
            marker_found = username_lower in lowered and any(
                marker.lower() in lowered for marker in markers
            )
            negative_found = any(
                marker.lower() in lowered for marker in negative_markers
            )
            if status and status < 400 and marker_found and not negative_found:
                cards.append(
                    direct_public_profile_card(
                        username,
                        platform,
                        url,
                        status,
                        "Public profile URL pattern verified",
                        category,
                        tags,
                    )
                )
    return cards


def gaming_direct_probe_cards(usernames):
    cards = []
    for username in usernames[:CAKEOS_DIRECT_USERNAME_LIMIT]:
        probes = [
            (
                "Steam",
                f"https://steamcommunity.com/id/{quote_plus(username)}/?xml=1",
                ["<steamID>", "steamid"],
                ["the specified profile could not be found"],
            ),
            (
                "Xbox Gamertag",
                f"https://xboxgamertag.com/search/{quote_plus(username)}",
                [username.lower(), "gamertag"],
                ["no gamertag", "not found"],
            ),
            (
                "GamerDVR",
                f"https://gamerdvr.com/gamer/{quote_plus(username)}",
                [username.lower(), "gamer"],
                ["not found", "no gamer"],
            ),
            (
                "TrueAchievements",
                f"https://www.trueachievements.com/gamer/{quote_plus(username)}",
                [username.lower(), "gamer"],
                ["not registered", "not found"],
            ),
            (
                "PSNProfiles",
                f"https://psnprofiles.com/{quote_plus(username)}",
                [username.lower(), "psn"],
                ["not found", "no user"],
            ),
            (
                "FortniteTracker",
                f"https://fortnitetracker.com/profile/all/{quote_plus(username)}",
                [username.lower(), "fortnite"],
                ["not found", "profile not found"],
            ),
            (
                "Tracker.gg Fortnite",
                f"https://tracker.gg/fortnite/profile/epic/{quote_plus(username)}/overview",
                [username.lower(), "fortnite"],
                ["not found", "profile not found"],
            ),
            (
                "Twitch",
                f"https://www.twitch.tv/{quote_plus(username)}",
                [username.lower(), "twitch"],
                ["sorry. unless you've got a time machine", "not found"],
            ),
            (
                "NameMC",
                f"https://namemc.com/profile/{quote_plus(username)}",
                [username.lower(), "minecraft"],
                ["not found", "invalid"],
            ),
            (
                "GOG",
                f"https://www.gog.com/u/{quote_plus(username)}",
                [username.lower(), "gog"],
                ["not found", "404"],
            ),
            (
                "Itch.io",
                f"https://{quote_plus(username.lower())}.itch.io/",
                [username.lower(), "itch.io"],
                ["not found", "page not found"],
            ),
        ]
        for platform, url, markers, negative_markers in probes:
            text, status, error = http_text(url, timeout=CAKEOS_DIRECT_TIMEOUT)
            lowered = text.lower()
            marker_found = any(marker.lower() in lowered for marker in markers)
            negative_found = any(marker.lower() in lowered for marker in negative_markers)
            found = bool(status and status < 400 and marker_found and not negative_found)
            if found:
                cards.append(direct_game_card(
                    username,
                    platform,
                    url.replace("?xml=1", ""),
                    status,
                    "Profile-like public result found",
                ))
            elif error and platform in {"Steam", "FortniteTracker", "PSNProfiles", "Tracker.gg Fortnite"}:
                continue

        json_profiles = [
            (
                "Chess.com",
                f"https://api.chess.com/pub/player/{quote_plus(username.lower())}",
                f"https://www.chess.com/member/{quote_plus(username)}",
            ),
            (
                "Lichess",
                f"https://lichess.org/api/user/{quote_plus(username)}",
                f"https://lichess.org/@/{quote_plus(username)}",
            ),
        ]
        for platform, api_url, profile_url in json_profiles:
            data, error = http_json(api_url, timeout=CAKEOS_DIRECT_TIMEOUT)
            if data and not error:
                cards.append(
                    direct_game_card(
                        username,
                        platform,
                        profile_url,
                        200,
                        "Profile verified through API",
                        raw=data,
                    )
                )

        roblox_data, roblox_error = http_json_post(
            "https://users.roblox.com/v1/usernames/users",
            {"usernames": [username], "excludeBannedUsers": False},
            timeout=CAKEOS_DIRECT_TIMEOUT,
        )
        roblox_matches = (roblox_data or {}).get("data") or []
        for match in roblox_matches:
            profile_url = f"https://www.roblox.com/users/{match.get('id')}/profile"
            cards.append(
                {
                    "module": "Gaming Accounts",
                    "title": username,
                    "subtitle": "Roblox",
                    "url": profile_url,
                    "rows": [
                        ("Platform", "Roblox"),
                        ("Username variant", username),
                        ("Roblox ID", match.get("id")),
                        ("Gorunen ad", match.get("displayName")),
                        ("Matched name", match.get("name")),
                    ],
                    "tags": ["GAMING", "DIRECT"],
                    "site_name": "Roblox",
                    "searched_username": username,
                    "category": "Gaming Accounts",
                    "raw": match,
                }
            )

        if roblox_error:
            continue
    return cards


def run_username_module(output_dir, app_dir, dry_run=False):
    mode = choose_username_mode()
    usernames, full_names = collect_username_inputs(mode)
    if not usernames and not full_names:
        return [{"module": "Username", "title": "No input", "rows": [("Status", "No searchable data was entered.")]}]

    include_social_media = ask_yes_no(
        "YouTube, Instagram, Facebook gibi sosyal medya da dahil olsun mu?", True
    )
    specific_sites = []
    if ask_yes_no("Spesifik bir website/platform taramak ister misin?", False):
        raw_sites = ask("Website/platform adlari (virgul ile)")
        specific_sites = [
            item.strip()
            for item in (raw_sites or "").replace(";", ",").split(",")
            if item.strip()
        ]
        if specific_sites:
            print("Secilen platformlar: " + ", ".join(specific_sites))

    stop_after_seconds = None
    if ask_yes_no("Aramayi belli sure sonra durdurup eldeki veriyi gostersin mi?", False):
        minutes_text = ask("Kac dakika sonra durdursun?", "2")
        try:
            stop_after_seconds = max(10, int(float(minutes_text.replace(",", ".")) * 60))
        except ValueError:
            stop_after_seconds = 120

    no_autoupdate = ask_yes_no(
        "Site veritabanini guncellemeden yerel veriyi kullan", True
    )
    expanded_usernames = expand_username_targets(usernames, [])
    if len(expanded_usernames) > CAKEOS_MAX_USERNAME_TARGETS:
        print(
            f"Too many variants were generated ({len(expanded_usernames)}). "
            f"To keep the network stable, only the first {CAKEOS_MAX_USERNAME_TARGETS} variants will be checked."
        )
        expanded_usernames = expanded_usernames[:CAKEOS_MAX_USERNAME_TARGETS]
    if expanded_usernames and expanded_usernames != usernames:
        print(
            "Case variants will also be checked: "
            + ", ".join(expanded_usernames[:12])
            + ("..." if len(expanded_usernames) > 12 else "")
        )
    command = build_username_command(
        expanded_usernames,
        full_names,
        include_social_media,
        specific_sites,
        output_dir,
        no_autoupdate,
    )

    print("\nCakeOs is starting username search...\n")
    print(
        f"Stable speed mode: {CAKEOS_MAX_CONNECTIONS} parallel connections, "
        f"{CAKEOS_TIMEOUT}s timeout, {CAKEOS_RETRIES} retry."
    )
    if dry_run:
        return [
            {
                "module": "Username",
                "title": "Dry run",
                "rows": [("Status", "Profiles found during a real search will be listed here.")],
            }
        ]

    live_profile_path = output_dir / LIVE_PROFILE_FILENAME
    _, stopped_early = run_core(
        command,
        cwd=app_dir,
        stop_after_seconds=stop_after_seconds,
        live_profile_path=live_profile_path,
    )
    cards = read_username_profiles(output_dir)
    direct_targets = expand_username_targets(usernames, full_names)
    direct_cards = []
    if not stopped_early:
        direct_cards = gaming_direct_probe_cards(direct_targets)
        direct_cards.extend(sensitive_public_probe_cards(direct_targets))
    else:
        print("Search stopped early; extra direct checks were skipped for a fast exit.")
    existing_keys = {
        (
            card.get("module"),
            card.get("site_name") or card.get("subtitle"),
            (card.get("searched_username") or card.get("title") or "").lower(),
        )
        for card in cards
    }
    for card in direct_cards:
        key = (
            card.get("module"),
            card.get("site_name") or card.get("subtitle"),
            (card.get("searched_username") or card.get("title") or "").lower(),
        )
        if key not in existing_keys:
            cards.append(card)
            existing_keys.add(key)
    tracker_cards = build_tracker_cards(cards)
    if stopped_early:
        cards.insert(
            0,
            {
                "module": "Username",
                "title": "Search stopped early",
                "rows": [
                    (
                        "Status",
                        "Waiting stopped; live-saved data collected so far is shown below.",
                    )
                ],
                "tags": ["PARTIAL"],
            },
        )
    cards.extend(tracker_cards)
    if not cards:
        cards.append(
            {
                "module": "Username",
                "title": "No profile found",
                "rows": [("Status", "No matching public profile was found in this search.")],
            }
        )
    return cards


def gps_to_decimal(value, ref):
    degrees, minutes, seconds = value
    decimal = float(degrees) + float(minutes) / 60 + float(seconds) / 3600
    if ref in ("S", "W"):
        decimal *= -1
    return decimal


def http_json(url, timeout=15, headers=None):
    request = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": f"{APP_NAME}/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = response.read().decode("utf-8", errors="replace")
            return json.loads(payload), None
    except Exception as exc:
        return None, str(exc)


def http_json_post(url, payload, timeout=15, headers=None):
    body = json.dumps(payload).encode("utf-8")
    request_headers = {"User-Agent": f"{APP_NAME}/1.0", "Content-Type": "application/json"}
    if headers:
        request_headers.update(headers)
    request = urllib.request.Request(url, data=body, headers=request_headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read().decode("utf-8", errors="replace")
            return json.loads(text), None
    except Exception as exc:
        return None, str(exc)


def http_text(url, timeout=15, headers=None):
    request = urllib.request.Request(
        url,
        headers=headers or {"User-Agent": f"{APP_NAME}/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read().decode("utf-8", errors="replace"), response.status, None
    except urllib.error.HTTPError as exc:
        try:
            text = exc.read().decode("utf-8", errors="replace")
        except Exception:
            text = ""
        return text, exc.code, str(exc)
    except Exception as exc:
        return "", None, str(exc)


def http_status(url, timeout=12, headers=None):
    request = urllib.request.Request(
        url,
        method="GET",
        headers=headers or {"User-Agent": f"{APP_NAME}/1.0"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, dict(response.headers), None
    except urllib.error.HTTPError as exc:
        return exc.code, dict(exc.headers), str(exc)
    except Exception as exc:
        return None, {}, str(exc)


def reverse_geocode(lat, lon):
    url = (
        "https://nominatim.openstreetmap.org/reverse?"
        + urlencode({"format": "jsonv2", "lat": lat, "lon": lon, "zoom": 18})
    )
    data, error = http_json(
        url,
        headers={
            "User-Agent": f"{APP_NAME}/1.0 local-client",
            "Accept": "application/json",
        },
    )
    if error:
        return None, error
    return data, None


def analyze_image(path_text):
    image_path = Path(path_text.strip().strip('"')).expanduser()
    rows = [("File", str(image_path))]
    tags = ["IMINT", "EXIF"]
    raw = {}

    if not image_path.exists():
        rows.append(("Status", "File not found."))
        return rows, tags, raw

    rows.extend(
        [
            ("Boyut", f"{image_path.stat().st_size} byte"),
            ("Uzanti", image_path.suffix.lower()),
        ]
    )

    try:
        from PIL import Image, ExifTags
    except ImportError:
        rows.append(("EXIF", "Pillow kurulu degil; EXIF okunamadi."))
        return rows, tags, raw

    try:
        with Image.open(image_path) as img:
            rows.append(("Image size", f"{img.width}x{img.height}"))
            exif = img.getexif()
            gps = {}
            for key, value in exif.items():
                label = ExifTags.TAGS.get(key, str(key))
                if label == "GPSInfo":
                    for gps_key, gps_value in value.items():
                        gps_label = ExifTags.GPSTAGS.get(gps_key, str(gps_key))
                        gps[gps_label] = gps_value
                    raw["GPSInfo"] = {str(k): str(v) for k, v in gps.items()}
                else:
                    raw[label] = str(value)

            for label in ("Make", "Modeel", "DateTime", "Software", "Artist", "Copyright"):
                if label in raw:
                    rows.append((label, raw[label]))

            if {"GPSLatitude", "GPSLatitudeRef", "GPSLongitude", "GPSLongitudeRef"} <= set(gps):
                lat = gps_to_decimal(gps["GPSLatitude"], gps["GPSLatitudeRef"])
                lon = gps_to_decimal(gps["GPSLongitude"], gps["GPSLongitudeRef"])
                rows.extend(
                    [
                        ("GPS enlem", lat),
                        ("GPS boylam", lon),
                    ]
                )
                geocode, geocode_error = reverse_geocode(lat, lon)
                if geocode:
                    raw["reverse_geocode"] = geocode
                    rows.append(("Address", geocode.get("display_name")))
                    rows.append(("Kaynak", "OpenStreetMap Nominatim"))
                else:
                    rows.append(("Address", f"Unavailable: {geocode_error}"))
                tags.append("GEOINT")
            else:
                rows.append(("GPS", "No GPS coordinates were found in EXIF."))
    except Exception as exc:
        rows.append(("Hata", str(exc)))

    return rows, tags, raw


def image_fingerprint(path_text):
    image_path = Path(path_text.strip().strip('"')).expanduser()
    if not image_path.exists():
        return []
    data = image_path.read_bytes()
    rows = [
        ("SHA256", hashlib.sha256(data).hexdigest()),
        ("MD5", hashlib.md5(data).hexdigest()),
    ]
    try:
        from PIL import Image

        with Image.open(image_path) as img:
            tiny = img.convert("L").resize((8, 8))
            pixels = list(tiny.getdata())
            avg = sum(pixels) / len(pixels)
            phash = "".join("1" if pixel > avg else "0" for pixel in pixels)
            rows.append(("Perceptual hash", hex(int(phash, 2))[2:].rjust(16, "0")))
    except Exception as exc:
        rows.append(("Perceptual hash", f"Unavailable: {exc}"))
    return rows


def run_image_module():
    image_path = ask("Fotograf yolu")
    rows, tags, raw = analyze_image(image_path)
    rows.extend(image_fingerprint(image_path))
    rows.append(
        (
            "Reverse image search",
            "Automatic results are unavailable: Google Lens/Yandex/Bing/TinEye do not provide an anonymous upload API. EXIF, GPS, address and image fingerprint values were reported automatically.",
        )
    )
    return [
        {
            "module": "IMINT / GEOINT",
            "title": "Photo analysis",
            "subtitle": "EXIF, GPS and reverse image search",
            "rows": rows,
            "tags": tags,
            "raw": raw,
        }
    ]


def run_email_phone_module():
    raw_input = ask("Email or phone degerleri")
    tokens = [item.strip() for item in re.split(r"[\s,;]+", raw_input or "") if item.strip()]
    cards = []
    for token in tokens:
        is_email = bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", token))
        is_phone = bool(re.fullmatch(r"\+?[0-9][0-9\s().-]{6,}", token))
        rows = [("Girdi", token), ("Tur", "E-posta" if is_email else "Telefon" if is_phone else "Bilinmeyen")]
        if is_email:
            domain = token.split("@", 1)[1]
            mx = nslookup_record(domain, "MX")
            txt = nslookup_record(domain, "TXT")
            dmarc = nslookup_record(f"_dmarc.{domain}", "TXT")
            gravatar_hash = hashlib.md5(token.strip().lower().encode("utf-8")).hexdigest()
            gravatar_url = f"https://www.gravatar.com/avatar/{gravatar_hash}?d=404"
            gravatar_status, _, gravatar_error = http_status(gravatar_url)
            rows.extend(
                [
                    ("Domain", domain),
                    ("MX kayitlari", mx[:700]),
                    ("SPF/TXT kayitlari", txt[:700]),
                    ("DMARC", dmarc[:700]),
                    ("Gravatar hash", gravatar_hash),
                    (
                        "Gravatar",
                        "Profile image appears to exist"
                        if gravatar_status == 200
                        else f"Profile image not found or not accessible ({gravatar_status or gravatar_error})",
                    ),
                ]
            )
        elif is_phone:
            compact = re.sub(r"\D", "", token)
            country_hint = "Bilinmiyor"
            if token.strip().startswith("+90") or compact.startswith("90"):
                country_hint = "Turkiye"
            elif token.strip().startswith("+1") or compact.startswith("1"):
                country_hint = "ABD/Kanada"
            rows.extend(
                [
                    ("Normalize", compact),
                    ("Ulke ipucu", country_hint),
                    ("Uzunluk", len(compact)),
                    ("Status", "Telefon icin API anahtarsiz guvenilir sahiplik sorgusu yapilamadi; format ve ulke ipucu raporlandi."),
                ]
            )
        else:
            rows.append(("Not", "Format e-posta veya telefon gibi gorunmuyor."))
        cards.append({"module": "E-posta / Telefon", "title": token, "rows": rows, "tags": ["CONTACT"]})
    return cards or [{"module": "E-posta / Telefon", "title": "No input", "rows": [("Status", "Veri girilmedi.")]}]


def nslookup_record(target, record_type):
    try:
        completed = subprocess.run(
            ["nslookup", f"-type={record_type}", target],
            capture_output=True,
            text=True,
            timeout=15,
            encoding="utf-8",
            errors="replace",
        )
        return completed.stdout.strip() or completed.stderr.strip()
    except Exception as exc:
        return str(exc)


def parse_nslookup_values(text):
    values = []
    for line in text.splitlines():
        clean = line.strip()
        if not clean or clean.lower().startswith(("server:", "address:")):
            continue
        if " = " in clean:
            clean = clean.split(" = ", 1)[1]
        values.append(clean)
    return values[:12]


def fetch_tls_subject(domain):
    try:
        context = ssl.create_default_context()
        with socket.create_connection((domain, 443), timeout=8) as sock:
            with context.wrap_socket(sock, server_hostname=domain) as ssock:
                cert = ssock.getpeercert()
        return {
            "subject": cert.get("subject"),
            "issuer": cert.get("issuer"),
            "notBefore": cert.get("notBefore"),
            "notAfter": cert.get("notAfter"),
        }
    except Exception as exc:
        return {"error": str(exc)}


def fetch_crtsh(target):
    url = f"https://crt.sh/?q={quote_plus(target)}&output=json"
    data, error = http_json(url, timeout=20)
    if error:
        return [], error
    seen = set()
    rows = []
    for item in data or []:
        name = str(item.get("name_value", "")).replace("\n", ", ")
        issuer = item.get("issuer_name") or ""
        not_after = item.get("not_after") or ""
        key = (name, issuer, not_after)
        if not name or key in seen:
            continue
        seen.add(key)
        rows.append({"name": name, "issuer": issuer, "not_after": not_after})
        if len(rows) >= 15:
            break
    return rows, None


def fetch_urlscan(target):
    url = "https://urlscan.io/api/v1/search/?" + urlencode({"q": f"domain:{target}", "size": 10})
    data, error = http_json(url, timeout=20)
    if error:
        return [], error
    results = []
    for item in (data or {}).get("results", [])[:10]:
        page = item.get("page") or {}
        task = item.get("task") or {}
        results.append(
            {
                "url": page.get("url"),
                "ip": page.get("ip"),
                "country": page.get("country"),
                "time": task.get("time"),
            }
        )
    return results, None


def run_network_module():
    target = ask("Domain veya IP")
    rows = [("Target", target)]
    raw = {}

    try:
        ip = socket.gethostbyname(target)
        rows.append(("IP", ip))
        raw["ip"] = ip
    except Exception as exc:
        rows.append(("DNS A", str(exc)))

    for record_type in ("MX", "NS", "TXT"):
        result = nslookup_record(target, record_type)
        raw[record_type] = result
        values = parse_nslookup_values(result)
        rows.append((record_type, "; ".join(values) if values else result[:700]))

    tls = fetch_tls_subject(target)
    raw["TLS"] = tls
    rows.append(("TLS", json.dumps(tls, ensure_ascii=False)))

    certs, cert_error = fetch_crtsh(target)
    raw["crtsh"] = certs if certs else {"error": cert_error}
    rows.append(("Certificate records", json.dumps(certs[:5], ensure_ascii=False) if certs else f"Unavailable: {cert_error}"))

    scans, scan_error = fetch_urlscan(target)
    raw["urlscan"] = scans if scans else {"error": scan_error}
    rows.append(("URLScan results", json.dumps(scans[:5], ensure_ascii=False) if scans else f"Unavailable: {scan_error}"))
    return [{"module": "Network / Domain", "title": target, "rows": rows, "tags": ["NETWORK", "DNS"], "raw": raw}]


def normalize_url(target):
    target = target.strip()
    if not target.startswith(("http://", "https://")):
        target = "https://" + target
    return target


def hostname_from_target(target):
    parsed = urlparse(normalize_url(target))
    return parsed.hostname or target.replace("https://", "").replace("http://", "").split("/")[0]


def run_ip_tracker_module():
    target = ask("IP veya domain")
    rows = [("Target", target)]
    raw = {}
    try:
        ip = socket.gethostbyname(target)
    except Exception:
        ip = target
    rows.append(("IP", ip))
    data, error = http_json(f"http://ip-api.com/json/{quote_plus(ip)}?fields=status,message,country,regionName,city,zip,lat,lon,isp,org,as,query,timezone,reverse,proxy,hosting,mobile")
    if data and data.get("status") == "success":
        raw = data
        for key in ("country", "regionName", "city", "zip", "lat", "lon", "isp", "org", "as", "timezone", "reverse", "proxy", "hosting", "mobile"):
            rows.append((key, data.get(key)))
    else:
        rows.append(("Status", f"IP information could not be retrieved: {error or (data or {}).get('message')}"))
    return [{"module": "IP Tracker", "title": ip, "rows": rows, "tags": ["IP", "GEO"], "raw": raw}]


def extract_subdomains_from_certs(certs, domain):
    found = set()
    for cert in certs:
        for name in str(cert.get("name", "")).split(","):
            clean = name.strip().lstrip("*.").lower()
            if clean.endswith(domain.lower()):
                found.add(clean)
    return sorted(found)


def run_cake_subfinder():
    domain = ask("Domain")
    certs, cert_error = fetch_crtsh(domain)
    scans, scan_error = fetch_urlscan(domain)
    subdomains = set(extract_subdomains_from_certs(certs, domain))
    for scan in scans:
        host = hostname_from_target(scan.get("url") or "")
        if host.endswith(domain.lower()):
            subdomains.add(host.lower())
    rows = [
        ("Domain", domain),
        ("Bulunan subdomain sayisi", len(subdomains)),
        ("Subdomains", "; ".join(sorted(subdomains)[:80]) or "Not found"),
        ("crt.sh status", "Done" if certs else f"Unavailable: {cert_error}"),
        ("URLScan status", "Done" if scans else f"Unavailable: {scan_error}"),
    ]
    return [{"module": "CakeSubfinder", "title": domain, "rows": rows, "tags": ["CYBER", "PASSIVE"], "raw": {"certs": certs, "urlscan": scans}}]


def run_cake_httpx():
    target = ask("URL veya domain")
    url = normalize_url(target)
    status, headers, error = http_status(url)
    text, _, _ = http_text(url, timeout=12)
    title_match = re.search(r"<title[^>]*>(.*?)</title>", text, re.I | re.S)
    title = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else ""
    rows = [
        ("URL", url),
        ("HTTP", status or error),
        ("Baslik", title),
        ("Server", headers.get("Server")),
        ("Content-Type", headers.get("Content-Type")),
        ("Location", headers.get("Location")),
        ("Content-Length", headers.get("Content-Length")),
    ]
    return [{"module": "CakeHttpx", "title": hostname_from_target(url), "rows": rows, "tags": ["CYBER", "HTTP"], "raw": {"headers": headers}}]


def run_cake_nuclei_safe():
    target = ask("Yetkili URL veya domain")
    url = normalize_url(target)
    status, headers, error = http_status(url)
    checks = {
        "Strict-Transport-Security": "HSTS",
        "Content-Security-Policy": "CSP",
        "X-Frame-Options": "Clickjacking korumasi",
        "X-Content-Type-Options": "MIME sniffing korumasi",
        "Referrer-Policy": "Referrer politikasi",
        "Permissions-Policy": "Browser permission politikasi",
    }
    rows = [("URL", url), ("HTTP", status or error)]
    missing = []
    for header, label in checks.items():
        value = headers.get(header)
        rows.append((label, value or "Eksik"))
        if not value:
            missing.append(header)
    rows.append(("Eksik baslik sayisi", len(missing)))
    rows.append(("Not", "Bu mod pasif/low-impact baslik kontrolu yapar; exploit veya agresif tarama calistirmaz."))
    return [{"module": "CakeNuclei", "title": hostname_from_target(url), "rows": rows, "tags": ["CYBER", "SAFE"], "raw": {"headers": headers, "missing": missing}}]


def run_cake_amass():
    domain = ask("Domain")
    network_cards = run_network_module_for_target(domain)
    subfinder_cards = run_cake_subfinder_for_domain(domain)
    rows = [
        ("Domain", domain),
        ("DNS/TLS kartlari", "Network ve CakeSubfinder sonuclariyla pasif varlik haritasi olusturuldu."),
    ]
    return [{"module": "CakeAmass", "title": domain, "rows": rows, "tags": ["CYBER", "PASSIVE"]}] + network_cards + subfinder_cards


def run_network_module_for_target(target):
    old_ask = globals()["ask"]
    try:
        globals()["ask"] = lambda prompt, default=None: target
        return run_network_module()
    finally:
        globals()["ask"] = old_ask


def run_cake_subfinder_for_domain(domain):
    old_ask = globals()["ask"]
    try:
        globals()["ask"] = lambda prompt, default=None: domain
        return run_cake_subfinder()
    finally:
        globals()["ask"] = old_ask


def run_cyber_tools_module():
    choice = choose_cyber_tool()
    if choice == "1":
        return run_cake_subfinder()
    if choice == "2":
        return run_cake_httpx()
    if choice == "3":
        return run_cake_nuclei_safe()
    if choice == "4":
        return run_cake_amass()
    rows = []
    for name, meta in CYBER_TOOLS.items():
        rows.append((name, f"{meta['purpose']} | Kaynak: {meta['source']}"))
    return [{"module": "Cyber Security Tools", "title": "Tool Statusu", "rows": rows, "tags": ["CYBER"]}]


def tool_status_card(tool_name, path, purpose, rows):
    exists = path.exists()
    base_rows = [
        ("Status", "Source ready" if exists else "Source not found"),
        ("Purpose", purpose),
    ]
    base_rows.extend(rows)
    return {
        "module": tool_name,
        "title": tool_name,
        "rows": base_rows,
        "tags": ["EXTERNAL TOOL"],
    }


def run_harvester_bridge(domain=None):
    domain = domain or ask("Domain", "example.com")
    path = TOOLS_DIR / "CakeOsintHarvester"
    rows = [
        ("Target domain", domain),
        ("Status", "Source has been placed under CakeOsint; automatic domain/email/subdomain scanning will be added to this card after dependencies are completed."),
        ("Current automatic coverage", "DNS, TLS, crt.sh and URLScan results are already collected automatically in network mode."),
    ]
    return [tool_status_card("CakeOsintHarvester", path, "Domain, email, subdomain and URL OSINT", rows)]


def run_spiderfoot_bridge(target=None):
    target = target or ask("Target domain/IP/username", "example.com")
    path = TOOLS_DIR / "CakeOsintSpiderFoot"
    rows = [
        ("Target", target),
        ("Modeul kapsami", "Broad OSINT correlation for domain/IP/username/email targets, export and web interface."),
        ("Status", "Source has been placed under CakeOsint; in the next step it will be connected as a service that flows directly into the CakeOs HTML report."),
    ]
    return [tool_status_card("CakeOsintSpiderFoot", path, "Broad modular OSINT framework", rows)]


def run_template_module():
    return [
        {"module": "Username", "title": "Ready", "rows": [("Mode", "Username and full-name variants")], "tags": ["USERNAME"]},
        {"module": "IMINT / GEOINT", "title": "Ready", "rows": [("Mode", "EXIF, GPS, address, file fingerprint and reverse-search status report")], "tags": ["IMAGE"]},
        {"module": "E-posta / Telefon", "title": "Ready", "rows": [("Mode", "Email MX/SPF/DMARC/Gravatar and phone format analysis")], "tags": ["CONTACT"]},
        {"module": "Network / Domain", "title": "Ready", "rows": [("Mode", "DNS, TLS, crt.sh and URLScan results are collected automatically")], "tags": ["NETWORK"]},
        *run_harvester_bridge("example.com"),
        *run_spiderfoot_bridge("example.com"),
    ]


def render_value(value):
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return "" if value is None else str(value)


def linkify(value):
    text = render_value(value)
    url_pattern = re.compile(r"https?://[^\s<>\"]+")
    pieces = []
    last_index = 0
    for match in url_pattern.finditer(text):
        raw_url = match.group(0)
        clean_url = raw_url.rstrip(".,;)")
        trailing = raw_url[len(clean_url):]
        pieces.append(escape(text[last_index:match.start()]))
        pieces.append(
            f'<a class="inline-link" href="{escape(clean_url)}" target="_blank" '
            f'rel="noreferrer">{escape(clean_url)}</a>'
        )
        pieces.append(escape(trailing))
        last_index = match.end()
    pieces.append(escape(text[last_index:]))
    return "".join(pieces)


def render_html(cards, html_file):
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    if not cards:
        cards = [{"module": "CakeOs", "title": "Sonuc yok", "rows": [("Status", "Kayit olusmadi.")]}]

    category_order = [
        "Tracker",
        "Social Media",
        "Gaming Accounts",
        "Developer / Forum",
        "Other Platforms",
        "Username",
        "IMINT / GEOINT",
        "E-posta / Telefon",
        "Network / Domain",
        "IP Tracker",
        "CakeSubfinder",
        "CakeHttpx",
        "CakeNuclei",
        "CakeAmass",
        "Cyber Security Tools",
        "CakeOsintHarvester",
        "CakeOsintSpiderFoot",
    ]
    grouped = {}
    for card in cards:
        grouped.setdefault(card.get("module", "Other Platforms"), []).append(card)

    ordered_groups = [
        (name, grouped.pop(name))
        for name in category_order
        if name in grouped
    ]
    ordered_groups.extend(sorted(grouped.items(), key=lambda item: item[0]))

    def render_card(card):
        rows_html = "\n".join(
            f"<tr><th>{escape(str(key))}</th><td>{linkify(value)}</td></tr>"
            for key, value in card.get("rows", [])
            if render_value(value)
        )
        tags_html = "".join(f"<span>{escape(tag)}</span>" for tag in card.get("tags", []))
        raw = card.get("raw")
        raw_html = ""
        if raw:
            raw_json = escape(json.dumps(raw, ensure_ascii=False, indent=2))
            raw_html = f"<details><summary>Tum ham veriyi goster</summary><pre>{raw_json}</pre></details>"
        url = card.get("url")
        action = f'<a class="open-link" href="{escape(url)}" target="_blank" rel="noreferrer">Ac</a>' if url else ""
        return f"""
            <article class="profile-card">
              <div class="card-head">
                <div>
                  <p class="eyebrow">{escape(card.get("module", "CakeOs"))}</p>
                  <h2>{escape(card.get("title", "Sonuc"))}</h2>
                  <p class="subtitle small">{escape(card.get("subtitle", ""))}</p>
                </div>
                {action}
              </div>
              <div class="tags">{tags_html}</div>
              <table>{rows_html}</table>
              {raw_html}
            </article>
            """

    sections_html = []
    for section_name, section_cards in ordered_groups:
        sections_html.append(
            f"""
            <details class="result-section">
              <summary class="section-head">
                <h2>{escape(section_name)}</h2>
                <span>{len(section_cards)} sonuc</span>
              </summary>
              <div class="grid">{''.join(render_card(card) for card in section_cards)}</div>
            </details>
            """
        )

    html = f"""<!doctype html>
<html lang="tr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{APP_NAME}</title>
  <style>
    :root {{
      --bg: #070a1f;
      --ink: #f8fbff;
      --muted: #aebaf7;
      --line: rgba(159, 175, 255, .22);
      --card: rgba(16, 26, 70, .84);
      --accent: #7c3aed;
      --accent-2: #38bdf8;
      --accent-3: #ec4899;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      background:
        radial-gradient(circle at 18% 12%, rgba(124, 58, 237, .45), transparent 28%),
        radial-gradient(circle at 82% 8%, rgba(56, 189, 248, .33), transparent 26%),
        linear-gradient(145deg, #050816 0%, #0b1237 48%, #151047 100%);
      color: var(--ink);
      font-family: Arial, Helvetica, sans-serif;
      line-height: 1.5;
    }}
    header {{
      position: relative;
      overflow: hidden;
      min-height: 390px;
      padding: 82px 24px 42px;
      border-bottom: 1px solid var(--line);
      background: linear-gradient(135deg, rgba(15, 23, 64, .96), rgba(40, 19, 90, .88));
      perspective: 980px;
      perspective-origin: 50% 42%;
    }}
    .wrap {{ width: min(1160px, calc(100% - 32px)); margin: 0 auto; }}
    .brand {{
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 20px;
      flex-wrap: wrap;
      min-height: 240px;
      text-align: center;
      position: relative;
      z-index: 2;
    }}
    h1 {{
      margin: 0;
      font-size: clamp(56px, 11vw, 138px);
      line-height: .9;
      letter-spacing: 0;
      text-shadow: 0 0 36px rgba(56, 189, 248, .34), 0 0 68px rgba(124, 58, 237, .3);
    }}
    .subtitle {{ margin: 6px 0 0; color: var(--muted); }}
    .small {{ font-size: 13px; }}
    .stat {{
      position: absolute;
      right: 24px;
      bottom: 24px;
      min-width: 150px;
      padding: 14px 16px;
      border: 1px solid var(--line);
      background: var(--card);
      border-radius: 18px;
      text-align: right;
      box-shadow: 0 20px 60px rgba(0, 0, 0, .28);
    }}
    .stat strong {{ display: block; font-size: 28px; }}
    .cube {{
      position: absolute;
      width: 112px;
      height: 112px;
      top: 112px;
      transform-style: preserve-3d;
      transform-origin: 50% 50%;
      animation: spinCube 3.4s linear infinite;
      opacity: .9;
      z-index: 1;
      filter: drop-shadow(0 28px 42px rgba(0, 0, 0, .32));
    }}
    .cube.left {{ left: clamp(18px, 8vw, 150px); }}
    .cube.right {{ right: clamp(18px, 8vw, 150px); animation-direction: reverse; }}
    .cube span {{
      position: absolute;
      inset: 0;
      border: 1px solid rgba(255,255,255,.35);
      backface-visibility: visible;
      background: linear-gradient(135deg, rgba(56,189,248,.84), rgba(124,58,237,.62), rgba(236,72,153,.68));
      box-shadow: inset 0 0 26px rgba(255,255,255,.18), inset 0 -30px 34px rgba(0,0,0,.2), 0 0 42px rgba(124,58,237,.32);
    }}
    .cube span:nth-child(2n) {{
      background: linear-gradient(135deg, rgba(236,72,153,.55), rgba(56,189,248,.52), rgba(99,102,241,.48));
    }}
    .cube span:nth-child(3n) {{
      background: linear-gradient(135deg, rgba(34,211,238,.58), rgba(168,85,247,.5), rgba(14,165,233,.44));
    }}
    .cube span:nth-child(1) {{ transform: rotateY(0deg) translateZ(56px); }}
    .cube span:nth-child(2) {{ transform: rotateY(90deg) translateZ(56px); }}
    .cube span:nth-child(3) {{ transform: rotateY(180deg) translateZ(56px); }}
    .cube span:nth-child(4) {{ transform: rotateY(270deg) translateZ(56px); }}
    .cube span:nth-child(5) {{ transform: rotateX(90deg) translateZ(56px); }}
    .cube span:nth-child(6) {{ transform: rotateX(-90deg) translateZ(56px); }}
    @keyframes spinCube {{
      from {{ transform: rotateX(-28deg) rotateY(0deg) rotateZ(7deg); }}
      to {{ transform: rotateX(-28deg) rotateY(360deg) rotateZ(7deg); }}
    }}
    main {{ padding: 30px 0 48px; }}
    .result-section {{
      margin-bottom: 18px;
      background: rgba(8, 13, 38, .52);
      border: 1px solid var(--line);
      border-radius: 22px;
      overflow: hidden;
      box-shadow: 0 18px 70px rgba(0, 0, 0, .24);
    }}
    .section-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 18px 20px;
      cursor: pointer;
      list-style: none;
      background: linear-gradient(90deg, rgba(56,189,248,.14), rgba(124,58,237,.16));
    }}
    .section-head::-webkit-details-marker {{ display: none; }}
    .section-head::before {{
      content: '+';
      display: grid;
      place-items: center;
      width: 30px;
      height: 30px;
      border-radius: 12px;
      background: rgba(255,255,255,.1);
      color: var(--accent-2);
      font-weight: 900;
    }}
    details[open] > .section-head::before {{
      content: '-';
    }}
    .section-head h2 {{
      margin: 0;
      font-size: 20px;
    }}
    .section-head span {{
      color: var(--muted);
      font-size: 13px;
      font-weight: 700;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 14px;
      padding: 18px;
    }}
    .profile-card {{
      background: var(--card);
      border: 1px solid var(--line);
      border-radius: 20px;
      padding: 18px;
      box-shadow: 0 14px 44px rgba(0,0,0,.22);
      backdrop-filter: blur(10px);
    }}
    .card-head {{
      display: flex;
      align-items: start;
      justify-content: space-between;
      gap: 12px;
    }}
    .eyebrow {{
      margin: 0 0 2px;
      color: var(--accent-2);
      font-size: 12px;
      font-weight: 700;
      text-transform: uppercase;
    }}
    h2 {{ margin: 0; font-size: 22px; overflow-wrap: anywhere; }}
    .open-link {{
      flex: 0 0 auto;
      color: white;
      background: linear-gradient(135deg, var(--accent), var(--accent-2));
      text-decoration: none;
      border-radius: 14px;
      padding: 8px 10px;
      font-size: 13px;
      font-weight: 700;
    }}
    .tags {{ display: flex; flex-wrap: wrap; gap: 6px; margin: 12px 0; min-height: 4px; }}
    .tags span {{
      padding: 4px 8px;
      border-radius: 999px;
      background: rgba(56,189,248,.12);
      color: #c7e9ff;
      font-size: 12px;
    }}
    table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
    th, td {{
      padding: 8px 0;
      border-top: 1px solid var(--line);
      text-align: left;
      vertical-align: top;
      overflow-wrap: anywhere;
      font-size: 14px;
    }}
    th {{ width: 34%; color: var(--muted); padding-right: 12px; font-weight: 700; }}
    td a {{
      color: #dbeafe;
      display: inline-block;
      margin: 2px 6px 2px 0;
      padding: 2px 7px;
      border: 1px solid rgba(147,197,253,.24);
      border-radius: 10px;
      background: rgba(59,130,246,.12);
      text-decoration: none;
    }}
    .profile-card details {{ margin-top: 12px; border-top: 1px solid var(--line); padding-top: 10px; }}
    .profile-card summary {{ cursor: pointer; color: var(--accent-2); font-weight: 700; font-size: 13px; }}
    pre {{
      max-height: 360px;
      overflow: auto;
      background: #050816;
      color: #e6edff;
      padding: 12px;
      border-radius: 6px;
      font-size: 12px;
    }}
    footer {{ color: var(--muted); font-size: 13px; padding: 0 0 28px; }}
  </style>
</head>
<body>
  <header>
    <div class="cube left"><span></span><span></span><span></span><span></span><span></span><span></span></div>
    <div class="cube right"><span></span><span></span><span></span><span></span><span></span><span></span></div>
    <div class="wrap brand">
      <div>
        <h1>{APP_NAME}</h1>
        <p class="subtitle">Modular OSINT report: username, image, contact, network and external tools.</p>
      </div>
      <div class="stat"><span>Cards</span><strong>{len(cards)}</strong></div>
    </div>
  </header>
  <main class="wrap">{''.join(sections_html)}</main>
  <footer class="wrap">Created: {escape(now)}</footer>
</body>
</html>
"""
    html_file.write_text(html, encoding="utf-8")


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    print(LOGO)
    print(f"{APP_NAME} - modular OSINT client")
    print("Use only for authorized and publicly available data.\n")

    app_dir = Path.cwd()
    output_dir = app_dir / ".cakeos-data"
    html_file = app_dir / "CakeOsint.html"
    safe_clean_output_dir(output_dir)

    cards = []
    try:
        main_choice = choose_main_module()

        if main_choice == "1":
            choice = choose_osint_module()
            if choice == "1":
                cards = run_username_module(output_dir, app_dir, dry_run=args.dry_run)
            elif choice == "2":
                cards = run_image_module()
            elif choice == "3":
                cards = run_email_phone_module()
            elif choice == "4":
                cards = run_network_module()
            elif choice == "5":
                cards = run_harvester_bridge()
            elif choice == "6":
                cards = run_spiderfoot_bridge()
            elif choice == "7":
                cards = run_template_module()
        elif main_choice == "2":
            cards = run_ip_tracker_module()
        elif main_choice == "3":
            cards = run_cyber_tools_module()
    except KeyboardInterrupt:
        cards = read_username_profiles(output_dir)
        cards.insert(
            0,
            {
                "module": "CakeOs",
                "title": "Operation stopped by user",
                "rows": [("Status", "Saved partial data was added to the report.")],
                "tags": ["PARTIAL"],
            },
        )

    render_html(cards, html_file)

    print("\nDone.")
    print(f"Single result site: {html_file}")
    print("Open CakeOsint.html to view the report.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


