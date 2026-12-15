# -*- coding: utf-8 -*-
"""
Универсальное ядро OpenWrt VPN Master (без привязки к личным данным или конкретной модели).
Поддерживает любые роутеры на OpenWrt 22.03 / 23.05 / 24.10+ с firewall4 (nftables) и >=20 МБ свободного flash.
"""

import base64
import ctypes
import ctypes.wintypes
import datetime
import gzip
import io
import json
import os
import re
import socket
import ssl
import subprocess
import sys
import tarfile
import urllib.parse
import urllib.request

import paramiko


GITHUB_REPO = "maxim-k-1988/openwrt-vpn-master"


REMOTE_DOMAINS_FILE = "/etc/vpn-custom-domains.txt"
REMOTE_MODE_FILE = "/etc/vpn-mode.conf"
REMOTE_APPLY_SCRIPT = "/usr/bin/vpn-apply-domains"
REMOTE_XRAY_BIN = "/usr/bin/xray"
REMOTE_XRAY_CFG = "/etc/xray/config.json"
REMOTE_XRAY_INIT = "/etc/init.d/xray"
REMOTE_META_FILE = "/etc/xray/profile_meta.json"
REMOTE_NFT_FILE = "/etc/nftables.d/90-vpn-redirect.nft"
REMOTE_DNSMASQ_FILE = "/etc/dnsmasq.d/vpn-domains.conf"

MIN_OVERLAY_KB = 20480  # 20 MB minimum free space on /overlay
MIN_RAM_KB = 58000      # ~64 MB minimum total RAM

OPENWRT_XRAY_RELEASES = ["24.10.8", "24.10.5", "24.10.1", "24.10.0"]

DOMAIN_PRESET_GROUPS = [
    {
        "key": "youtube_video",
        "title": "YouTube, видео и кино",
        "desc": "YouTube, Netflix, Vimeo, HDRezka, Filmix, LostFilm",
        "default": True,
        "domains": [
            "youtube.com",
            "youtu.be",
            "googlevideo.com",
            "ytimg.com",
            "youtube-nocookie.com",
            "yt.be",
            "ggpht.com",
            "netflix.com",
            "nflxvideo.net",
            "nflximg.net",
            "nflxso.net",
            "nflxext.com",
            "vimeo.com",
            "rezka.ag",
            "hdrezka.ag",
            "hdrezka.co",
            "filmix.ac",
            "lostfilm.tv",
        ],
    },
    {
        "key": "ai",
        "title": "Нейросети (AI) и Google-сервисы",
        "desc": "ChatGPT, Claude, Gemini, Antigravity, Perplexity, Midjourney, Grok, Cursor, Suno",
        "default": True,
        "domains": [
            "gemini.google.com",
            "generativelanguage.googleapis.com",
            "ai.google.dev",
            "aistudio.google.com",
            "notebooklm.google.com",
            "notebooklm.google",
            "bard.google.com",
            "deepmind.google",
            "deepmind.com",
            "antigravity.google",
            "antigravity.dev",
            "google.com",
            "google.ru",
            "googleapis.com",
            "gstatic.com",
            "googleusercontent.com",
            "withgoogle.com",
            "g.co",
            "goo.gl",
            "google.dev",
            "ai.google",
            "gvt1.com",
            "gvt2.com",
            "clients6.google.com",
            "ogs.google.com",
            "accounts.google.com",
            "oauth2.googleapis.com",
            "cloudcode-pa.googleapis.com",
            "claude.ai",
            "anthropic.com",
            "api.anthropic.com",
            "claude.com",
            "openai.com",
            "api.openai.com",
            "auth.openai.com",
            "chatgpt.com",
            "oaistatic.com",
            "oaiusercontent.com",
            "sora.com",
            "perplexity.ai",
            "grok.com",
            "x.ai",
            "copilot.microsoft.com",
            "cursor.sh",
            "cursor.com",
            "midjourney.com",
            "huggingface.co",
            "elevenlabs.io",
            "mistral.ai",
            "poe.com",
            "character.ai",
            "suno.com",
            "suno.ai",
            "runwayml.com",
        ],
    },
    {
        "key": "social",
        "title": "Соцсети и мессенджеры",
        "desc": "Instagram, Facebook, X (Twitter), Discord, Telegram, WhatsApp, TikTok, LinkedIn, Reddit",
        "default": True,
        "domains": [
            "instagram.com",
            "cdninstagram.com",
            "facebook.com",
            "fbcdn.net",
            "fb.com",
            "fbsbx.com",
            "messenger.com",
            "threads.net",
            "meta.com",
            "meta.ai",
            "whatsapp.com",
            "whatsapp.net",
            "t.me",
            "telegram.org",
            "telegram.me",
            "telegra.ph",
            "telesco.pe",
            "tdesktop.com",
            "discord.com",
            "discord.gg",
            "discordapp.com",
            "discordapp.net",
            "discord.media",
            "discordcdn.com",
            "discordstatus.com",
            "x.com",
            "twitter.com",
            "twimg.com",
            "t.co",
            "tiktok.com",
            "tiktokcdn.com",
            "tiktokv.com",
            "viber.com",
            "signal.org",
            "linkedin.com",
            "licdn.com",
            "pinterest.com",
            "pinimg.com",
            "medium.com",
            "patreon.com",
            "quora.com",
            "reddit.com",
            "redd.it",
            "redditstatic.com",
            "redditmedia.com",
        ],
    },
    {
        "key": "music_games",
        "title": "Музыка и игры",
        "desc": "Spotify, SoundCloud, Roblox, Steam, Epic Games, Supercell",
        "default": False,
        "domains": [
            "spotify.com",
            "scdn.co",
            "soundcloud.com",
            "sndcdn.com",
            "roblox.com",
            "rbxcdn.com",
            "steampowered.com",
            "steamcommunity.com",
            "epicgames.com",
            "ea.com",
            "supercell.com",
            "brawlstars.com",
        ],
    },
    {
        "key": "work_dev",
        "title": "Работа, дизайн и разработка",
        "desc": "Canva, Figma, Notion, GitHub Copilot, JetBrains, Docker, Autodesk, Intel, NVIDIA",
        "default": True,
        "domains": [
            "notion.so",
            "canva.com",
            "figma.com",
            "githubcopilot.com",
            "jetbrains.com",
            "docker.com",
            "docker.io",
            "autodesk.com",
            "miro.com",
            "intel.com",
            "nvidia.com",
        ],
    },
    {
        "key": "news_tools",
        "title": "СМИ, книги, трекеры и проверка IP",
        "desc": "2ip.io, ipinfo.io, Speedtest, RuTracker, Flibusta, Proton, BBC, DW, Meduza",
        "default": True,
        "domains": [
            "2ip.io",
            "ipinfo.io",
            "ifconfig.me",
            "whoer.net",
            "browserleaks.com",
            "speedtest.net",
            "fast.com",
            "proton.me",
            "protonmail.com",
            "rutracker.org",
            "rutracker.net",
            "rutor.info",
            "nnmclub.to",
            "flibusta.is",
            "meduza.io",
            "bbc.com",
            "bbc.co.uk",
            "dw.com",
            "ntc.party",
        ],
    },
]


def default_preset_keys():
    return [g["key"] for g in DOMAIN_PRESET_GROUPS if g.get("default")]


def domains_for_preset_keys(keys):
    key_set = set(keys or [])
    res = set()
    for g in DOMAIN_PRESET_GROUPS:
        if g["key"] in key_set:
            res.update(g["domains"])
    return sorted(res)


DEFAULT_DOMAINS = domains_for_preset_keys(default_preset_keys())

UNIVERSAL_APPLY_SCRIPT = r"""#!/bin/sh
set -e

PERSIST="/etc/dnsmasq.d/vpn-domains.conf"
LIST="/etc/vpn-custom-domains.txt"
MODE_FILE="/etc/vpn-mode.conf"
NFT_FILE="/etc/nftables.d/90-vpn-redirect.nft"

MODE="selective"
if [ -f "$MODE_FILE" ]; then
    MODE=$(tr -d ' \r\n\t' < "$MODE_FILE")
fi
case "$MODE" in
    selective|all_except_ru|all) ;;
    *) MODE="selective" ;;
esac

# Detect upstream DNS from WAN resolv.conf.auto (works for BOTH main router and cascade!)
UPSTREAM_DNS=""
for f in /tmp/resolv.conf.d/resolv.conf.auto /tmp/resolv.conf.auto; do
    if [ -f "$f" ]; then
        UPSTREAM_DNS=$(awk '/^nameserver[[:space:]]+[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+/{print $2; exit}' "$f")
        [ -n "$UPSTREAM_DNS" ] && break
    fi
done
if [ -z "$UPSTREAM_DNS" ]; then
    UPSTREAM_DNS=$(ip route | awk '/^default /{print $3; exit}')
fi
[ -z "$UPSTREAM_DNS" ] && UPSTREAM_DNS="1.1.1.1"

# Collect VPN server hostnames from Xray config so they ALWAYS bypass FakeDNS
VPN_HOSTS="pool.ntp.org sslip.io"
if [ -f /etc/xray/config.json ]; then
    EXTRA_HOSTS=$(grep -oE '"(serverName|address)"[[:space:]]*:[[:space:]]*"[^"]+"' /etc/xray/config.json \
        | sed -E 's/.*"([^"]+)"$/\1/' \
        | grep -E '\.[a-zA-Z]{2,}$' | sort -u)
    VPN_HOSTS="$VPN_HOSTS $EXTRA_HOSTS"
fi

mkdir -p /etc/dnsmasq.d /etc/nftables.d

if [ "$MODE" = "selective" ]; then
    {
        echo "# Mode: selective (auto-generated by /usr/bin/vpn-apply-domains)"
        grep -Ev '^\s*(#|$)' "$LIST" | sort -u | while read -r d; do
            echo "server=/$d/127.0.0.1#5353"
        done
        for h in $VPN_HOSTS; do
            echo "server=/$h/$UPSTREAM_DNS"
        done | sort -u
    } > "$PERSIST"

    cat << 'EOF' > "$NFT_FILE"
# Mode: selective (FakeDNS 198.18.0.0/15 + Telegram static CIDRs + DNS Hijack)
chain vpn_prerouting {
    type nat hook prerouting priority dstnat - 5; policy accept;

    iifname "br-lan" udp dport 53 redirect to :53
    iifname "br-lan" tcp dport 53 redirect to :53

    iifname "br-lan" ip daddr {
        198.18.0.0/15,
        91.108.4.0/22,
        91.108.8.0/22,
        91.108.12.0/22,
        91.108.16.0/22,
        91.108.20.0/22,
        91.108.56.0/22,
        149.154.160.0/20,
        185.76.151.0/24
    } meta l4proto tcp redirect to :12345
}

chain vpn_quic_reject {
    type filter hook forward priority filter - 5; policy accept;
    iifname "br-lan" ip daddr 198.18.0.0/15 udp dport 443 reject
    iifname "br-lan" tcp dport 853 reject
    iifname "br-lan" udp dport 853 reject
    iifname "br-lan" ip daddr { 1.1.1.1, 1.0.0.1, 8.8.8.8, 8.8.4.4, 9.9.9.9 } tcp dport 443 reject
    iifname "br-lan" ip daddr { 1.1.1.1, 1.0.0.1, 8.8.8.8, 8.8.4.4, 9.9.9.9 } udp dport 443 reject
}
EOF

elif [ "$MODE" = "all_except_ru" ]; then
    {
        echo "# Mode: all_except_ru (all foreign traffic via VPN, .ru/.rf/.su/.by direct)"
        echo "no-resolv"
        echo "server=127.0.0.1#5353"
        echo "server=/ru/$UPSTREAM_DNS"
        echo "server=/xn--p1ai/$UPSTREAM_DNS"
        echo "server=/su/$UPSTREAM_DNS"
        echo "server=/by/$UPSTREAM_DNS"
        echo "server=/google.ru/127.0.0.1#5353"
        for h in $VPN_HOSTS; do
            echo "server=/$h/$UPSTREAM_DNS"
        done | sort -u
    } > "$PERSIST"

    cat << 'EOF' > "$NFT_FILE"
# Mode: all_except_ru (FakeDNS 198.18.0.0/15 + Telegram static CIDRs + DNS Hijack)
chain vpn_prerouting {
    type nat hook prerouting priority dstnat - 5; policy accept;

    iifname "br-lan" udp dport 53 redirect to :53
    iifname "br-lan" tcp dport 53 redirect to :53

    iifname "br-lan" ip daddr {
        198.18.0.0/15,
        91.108.4.0/22,
        91.108.8.0/22,
        91.108.12.0/22,
        91.108.16.0/22,
        91.108.20.0/22,
        91.108.56.0/22,
        149.154.160.0/20,
        185.76.151.0/24
    } meta l4proto tcp redirect to :12345
}

chain vpn_quic_reject {
    type filter hook forward priority filter - 5; policy accept;
    iifname "br-lan" ip daddr 198.18.0.0/15 udp dport 443 reject
    iifname "br-lan" tcp dport 853 reject
    iifname "br-lan" udp dport 853 reject
    iifname "br-lan" ip daddr { 1.1.1.1, 1.0.0.1, 8.8.8.8, 8.8.4.4, 9.9.9.9 } tcp dport 443 reject
    iifname "br-lan" ip daddr { 1.1.1.1, 1.0.0.1, 8.8.8.8, 8.8.4.4, 9.9.9.9 } udp dport 443 reject
}
EOF

else
    {
        echo "# Mode: all (100% all external traffic via VPN)"
        echo "no-resolv"
        echo "server=127.0.0.1#5353"
        for h in $VPN_HOSTS; do
            echo "server=/$h/$UPSTREAM_DNS"
        done | sort -u
    } > "$PERSIST"

    cat << 'EOF' > "$NFT_FILE"
# Mode: all (100% all external TCP traffic from LAN -> Xray, local subnets excluded)
chain vpn_prerouting {
    type nat hook prerouting priority dstnat - 5; policy accept;

    iifname "br-lan" udp dport 53 redirect to :53
    iifname "br-lan" tcp dport 53 redirect to :53

    iifname "br-lan" ip daddr != {
        0.0.0.0/8,
        10.0.0.0/8,
        100.64.0.0/10,
        127.0.0.0/8,
        169.254.0.0/16,
        172.16.0.0/12,
        192.168.0.0/16,
        224.0.0.0/4,
        240.0.0.0/4
    } meta l4proto tcp redirect to :12345
}

chain vpn_quic_reject {
    type filter hook forward priority filter - 5; policy accept;
    iifname "br-lan" ip daddr != {
        10.0.0.0/8,
        127.0.0.0/8,
        172.16.0.0/12,
        192.168.0.0/16
    } udp dport 443 reject
    iifname "br-lan" tcp dport 853 reject
    iifname "br-lan" udp dport 853 reject
    iifname "br-lan" ip daddr { 1.1.1.1, 1.0.0.1, 8.8.8.8, 8.8.4.4, 9.9.9.9 } tcp dport 443 reject
    iifname "br-lan" ip daddr { 1.1.1.1, 1.0.0.1, 8.8.8.8, 8.8.4.4, 9.9.9.9 } udp dport 443 reject
}
EOF
fi

/etc/init.d/dnsmasq restart
/etc/init.d/firewall restart
sync
echo "Mode=$MODE | UpstreamDNS=$UPSTREAM_DNS | Applied $(wc -l < "$PERSIST") dnsmasq rules."
"""


def app_base_dir() -> str:
    """Папка, где лежит сам .exe или .pyw (для сохранения бэкапов и кэша)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def is_ipv4(s: str) -> bool:
    parts = s.strip().split(".")
    return len(parts) == 4 and all(p.isdigit() and 0 <= int(p) <= 255 for p in parts)


def is_private_ipv4(s: str) -> bool:
    if not is_ipv4(s):
        return False
    a, b, c, d = (int(x) for x in s.strip().split("."))
    if d in (0, 255):
        return False
    return (a == 192 and b == 168) or (a == 10) or (a == 172 and 16 <= b <= 31)


def detect_default_gateway():
    """Быстро (~30 мс) определяет локальный IP шлюза (роутера) на Windows, игнорируя VPN-туннели."""
    # 1. Быстрый путь через нативный route.exe (~0.03 сек, без запуска PowerShell!)
    if os.name == "nt":
        try:
            out = subprocess.run(
                ["route", "print", "-4", "0.0.0.0"],
                capture_output=True,
                timeout=3,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).stdout.decode("utf-8", errors="ignore")
            candidates = []
            for line in out.splitlines():
                parts = line.split()
                if len(parts) >= 5 and parts[0] == "0.0.0.0" and parts[1] == "0.0.0.0":
                    gw = parts[2]
                    if is_private_ipv4(gw) and not gw.startswith("172.19."):
                        try:
                            metric = int(parts[4])
                        except Exception:
                            metric = 999
                        # Приоритет обычным домашним сетям 192.168.x.x
                        prio = 0 if gw.startswith("192.168.") else 1
                        candidates.append((prio, metric, gw))
            if candidates:
                candidates.sort()
                return candidates[0][2]
        except Exception:
            pass

    # 2. Резервный путь через PowerShell
    try:
        cmd = (
            "Get-NetRoute -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | "
            "Where-Object { $_.NextHop -match '^(192\\.168\\.|10\\.|172\\.(1[6-9]|2[0-9]|3[0-1])\\.)' } | "
            "Sort-Object RouteMetric | Select-Object -First 1 -ExpandProperty NextHop"
        )
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.decode("utf-8", errors="ignore").strip()
        if is_private_ipv4(out):
            return out
    except Exception:
        pass
    return "192.168.1.1"


def probe_router_web(host: str):
    """
    Если SSH (порт 22) недоступен, безопасно проверяет веб-интерфейс роутера (только GET),
    чтобы понять: это OpenWrt с выключенным SSH или заводская прошивка производителя.
    Возвращает dict(kind, title, advice).
    """
    host = host.strip()
    src_ip = find_local_ip_for_subnet(host)

    def http_get(port: int, path: str, use_tls: bool = False):
        s = socket.create_connection((host, port), timeout=3, source_address=(src_ip, 0) if src_ip else None)
        try:
            if use_tls:
                ctx = ssl._create_unverified_context()
                s = ctx.wrap_socket(s, server_hostname=host)
            req = f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUser-Agent: OpenWrtVPNMaster/1.0\r\nConnection: close\r\n\r\n"
            s.sendall(req.encode("ascii"))
            chunks = []
            while sum(len(c) for c in chunks) < 16384:
                d = s.recv(4096)
                if not d:
                    break
                chunks.append(d)
            return b"".join(chunks).decode("utf-8", errors="ignore")
        finally:
            try:
                s.close()
            except Exception:
                pass

    # 1. Проверяем API заводской Xiaomi MiWiFi
    try:
        raw_mi = http_get(80, "/cgi-bin/luci/api/xqsystem/init_info", use_tls=False)
        if '"romversion"' in raw_mi and '"hardware"' in raw_mi:
            body = raw_mi.split("\r\n\r\n", 1)[-1].strip()
            j = json.loads(body)
            hw = j.get("hardware", "?")
            rom = j.get("romversion", "?")
            name = j.get("displayName") or j.get("model") or "Xiaomi"
            return {
                "kind": "stock_xiaomi",
                "title": f"Обнаружена заводская прошивка Xiaomi: {name} ({hw}, прошивка {rom})",
                "advice": (
                    f"На роутере {host} установлена заводская прошивка Xiaomi ({name}, плата {hw}, версия {rom}), "
                    "а не чистая OpenWrt. Роутер не тронут и работает как прежде.\n\n"
                    "Что нужно сделать, чтобы установить это приложение:\n"
                    "1. Проверьте, поддерживает ли ваша модель и именно ваша аппаратная ревизия "
                    f"({hw}) чистую OpenWrt 22.03+: https://toh.openwrt.org (или тему модели на 4PDA).\n"
                    "2. Прошейте роутер на OpenWrt 22.03 / 23.05 / 24.10+ (убедитесь, что у модели >= 128 МБ RAM "
                    "и >= 32 МБ флеш-памяти).\n"
                    "3. Альтернатива без риска для основного интернета: подключите недорогой второй роутер с уже "
                    "установленной OpenWrt кабелем к вашему основному роутеру и настройте его в режиме "
                    "«Второй роутер каскадом»."
                ),
            }
    except Exception:
        pass

    # 2. Проверяем главную страницу HTTP и HTTPS
    combined = ""
    for port, tls in ((80, False), (443, True)):
        try:
            resp = http_get(port, "/", use_tls=tls)
            combined += "\n" + resp
        except Exception:
            continue

    low = combined.lower()
    if not combined.strip():
        return {
            "kind": "unreachable",
            "title": f"Роутер {host} не отвечает ни по SSH (22), ни по веб-интерфейсу (80/443)",
            "advice": (
                f"Не удалось достучаться до адреса {host}.\n\n"
                "Что проверить:\n"
                "1. Нажмите кнопку «Найти IP» рядом с полем адреса — возможно, у вашего роутера другой IP "
                "(например, 192.168.0.1, 192.168.31.1 или 192.168.2.1).\n"
                "2. Убедитесь, что компьютер подключён именно к Wi-Fi или LAN-порту нужного роутера.\n"
                "3. Если на ПК включён VPN в режиме TUN, попробуйте на время настройки отключить его "
                "или подключиться к роутеру кабелем."
            ),
        }

    # OpenWrt / ImmortalWrt / X-Wrt (LuCI) с выключенным SSH
    if "luci" in low or "openwrt" in low or "immortalwrt" in low or "x-wrt" in low:
        return {
            "kind": "openwrt_no_ssh",
            "title": f"На {host} обнаружена прошивка OpenWrt (LuCI), но доступ по SSH выключен",
            "advice": (
                "Хорошая новость: на вашем роутере действительно стоит OpenWrt!\n"
                "Просто сейчас закрыт порт SSH (22), через который программа настраивает роутер.\n\n"
                "Как включить SSH за 30 секунд:\n"
                f"1. Откройте в браузере веб-панель роутера: http://{host}\n"
                "2. Перейдите в меню: Система (System) → Администрирование (Administration) → Доступ по SSH (SSH Access).\n"
                "3. Выберите Интерфейс: «lan», Порт: «22», включите «Аутентификация по паролю».\n"
                "4. Нажмите «Сохранить и применить».\n"
                "5. Вернитесь сюда и снова нажмите «1. Проверить роутер»!"
            ),
        }

    # Распознавание популярных заводских брендов
    vendor = "заводская прошивка производителя"
    is_keenetic = False
    for key, label in [
        ("keenetic", "Keenetic (KeeneticOS)"),
        ("ndm", "Keenetic (KeeneticOS)"),
        ("tp-link", "TP-Link"),
        ("tplink", "TP-Link"),
        ("asus", "ASUS"),
        ("mercusys", "Mercusys"),
        ("d-link", "D-Link"),
        ("dlink", "D-Link"),
        ("tenda", "Tenda"),
        ("mikrotik", "MikroTik (RouterOS)"),
        ("huawei", "Huawei"),
        ("zyxel", "Zyxel"),
        ("miwifi", "Xiaomi (MiWiFi)"),
    ]:
        if key in low:
            vendor = label
            if key in ("keenetic", "ndm"):
                is_keenetic = True
            break

    extra_keenetic = (
        "\n• Примечание для Keenetic: прошивать Keenetic в OpenWrt обычно не нужно — "
        "у KeeneticOS есть собственные встроенные клиенты VPN (WireGuard / AmneziaWG) и пакеты Entware.\n"
        if is_keenetic
        else ""
    )

    return {
        "kind": "stock_other",
        "title": f"На {host} обнаружена заводская прошивка: {vendor}",
        "advice": (
            f"На роутере {host} установлена {vendor}, а не чистая OpenWrt.\n"
            "Роутер не тронут и продолжает работать в обычном режиме.\n\n"
            "Что делать, чтобы пользоваться этим приложением:\n"
            "1. Проверьте, поддерживает ли ваша модель роутера установку OpenWrt 22.03+: "
            "https://toh.openwrt.org (или https://firmware-selector.openwrt.org).\n"
            "2. Требования к роутеру для стабильной работы VPN: OpenWrt 22.03 / 23.05 / 24.10+, "
            "от 128 МБ RAM и от 20 МБ свободной флеш-памяти.\n"
            "3. Самый простой и безопасный путь (чтобы не рисковать основным интернетом): "
            "использовать отдельный недорогой роутер с уже установленной OpenWrt, подключить его коротким "
            "кабелем к вашему основному роутеру и настроить здесь через режим «Второй роутер каскадом»."
            f"{extra_keenetic}"
        ),
    }


def find_local_ip_for_subnet(router_host: str):
    """Находит локальный IP ПК в той же /24 подсети, что и роутер (работает в обход VPN на ПК)."""
    parts = router_host.strip().split(".")
    if len(parts) != 4:
        return None
    prefix = ".".join(parts[:3]) + "."
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if ip.startswith(prefix):
                return ip
    except Exception:
        pass
    try:
        cmd = (
            "(Get-NetIPAddress -AddressFamily IPv4 | "
            f"Where-Object {{ $_.IPAddress -like '{prefix}*' -and "
            "(Get-NetAdapter -InterfaceIndex $_.InterfaceIndex).Status -eq 'Up' }}).IPAddress"
        )
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command", cmd],
            capture_output=True,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.decode("utf-8", errors="ignore").strip()
        for line in out.splitlines():
            ip = line.strip()
            if ip.startswith(prefix):
                return ip
    except Exception:
        pass
    return None


def flush_windows_dns():
    try:
        subprocess.run(
            ["ipconfig", "/flushdns"],
            capture_output=True,
            timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass


def normalize_domain(raw: str, protected_hosts=None):
    """Преобразует URL/строку в чистый домен нижнего регистра или возвращает (None, причина)."""
    s = raw.strip()
    if not s or s.startswith("#"):
        return None, "пустая строка"
    if "://" in s:
        parsed = urllib.parse.urlparse(s)
        host = parsed.hostname or ""
    else:
        s_clean = s.split("/")[0].split("?")[0].split("#")[0].split(":")[0]
        host = s_clean.strip()
    host = host.lower().strip(".")
    if host.startswith("www.") and host.count(".") >= 2:
        host = host[4:]
    if not host or "." not in host:
        return None, f"«{raw}» не похоже на домен (пример: 2ip.io)"
    if not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+", host):
        return None, f"недопустимые символы в «{host}» (кириллицу вводите в punycode xn--...)"
    forbidden = {"sslip.io", "pool.ntp.org"}
    if protected_hosts:
        forbidden.update(h.lower().strip(".") for h in protected_hosts if h)
    if host in forbidden or any(host.endswith("." + f) for f in forbidden):
        return None, f"«{host}» — служебный домен VPN/NTP, добавлять нельзя (сломает туннель)"
    return host, None


def parse_vless_uri(uri: str, idx: int):
    """Разбирает vless:// ссылку в структуру узла для Xray."""
    u = urllib.parse.urlparse(uri.strip())
    if u.scheme.lower() != "vless" or not u.hostname or not u.username:
        return None
    qs = urllib.parse.parse_qs(u.query)
    q = {k: v[0] for k, v in qs.items()}
    name = urllib.parse.unquote(u.fragment).strip() if u.fragment else f"Сервер #{idx} ({u.hostname})"
    name = re.sub(r"\s+", " ", name).strip()
    return {
        "tag": f"node-{idx}",
        "name": name,
        "protocol": "vless",
        "uuid": u.username,
        "host": u.hostname,
        "port": u.port or 443,
        "sni": q.get("sni", u.hostname),
        "fp": q.get("fp", "chrome"),
        "alpn": [a.strip() for a in q.get("alpn", "h2").split(",") if a.strip()],
        "type": q.get("type", "tcp").lower(),
        "mode": q.get("mode", "auto"),
        "path": q.get("path", "/"),
        "xhost": q.get("host", u.hostname),
        "serviceName": q.get("serviceName", ""),
        "security": q.get("security", "tls").lower(),
        "encryption": q.get("encryption", "none"),
        "flow": q.get("flow", ""),
        "pbk": q.get("pbk", ""),
        "sid": q.get("sid", ""),
        "spx": q.get("spx", "/"),
    }


def parse_profile_text(raw_text: str):
    """Разбирает текст подписки (base64 или plain vless:// строки) в список узлов."""
    s = raw_text.strip()
    if not s:
        return []
    if "://" not in s:
        cleaned = re.sub(r"\s+", "", s)
        pad = "=" * ((4 - len(cleaned) % 4) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                dec = decoder(cleaned + pad).decode("utf-8", errors="ignore")
                if "://" in dec:
                    s = dec
                    break
            except Exception:
                pass

    nodes = []
    idx = 1
    for line in s.splitlines():
        line = line.strip()
        if line.lower().startswith("vless://"):
            node = parse_vless_uri(line, idx)
            if node:
                nodes.append(node)
                idx += 1
    return nodes


def fetch_subscription_url(url: str):
    req = urllib.request.Request(url.strip(), headers={"User-Agent": "v2rayN/6.45"})
    raw = urllib.request.urlopen(req, timeout=15).read().decode("utf-8", errors="ignore")
    return parse_profile_text(raw)


def node_to_xray_outbound(n: dict, xhttp_mode_override: str = "profile"):
    addr = n["host"]
    if addr.endswith(".sslip.io"):
        ip_part = addr[: -len(".sslip.io")]
        if is_ipv4(ip_part):
            addr = ip_part

    user_obj = {
        "id": n["uuid"],
        "encryption": n.get("encryption", "none"),
    }
    if n.get("flow"):
        user_obj["flow"] = n["flow"]

    net_type = n.get("type", "xhttp")
    sec = n.get("security", "tls")

    stream = {
        "network": net_type,
        "security": sec,
    }

    if sec == "tls":
        tls_cfg = {
            "serverName": n.get("sni") or n["host"],
            "fingerprint": n.get("fp") or "chrome",
        }
        if n.get("alpn"):
            tls_cfg["alpn"] = n["alpn"]
        stream["tlsSettings"] = tls_cfg
    elif sec == "reality":
        stream["realitySettings"] = {
            "serverName": n.get("sni") or n["host"],
            "fingerprint": n.get("fp") or "chrome",
            "publicKey": n.get("pbk", ""),
            "shortId": n.get("sid", ""),
            "spiderX": n.get("spx", "/"),
        }

    if net_type == "xhttp":
        mode = n.get("mode", "auto")
        if xhttp_mode_override in ("auto", "packet-up"):
            mode = xhttp_mode_override
        stream["xhttpSettings"] = {
            "host": n.get("xhost") or n["host"],
            "path": n.get("path") or "/",
            "mode": mode,
        }
    elif net_type == "ws":
        stream["wsSettings"] = {
            "path": n.get("path") or "/",
            "headers": {"Host": n.get("xhost") or n["host"]},
        }
    elif net_type == "grpc":
        stream["grpcSettings"] = {
            "serviceName": n.get("serviceName") or n.get("path", "").lstrip("/"),
        }

    return {
        "tag": n["tag"],
        "protocol": "vless",
        "settings": {
            "vnext": [
                {
                    "address": addr,
                    "port": int(n.get("port", 443)),
                    "users": [user_obj],
                }
            ]
        },
        "streamSettings": stream,
    }


def extract_nodes_from_xray_cfg(cfg: dict, meta: dict):
    name_map = {n["tag"]: n.get("name", n["tag"]) for n in meta.get("nodes", []) if "tag" in n}
    nodes = []
    for ob in cfg.get("outbounds", []):
        if ob.get("protocol") != "vless":
            continue
        tag = ob.get("tag", f"node-{len(nodes)+1}")
        vnext = (ob.get("settings", {}).get("vnext") or [{}])[0]
        user = (vnext.get("users") or [{}])[0]
        st = ob.get("streamSettings", {})
        tls = st.get("tlsSettings", {})
        real = st.get("realitySettings", {})
        xh = st.get("xhttpSettings", {})
        ws = st.get("wsSettings", {})
        gr = st.get("grpcSettings", {})
        sec = st.get("security", "tls")
        sni = tls.get("serverName") or real.get("serverName") or vnext.get("address", "")
        host_val = xh.get("host") or ws.get("headers", {}).get("Host") or sni or vnext.get("address", "")
        path_val = xh.get("path") or ws.get("path") or gr.get("serviceName") or "/"
        nodes.append({
            "tag": tag,
            "name": name_map.get(tag) or f"{tag} ({host_val} {path_val})",
            "protocol": "vless",
            "uuid": user.get("id", ""),
            "host": host_val or vnext.get("address", ""),
            "port": vnext.get("port", 443),
            "sni": sni,
            "fp": tls.get("fingerprint") or real.get("fingerprint") or "chrome",
            "alpn": tls.get("alpn", ["h2"]),
            "type": st.get("network", "xhttp"),
            "mode": xh.get("mode", "auto"),
            "path": path_val,
            "xhost": host_val,
            "serviceName": gr.get("serviceName", ""),
            "security": sec,
            "encryption": user.get("encryption", "none"),
            "flow": user.get("flow", ""),
            "pbk": real.get("publicKey", ""),
            "sid": real.get("shortId", ""),
            "spx": real.get("spiderX", "/"),
        })

    selected_tag = "auto"
    for rule in cfg.get("routing", {}).get("rules", []):
        if "redir-in" in rule.get("inboundTag", []):
            selected_tag = rule["outboundTag"] if rule.get("outboundTag") else "auto"
            break
    return nodes, selected_tag


def build_xray_config(base_cfg: dict, nodes: list, selected_tag: str, xhttp_mode_override: str):
    if not nodes:
        raise ValueError("Список серверов пуст.")
    proxy_tags = [n["tag"] for n in nodes]
    if selected_tag != "auto" and selected_tag not in proxy_tags:
        selected_tag = "auto"

    direct_domains = {"domain:sslip.io", "domain:pool.ntp.org"}
    for n in nodes:
        for h in (n.get("host", ""), n.get("sni", "")):
            h = h.strip().lower()
            if h and not is_ipv4(h) and "." in h:
                parts = h.split(".")
                direct_domains.add(f"domain:{'.'.join(parts[-2:])}")
                direct_domains.add(f"domain:{h}")

    outbounds = [node_to_xray_outbound(n, xhttp_mode_override) for n in nodes]
    outbounds.append({"tag": "direct", "protocol": "freedom"})
    outbounds.append({"tag": "dns-out", "protocol": "dns"})

    cfg = json.loads(json.dumps(base_cfg)) if base_cfg else {}
    cfg["log"] = {"loglevel": "warning"}
    cfg["fakedns"] = [{"ipPool": "198.18.0.0/15", "poolSize": 4096}]
    # Используем системный localhost DNS роутера для доменов самих серверов (dnsmasq отправляет их в UPSTREAM_DNS)
    cfg["dns"] = {
        "servers": [
            {
                "address": "localhost",
                "domains": sorted(direct_domains),
                "skipFallback": True,
            },
            "fakedns",
        ],
        "queryStrategy": "UseIPv4",
    }
    cfg["inbounds"] = [
        {
            "tag": "dns-in",
            "listen": "127.0.0.1",
            "port": 5353,
            "protocol": "dokodemo-door",
            "settings": {"address": "1.1.1.1", "port": 53, "network": "udp"},
        },
        {
            "tag": "redir-in",
            "listen": "0.0.0.0",
            "port": 12345,
            "protocol": "dokodemo-door",
            "settings": {"network": "tcp", "followRedirect": True},
            "sniffing": {"enabled": True, "destOverride": ["fakedns", "http", "tls"], "routeOnly": False},
        },
        {
            "tag": "http-test",
            "listen": "127.0.0.1",
            "port": 10809,
            "protocol": "http",
        },
    ]
    cfg["outbounds"] = outbounds
    cfg["observatory"] = {
        "subjectSelector": proxy_tags,
        "probeURL": "https://www.gstatic.com/generate_204",
        "probeInterval": "1m",
        "enableConcurrency": True,
    }

    target_redir = {"balancerTag": "vpn-auto"} if selected_tag == "auto" else {"outboundTag": selected_tag}
    cfg["routing"] = {
        "domainStrategy": "AsIs",
        "balancers": [
            {
                "tag": "vpn-auto",
                "selector": proxy_tags,
                "strategy": {"type": "leastPing"},
            }
        ],
        "rules": [
            {"type": "field", "inboundTag": ["dns-in"], "outboundTag": "dns-out"},
            {"type": "field", "inboundTag": ["redir-in"], **target_redir},
            {"type": "field", "inboundTag": ["http-test"], **target_redir},
        ],
    }
    return cfg


def find_xray_ipk_for_arch(arch: str):
    """Ищет официальный xray-core_*.ipk на downloads.openwrt.org для указанной архитектуры CPU."""
    arch = arch.strip()
    if not arch:
        return None
    for rel in OPENWRT_XRAY_RELEASES:
        base = f"https://downloads.openwrt.org/releases/{rel}/packages/{arch}/packages"
        try:
            raw = gzip.decompress(urllib.request.urlopen(f"{base}/Packages.gz", timeout=12).read()).decode("utf-8", "ignore")
            for blk in raw.split("\n\n"):
                if "Package: xray-core\n" in blk:
                    fname, ver, size = None, "", 0
                    for line in blk.splitlines():
                        if line.startswith("Filename: "):
                            fname = line.split(": ", 1)[1].strip()
                        elif line.startswith("Version: "):
                            ver = line.split(": ", 1)[1].strip()
                        elif line.startswith("Size: "):
                            size = int(line.split(": ", 1)[1].strip())
                    if fname:
                        return {"release": rel, "version": ver, "filename": fname, "size": size, "url": f"{base}/{fname}"}
        except Exception:
            continue
    return None


def download_and_extract_xray(ipk_info: dict, log_cb=None):
    """Скачивает xray-core .ipk в локальный кэш и извлекает бинарник usr/bin/xray."""
    cache_dir = os.path.join(app_base_dir(), "cache")
    os.makedirs(cache_dir, exist_ok=True)
    ipk_path = os.path.join(cache_dir, ipk_info["filename"])
    bin_path = os.path.join(cache_dir, f"xray_{ipk_info['filename']}.bin")

    if os.path.exists(bin_path) and os.path.getsize(bin_path) > 1_000_000:
        if log_cb:
            log_cb(f"Найден кэшированный бинарник Xray ({os.path.getsize(bin_path) // 1024 // 1024} МБ).")
        return bin_path

    if log_cb:
        log_cb(f"Скачиваю {ipk_info['filename']} ({round(ipk_info['size'] / 1024 / 1024, 1)} МБ)...")

    # Скачиваем через urllib (работает без внешних утилит и поддерживает прогресс)
    req = urllib.request.Request(ipk_info["url"], headers={"User-Agent": "OpenWrtVPNMaster/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp, open(ipk_path, "wb") as f:
        total = int(resp.headers.get("Content-Length") or ipk_info["size"] or 0)
        got = 0
        last_pct = -1
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if total > 0 and log_cb:
                pct = int(got * 100 / total)
                if pct >= last_pct + 20:
                    last_pct = pct
                    log_cb(f"  Загрузка Xray: {pct}% ({round(got / 1024 / 1024, 1)} / {round(total / 1024 / 1024, 1)} МБ)")

    if log_cb:
        log_cb("Извлекаю бинарник usr/bin/xray из архива .ipk...")

    with tarfile.open(ipk_path, "r:*") as outer:
        data_member = next(m for m in outer.getmembers() if "data.tar" in m.name)
        data_bytes = outer.extractfile(data_member).read()
    with tarfile.open(fileobj=io.BytesIO(data_bytes), mode="r:*") as inner:
        bin_member = next(m for m in inner.getmembers() if m.name.endswith("bin/xray") and m.size > 1_000_000)
        with inner.extractfile(bin_member) as src, open(bin_path, "wb") as dst:
            dst.write(src.read())

    if log_cb:
        log_cb(f"Бинарник Xray готов ({round(os.path.getsize(bin_path) / 1024 / 1024, 1)} МБ).")
    return bin_path


class RouterClient:
    def __init__(self, host: str, user: str, password: str):
        self.host = host.strip()
        self.user = user.strip() or "root"
        self.password = password

    def _connect(self):
        src_ip = find_local_ip_for_subnet(self.host)
        sock = socket.create_connection(
            (self.host, 22),
            timeout=8,
            source_address=(src_ip, 0) if src_ip else None,
        )
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
        try:
            client.connect(
                self.host,
                username=self.user,
                password=self.password,
                sock=sock,
                timeout=8,
                banner_timeout=8,
                auth_timeout=8,
                look_for_keys=False,
                allow_agent=False,
            )
            return client
        except paramiko.AuthenticationException:
            # Всегда закрываем client и sock, чтобы не упереться в лимит Dropbear (MAX_UNAUTH_PER_IP=5)
            try:
                client.close()
            except Exception:
                pass
            try:
                sock.close()
            except Exception:
                pass
            if self.password == "":
                # Попытка входа без пароля (OpenWrt по умолчанию до задания пароля)
                sock2 = socket.create_connection(
                    (self.host, 22),
                    timeout=8,
                    source_address=(src_ip, 0) if src_ip else None,
                )
                tr = None
                try:
                    tr = paramiko.Transport(sock2)
                    tr.start_client(timeout=8)
                    tr.auth_none(self.user)
                    client2 = paramiko.SSHClient()
                    client2.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                    client2._transport = tr
                    return client2
                except Exception:
                    try:
                        if tr is not None:
                            tr.close()
                    except Exception:
                        pass
                    try:
                        sock2.close()
                    except Exception:
                        pass
                    raise
            raise
        except Exception:
            try:
                client.close()
            except Exception:
                pass
            try:
                sock.close()
            except Exception:
                pass
            raise

    def _exec(self, client, cmd: str, timeout: int = 45):
        _, stdout, stderr = client.exec_command(cmd, timeout=timeout)
        stdout.channel.settimeout(timeout)
        stderr.channel.settimeout(timeout)
        out = stdout.read().decode("utf-8", "ignore").strip()
        err = stderr.read().decode("utf-8", "ignore").strip()
        rc = stdout.channel.recv_exit_status()
        return rc, out, err

    def _put_bytes(self, client, data: bytes, remote_path: str, progress_cb=None):
        chan = client.get_transport().open_session()
        chan.exec_command(f"cat > '{remote_path}'")
        total = len(data)
        sent = 0
        last_pct = -1
        mv = memoryview(data)
        while sent < total:
            end = min(sent + 32768, total)
            chan.sendall(mv[sent:end])
            sent = end
            if progress_cb and total > 1_000_000:
                pct = int(sent * 100 / total)
                if pct >= last_pct + 25:
                    last_pct = pct
                    progress_cb(f"  Отправка на роутер: {pct}%")
        chan.shutdown_write()
        rc = chan.recv_exit_status()
        err = chan.recv_stderr(4096).decode("utf-8", "ignore").strip()
        chan.close()
        if rc != 0:
            raise RuntimeError(f"Ошибка записи {remote_path} (код {rc}): {err}")

    def preflight_check(self):
        """Безопасная проверка роутера (ТОЛЬКО ЧТЕНИЕ) перед установкой."""
        client = self._connect()
        try:
            cmd = r"""
MODEL=$(cat /tmp/sysinfo/model 2>/dev/null || echo "Неизвестно")
REL=$(. /etc/openwrt_release 2>/dev/null; echo "$DISTRIB_RELEASE")
ARCH=$(. /etc/openwrt_release 2>/dev/null; echo "$DISTRIB_ARCH")
TARGET=$(. /etc/openwrt_release 2>/dev/null; echo "$DISTRIB_TARGET")
FW4=$( [ -x /sbin/fw4 ] && echo "1" || echo "0" )
NFT=$( nft list tables >/dev/null 2>&1 && echo "1" || echo "0" )
DNSMASQ=$( [ -x /usr/sbin/dnsmasq ] && echo "1" || echo "0" )
CA=$( [ -f /etc/ssl/certs/ca-certificates.crt ] && echo "1" || echo "0" )
OVL_AVAIL_KB=$(df -k /overlay 2>/dev/null | awk 'NR==2{print $4}')
[ -z "$OVL_AVAIL_KB" ] && OVL_AVAIL_KB=$(df -k / 2>/dev/null | awk 'NR==2{print $4}')
RAM_TOTAL_KB=$(awk '/MemTotal/{print $2}' /proc/meminfo 2>/dev/null || echo 0)
RAM_AVAIL_KB=$(awk '/MemAvailable/{print $2}' /proc/meminfo 2>/dev/null || echo 0)
LAN_IP=$(uci get network.lan.ipaddr 2>/dev/null || echo "")
XRAY_VER=$( [ -x /usr/bin/xray ] && /usr/bin/xray version 2>/dev/null | head -n 1 || echo "" )
WIFI_COUNT=$(uci show wireless 2>/dev/null | grep -c '=wifi-iface' || echo 0)
echo "MODEL=$MODEL"
echo "REL=$REL"
echo "ARCH=$ARCH"
echo "TARGET=$TARGET"
echo "FW4=$FW4"
echo "NFT=$NFT"
echo "DNSMASQ=$DNSMASQ"
echo "CA=$CA"
echo "OVL_AVAIL_KB=$OVL_AVAIL_KB"
echo "RAM_TOTAL_KB=$RAM_TOTAL_KB"
echo "RAM_AVAIL_KB=$RAM_AVAIL_KB"
echo "LAN_IP=$LAN_IP"
echo "XRAY_VER=$XRAY_VER"
echo "WIFI_COUNT=$WIFI_COUNT"
"""
            _, out, _ = self._exec(client, cmd)
            info = {}
            for line in out.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    info[k.strip()] = v.strip()

            ovl_kb = int(info.get("OVL_AVAIL_KB") or 0)
            ram_kb = int(info.get("RAM_TOTAL_KB") or 0)
            ram_avail_kb = int(info.get("RAM_AVAIL_KB") or 0)
            has_xray = bool(info.get("XRAY_VER"))

            checks = []
            blockers = []

            if info.get("REL"):
                checks.append((True, f"OpenWrt {info['REL']} ({info.get('MODEL')})"))
            else:
                checks.append((False, "Это не OpenWrt (не найден /etc/openwrt_release)"))
                blockers.append("Роутер не работает на OpenWrt.")

            if info.get("FW4") == "1" and info.get("NFT") == "1":
                checks.append((True, "Файрвол firewall4 (nftables) активен"))
            else:
                checks.append((False, "Нет firewall4/nftables (нужен OpenWrt 22.03 или новее)"))
                blockers.append("Требуется OpenWrt 22.03+ с firewall4 (nftables).")

            if info.get("DNSMASQ") == "1":
                checks.append((True, "Служба dnsmasq установлена"))
            else:
                checks.append((False, "Не найден dnsmasq"))
                blockers.append("На роутере не установлен dnsmasq.")

            ovl_mb = round(ovl_kb / 1024, 1)
            need_kb = 4096 if has_xray else MIN_OVERLAY_KB
            if ovl_kb >= need_kb:
                checks.append((True, f"Свободно флеш-памяти: {ovl_mb} МБ"))
            else:
                checks.append((False, f"Мало флеш-памяти: {ovl_mb} МБ (нужно минимум 20 МБ)"))
                blockers.append(f"Недостаточно флеш-памяти на /overlay ({ovl_mb} МБ < 20 МБ).")

            ram_mb = round(ram_kb / 1024)
            if ram_kb >= MIN_RAM_KB:
                gomem = 28 if ram_mb <= 160 else 64
                checks.append((True, f"Оперативная память: {ram_mb} МБ (лимит Xray: {gomem} МБ)"))
            else:
                gomem = 24
                checks.append((False, f"Слишком мало RAM: {ram_mb} МБ (нужно минимум 64–128 МБ)"))
                blockers.append(f"Недостаточно оперативной памяти ({ram_mb} МБ).")

            if info.get("CA") == "1":
                checks.append((True, "Корневые SSL-сертификаты (ca-bundle) на месте"))
            else:
                checks.append((True, "⚠ Нет ca-bundle (TLS через Xray использует встроенные сертификаты)"))

            arch = info.get("ARCH", "")
            ipk_info = None
            if has_xray:
                checks.append((True, f"Xray уже установлен: {info['XRAY_VER'][:55]}"))
            elif arch:
                ipk_info = find_xray_ipk_for_arch(arch)
                if ipk_info:
                    checks.append((True, f"Найден официальный Xray {ipk_info['version']} под {arch}"))
                else:
                    checks.append((False, f"Не найден готовый xray-core под архитектуру «{arch}»"))
                    blockers.append(f"Архитектура {arch} не найдена в репозитории OpenWrt 24.10.")

            return {
                "info": info,
                "checks": checks,
                "blockers": blockers,
                "ok": len(blockers) == 0,
                "gomem_mb": gomem,
                "ipk_info": ipk_info,
                "has_xray": has_xray,
                "ram_avail_mb": round(ram_avail_kb / 1024, 1),
            }
        finally:
            client.close()

    def backup_router_configs(self, model_name: str, log_cb=None) -> str:
        """Сохраняет бэкап всех ключевых конфигов роутера на ПК перед изменениями."""
        safe_model = re.sub(r"[^a-zA-Z0-9._-]+", "_", model_name or "router").strip("_")
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        bdir = os.path.join(app_base_dir(), "backups", f"{safe_model}_{stamp}")
        os.makedirs(bdir, exist_ok=True)
        files = [
            "/etc/config/network",
            "/etc/config/wireless",
            "/etc/config/dhcp",
            "/etc/config/firewall",
            "/etc/config/system",
            "/etc/xray/config.json",
            "/etc/vpn-custom-domains.txt",
            "/etc/vpn-mode.conf",
        ]
        client = self._connect()
        try:
            saved = 0
            for fp in files:
                rc, out, _ = self._exec(client, f"[ -f '{fp}' ] && cat '{fp}'")
                if rc == 0 and out:
                    local_name = fp.lstrip("/").replace("/", "_")
                    with open(os.path.join(bdir, local_name), "w", encoding="utf-8") as f:
                        f.write(out + "\n")
                    saved += 1
            if log_cb:
                log_cb(f"Бэкап ({saved} файлов) сохранён в: {bdir}")
            return bdir
        finally:
            client.close()

    def install_full(
        self,
        preflight: dict,
        nodes: list,
        sub_url: str,
        routing_mode: str,
        xhttp_override: str,
        cascade_cfg: dict = None,
        custom_domains: list = None,
        log_cb=None,
    ):
        """Полная безопасная установка VPN на чистый или существующий роутер OpenWrt."""
        def log(msg):
            if log_cb:
                log_cb(msg)

        model = preflight["info"].get("MODEL", "OpenWrt")
        log("Шаг 1/6: Создаю резервную копию настроек роутера на ПК...")
        backup_dir = self.backup_router_configs(model, log_cb=log)

        xray_local_bin = None
        if not preflight["has_xray"]:
            log("Шаг 2/6: Загружаю официальный Xray-core под процессор роутера...")
            xray_local_bin = download_and_extract_xray(preflight["ipk_info"], log_cb=log)
        else:
            log("Шаг 2/6: Xray уже установлен на роутере — пропускаю скачивание.")

        log("Шаг 3/6: Подключаюсь к роутеру и устанавливаю файлы...")
        client = self._connect()
        try:
            self._exec(client, "mkdir -p /usr/bin /etc/xray /etc/dnsmasq.d /etc/nftables.d")

            if xray_local_bin:
                log("Загружаю бинарник Xray на роутер (может занять 10–30 сек)...")
                self._put_bytes(client, open(xray_local_bin, "rb").read(), REMOTE_XRAY_BIN, progress_cb=log)
                self._exec(client, f"chmod +x '{REMOTE_XRAY_BIN}' && sync && echo 3 > /proc/sys/vm/drop_caches 2>/dev/null || true")
                rc, ver_out, ver_err = self._exec(client, f"GOMEMLIMIT={preflight['gomem_mb']}MiB '{REMOTE_XRAY_BIN}' version")
                if rc != 0:
                    self._exec(client, f"rm -f '{REMOTE_XRAY_BIN}'")
                    raise RuntimeError(f"Бинарник Xray не запустился на этом роутере (rc={rc}): {ver_err or ver_out}")
                log(f"Xray успешно проверен на роутере: {ver_out.splitlines()[0]}")

            log("Шаг 4/6: Генерирую и проверяю конфигурацию Xray, доменов и файрвола...")
            cfg = build_xray_config({}, nodes, "auto", xhttp_override)
            meta = {
                "sub_url": sub_url.strip(),
                "selected": "auto",
                "nodes": [{"tag": n["tag"], "name": n["name"], "host": n["host"]} for n in nodes],
            }

            self._put_bytes(client, json.dumps(cfg, indent=2, ensure_ascii=False).encode("utf-8"), "/tmp/xray_candidate.json")
            rc, t_out, t_err = self._exec(
                client,
                f"GOMEMLIMIT={preflight['gomem_mb']}MiB '{REMOTE_XRAY_BIN}' run -test -c /tmp/xray_candidate.json",
            )
            if rc != 0:
                self._exec(client, "rm -f /tmp/xray_candidate.json")
                raise RuntimeError(f"Ошибка проверки конфига Xray:\n{t_err or t_out}")
            log("Проверка конфига Xray: Configuration OK!")

            self._exec(client, f"mv /tmp/xray_candidate.json '{REMOTE_XRAY_CFG}'")
            self._put_bytes(client, json.dumps(meta, indent=2, ensure_ascii=False).encode("utf-8"), REMOTE_META_FILE)

            # Init script with adaptive GOMEMLIMIT
            xray_init = f"""#!/bin/sh /etc/rc.common

START=95
STOP=10
USE_PROCD=1

start_service() {{
    procd_open_instance xray
    procd_set_param env GOMEMLIMIT={preflight['gomem_mb']}MiB GOGC=40
    procd_set_param command /usr/bin/xray run -c /etc/xray/config.json
    procd_set_param respawn 3600 5 5
    procd_set_param limits nofile="4096 4096"
    procd_set_param stdout 1
    procd_set_param stderr 1
    procd_close_instance
}}
"""
            self._put_bytes(client, xray_init.encode("utf-8"), REMOTE_XRAY_INIT)
            self._put_bytes(client, UNIVERSAL_APPLY_SCRIPT.encode("utf-8"), REMOTE_APPLY_SCRIPT)

            # Записываем выбранный пользователем базовый список доменов, если списка ещё нет на роутере
            rc_ex, _, _ = self._exec(client, f"[ -s '{REMOTE_DOMAINS_FILE}' ]")
            if rc_ex != 0:
                init_domains = custom_domains if custom_domains else DEFAULT_DOMAINS
                dom_txt = (
                    "# Список доменов VPN (по одному на строку).\n"
                    + "\n".join(sorted(set(init_domains)))
                    + "\n"
                )
                self._put_bytes(client, dom_txt.encode("utf-8"), REMOTE_DOMAINS_FILE)
                log(f"Записан базовый список доменов: {len(set(init_domains))} шт.")

            self._put_bytes(client, (routing_mode + "\n").encode("utf-8"), REMOTE_MODE_FILE)

            # Configure dnsmasq & disable IPv6 RA on LAN so IPv6 doesn't bypass FakeDNS
            now_utc = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
            setup_cmd = (
                f"chmod +x '{REMOTE_XRAY_INIT}' '{REMOTE_APPLY_SCRIPT}' && "
                f"date -u -s '{now_utc}' >/dev/null 2>&1 || true; "
                "uci set dhcp.@dnsmasq[0].rebind_protection='0' && "
                "uci set dhcp.@dnsmasq[0].confdir='/etc/dnsmasq.d' && "
                "uci set dhcp.lan.ra='disabled' 2>/dev/null || true; "
                "uci set dhcp.lan.dhcpv6='disabled' 2>/dev/null || true; "
                "uci commit dhcp && "
                f"'{REMOTE_XRAY_INIT}' enable && '{REMOTE_XRAY_INIT}' restart && "
                f"'{REMOTE_APPLY_SCRIPT}'"
            )
            rc, s_out, s_err = self._exec(client, setup_cmd)
            if rc != 0:
                raise RuntimeError(f"Ошибка запуска служб (rc={rc}): {s_err or s_out}")
            log(f"Службы запущены: {s_out}")

            # Step 5: Verify DNS & Xray process
            log("Шаг 5/6: Проверяю работу Xray и DNS-перехвата...")
            _, chk_out, _ = self._exec(
                client,
                "sleep 2; echo XRAY_PID=$(pidof xray); "
                "nslookup youtube.com 127.0.0.1 2>/dev/null | awk '/^Address:/{a=$2} END{print \"DNS_YT=\" a}'",
            )
            log(chk_out.replace("\n", " | "))

            # Step 6: Optional cascade network & Wi-Fi config
            reboot_needed = False
            if cascade_cfg and cascade_cfg.get("enabled"):
                log("Шаг 6/6: Настраиваю роутер как второй (каскад): LAN IP и Wi-Fi...")
                new_ip = cascade_cfg["lan_ip"].strip()
                ssid = cascade_cfg["ssid"].strip()
                wkey = cascade_cfg["wifi_key"]

                # Update wireless safely (2.4G -> ssid, 5G -> ssid + ' 5G')
                _, w_show, _ = self._exec(client, "uci show wireless 2>/dev/null || true")
                if "=wifi-iface" in w_show:
                    # Find devices and their bands
                    bands = {}
                    for line in w_show.splitlines():
                        m = re.match(r"wireless\.(\w+)\.band='([^']+)'", line)
                        if m:
                            bands[m.group(1)] = m.group(2)
                    ifaces = re.findall(r"wireless\.(\w+)=wifi-iface", w_show)
                    qkey = wkey.replace("'", "'\"'\"'")
                    qssid = ssid.replace("'", "'\"'\"'")
                    cmds = []
                    for dev, band in bands.items():
                        cmds.append(f"uci set wireless.{dev}.disabled='0'")
                        if band == "5g":
                            cmds.append(f"uci set wireless.{dev}.channel='36'")
                        elif band == "2g":
                            cmds.append(f"uci set wireless.{dev}.channel='6'")
                    for iface in ifaces:
                        # Check which device this iface uses
                        m_dev = re.search(rf"wireless\.{re.escape(iface)}\.device='([^']+)'", w_show)
                        dev = m_dev.group(1) if m_dev else ""
                        is_5g = bands.get(dev) == "5g" or (len(ifaces) > 1 and iface.endswith("0") and bands.get(dev) != "2g")
                        iface_ssid = f"{qssid} 5G" if (is_5g and len(ifaces) > 1) else qssid
                        cmds.append(f"uci set wireless.{iface}.ssid='{iface_ssid}'")
                        cmds.append(f"uci set wireless.{iface}.encryption='psk2'")
                        cmds.append(f"uci set wireless.{iface}.key='{qkey}'")
                        cmds.append(f"uci set wireless.{iface}.disabled='0'")
                    cmds.append("uci commit wireless")
                    self._exec(client, " && ".join(cmds))
                    log(f"Wi-Fi настроен: «{ssid}» (и «{ssid} 5G» при наличии 5 ГГц).")

                if new_ip and new_ip != preflight["info"].get("LAN_IP"):
                    self._exec(client, f"uci set network.lan.ipaddr='{new_ip}' && uci commit network && sync")
                    log(f"LAN IP изменён на {new_ip}. Отправляю роутер в перезагрузку...")
                    try:
                        client.exec_command("sleep 1 && reboot >/dev/null 2>&1 &")
                    except Exception:
                        pass
                    reboot_needed = True
                else:
                    self._exec(client, "wifi reload >/dev/null 2>&1 || true; sync")
            else:
                log("Шаг 6/6: IP и Wi-Fi оставлены без изменений (режим основного роутера).")
                self._exec(client, "sync")

            flush_windows_dns()
            return {"backup_dir": backup_dir, "reboot_needed": reboot_needed}
        finally:
            client.close()

    def uninstall_vpn(self, log_cb=None):
        """Полный безопасный откат: удаляет Xray и все правила VPN, не трогая IP и Wi-Fi."""
        def log(msg):
            if log_cb:
                log_cb(msg)

        client = self._connect()
        try:
            log("Останавливаю и удаляю Xray и правила маршрутизации...")
            cmd = (
                f"'{REMOTE_XRAY_INIT}' stop 2>/dev/null || true; "
                f"'{REMOTE_XRAY_INIT}' disable 2>/dev/null || true; "
                f"rm -rf '{REMOTE_XRAY_BIN}' '{REMOTE_XRAY_INIT}' /etc/xray "
                f"'{REMOTE_DNSMASQ_FILE}' '{REMOTE_NFT_FILE}' '{REMOTE_DOMAINS_FILE}' "
                f"'{REMOTE_MODE_FILE}' '{REMOTE_APPLY_SCRIPT}'; "
                "uci set dhcp.@dnsmasq[0].rebind_protection='1' 2>/dev/null || true; "
                "uci commit dhcp 2>/dev/null || true; "
                "/etc/init.d/dnsmasq restart; "
                "/etc/init.d/firewall restart; "
                "sync; echo UNINSTALL_OK"
            )
            _, out, err = self._exec(client, cmd)
            log(out or err)
            flush_windows_dns()
            return "UNINSTALL_OK" in out
        finally:
            client.close()

    def load_all(self):
        client = self._connect()
        try:
            _, d_txt, _ = self._exec(client, f"cat '{REMOTE_DOMAINS_FILE}' 2>/dev/null || true")
            domains = sorted(
                {l.strip().lower() for l in d_txt.splitlines() if l.strip() and not l.strip().startswith("#")}
            )
            _, cfg_txt, _ = self._exec(client, f"cat '{REMOTE_XRAY_CFG}' 2>/dev/null || true")
            cfg = json.loads(cfg_txt) if cfg_txt else {}
            _, meta_txt, _ = self._exec(client, f"cat '{REMOTE_META_FILE}' 2>/dev/null || true")
            meta = {}
            if meta_txt:
                try:
                    meta = json.loads(meta_txt)
                except Exception:
                    meta = {}
            _, mode, _ = self._exec(client, f"cat '{REMOTE_MODE_FILE}' 2>/dev/null || echo selective")
            if mode not in ("selective", "all_except_ru", "all"):
                mode = "selective"
            health = self._read_health_on_client(client)
            return domains, cfg, meta, mode, health
        finally:
            client.close()

    def _read_health_on_client(self, client):
        cmd = (
            f"echo XRAY_BIN=$([ -x '{REMOTE_XRAY_BIN}' ] && echo 1 || echo 0); "
            "echo XRAY_PID=$(pidof xray 2>/dev/null || true); "
            "awk '/MemTotal|MemAvailable|MemFree/{gsub(/:/,\"\",$1); print $1\"=\"$2}' /proc/meminfo; "
            "echo MODEL=$(cat /tmp/sysinfo/model 2>/dev/null || echo OpenWrt)"
        )
        _, out, _ = self._exec(client, cmd)
        kv = {}
        for line in out.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()
        mem_avail_kb = int(kv.get("MemAvailable") or kv.get("MemFree") or 0)
        mem_total_kb = int(kv.get("MemTotal") or 0)
        return {
            "xray_installed": kv.get("XRAY_BIN") == "1",
            "xray_running": bool(kv.get("XRAY_PID")),
            "mem_avail_mb": round(mem_avail_kb / 1024.0, 1) if mem_avail_kb else 0,
            "mem_total_mb": round(mem_total_kb / 1024.0, 1) if mem_total_kb else 0,
            "model": kv.get("MODEL", "OpenWrt"),
        }

    def set_vpn_enabled(self, enabled: bool):
        """Безопасная пауза / включение VPN без удаления конфигов и списка доменов."""
        client = self._connect()
        try:
            if enabled:
                cmd = (
                    f"'{REMOTE_XRAY_INIT}' start 2>/dev/null || '{REMOTE_XRAY_INIT}' restart; "
                    f"'{REMOTE_APPLY_SCRIPT}'; "
                    "sleep 1; echo RESUME_OK"
                )
            else:
                cmd = (
                    f"'{REMOTE_XRAY_INIT}' stop 2>/dev/null || true; "
                    f": > '{REMOTE_DNSMASQ_FILE}'; "
                    f": > '{REMOTE_NFT_FILE}'; "
                    "/etc/init.d/dnsmasq restart; "
                    "/etc/init.d/firewall restart; "
                    "echo PAUSE_OK"
                )
            rc, out, err = self._exec(client, cmd)
            if rc != 0:
                raise RuntimeError(f"Ошибка переключения VPN (код {rc}): {err or out}")
            flush_windows_dns()
            health = self._read_health_on_client(client)
            return health
        finally:
            client.close()

    def ping_nodes(self, nodes: list):
        """Параллельно измеряет ping (мс) с роутера до всех уникальных хостов из списка узлов."""
        uniq_hosts = sorted({n["host"].strip() for n in nodes if n.get("host", "").strip()})
        if not uniq_hosts:
            return {}
        # Безопасная проверка имён хостов перед передачей в sh
        safe_hosts = [h for h in uniq_hosts if re.match(r"^[A-Za-z0-9._-]+$", h)]
        if not safe_hosts:
            return {}

        lines = ["rm -rf /tmp/vpn_ping_res && mkdir -p /tmp/vpn_ping_res"]
        for idx, h in enumerate(safe_hosts):
            lines.append(
                f"(line=$(ping -c 2 -W 2 '{h}' 2>/dev/null | grep -E 'round-trip|rtt' | tail -n 1); "
                f"echo '{h}|'\"$line\" > /tmp/vpn_ping_res/{idx}) &"
            )
        lines.append("wait; cat /tmp/vpn_ping_res/* 2>/dev/null; rm -rf /tmp/vpn_ping_res")
        script = "\n".join(lines)

        client = self._connect()
        try:
            _, out, _ = self._exec(client, script, timeout=20)
        finally:
            client.close()

        host_ms = {}
        for line in out.splitlines():
            if "|" in line:
                h, raw_stat = line.split("|", 1)
                h = h.strip()
                m = re.search(r"=\s*[\d.]+/([\d.]+)/", raw_stat)
                if m:
                    try:
                        host_ms[h] = round(float(m.group(1)), 1)
                    except Exception:
                        host_ms[h] = None
                else:
                    host_ms[h] = None

        result = {}
        for n in nodes:
            result[n["tag"]] = host_ms.get(n.get("host", "").strip())
        return result

    def save_domains_and_apply(self, domains):
        content = (
            "# Список доменов, идущих через VPN (по одному домену на строку).\n"
            + "\n".join(sorted(set(domains)))
            + "\n"
        )
        client = self._connect()
        try:
            self._put_bytes(client, content.encode("utf-8"), REMOTE_DOMAINS_FILE)
            rc, out, err = self._exec(client, f"'{REMOTE_APPLY_SCRIPT}'")
            if rc != 0:
                raise RuntimeError(f"Ошибка применения правил (код {rc}): {err or out}")
            flush_windows_dns()
            return out
        finally:
            client.close()

    def save_routing_mode(self, mode: str):
        if mode not in ("selective", "all_except_ru", "all"):
            raise ValueError(f"Неизвестный режим: {mode}")
        client = self._connect()
        try:
            self._put_bytes(client, (mode + "\n").encode("utf-8"), REMOTE_MODE_FILE)
            rc, out, err = self._exec(client, f"'{REMOTE_APPLY_SCRIPT}'")
            if rc != 0:
                raise RuntimeError(f"Ошибка смены режима (код {rc}): {err or out}")
            flush_windows_dns()
            return out
        finally:
            client.close()

    def apply_xray_profile(self, cfg: dict, meta: dict):
        cfg_text = json.dumps(cfg, indent=2, ensure_ascii=False)
        meta_text = json.dumps(meta, indent=2, ensure_ascii=False)
        now_utc = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        client = self._connect()
        try:
            self._put_bytes(client, cfg_text.encode("utf-8"), "/tmp/xray_candidate.json")
            rc, out, err = self._exec(
                client,
                f"GOMEMLIMIT=28MiB '{REMOTE_XRAY_BIN}' run -test -c /tmp/xray_candidate.json",
            )
            if rc != 0:
                self._exec(client, "rm -f /tmp/xray_candidate.json")
                raise RuntimeError(f"Конфиг не прошёл проверку Xray:\n{err or out}")

            self._put_bytes(client, meta_text.encode("utf-8"), REMOTE_META_FILE)
            rc2, _, err2 = self._exec(
                client,
                f"mv /tmp/xray_candidate.json '{REMOTE_XRAY_CFG}' && "
                f"date -u -s '{now_utc}' >/dev/null 2>&1 || true; "
                f"'{REMOTE_APPLY_SCRIPT}' >/dev/null 2>&1 || true; "
                f"'{REMOTE_XRAY_INIT}' restart && sync",
            )
            if rc2 != 0:
                raise RuntimeError(f"Ошибка перезапуска Xray (код {rc2}): {err2}")
            return out
        finally:
            client.close()

    def check_domain(self, domain: str):
        client = self._connect()
        try:
            _, out, _ = self._exec(
                client,
                f"nslookup '{domain}' 127.0.0.1 2>/dev/null | awk '/^Address:/{{a=$2}} END{{print a}}'",
            )
            return out
        finally:
            client.close()

    def check_vpn_exit_ip(self):
        client = self._connect()
        try:
            _, raw, _ = self._exec(
                client,
                "http_proxy=http://127.0.0.1:10809 uclient-fetch -T 10 -qO- http://ipinfo.io/json 2>&1 || true",
            )
            if raw.startswith("{"):
                return json.loads(raw)
            raise RuntimeError(raw or "Нет ответа от ipinfo.io через VPN")
        finally:
            client.close()

    def diagnose_router_dns_vpn(self, test_domain: str = "youtube.com") -> dict:
        """Комплексная диагностика DNS, Xray, времени, dnsmasq и nftables на роутере (только чтение)."""
        safe_dom = test_domain if re.match(r"^[A-Za-z0-9.-]+$", test_domain or "") else "youtube.com"
        cmd = (
            "echo XRAY_PID=$(pidof xray 2>/dev/null || true); "
            "echo YEAR=$(date -u +%Y 2>/dev/null || echo 1970); "
            "echo UTC_NOW=$(date -u '+%Y-%m-%d %H:%M' 2>/dev/null || true); "
            "echo REBIND=$(uci -q get dhcp.@dnsmasq[0].rebind_protection || echo 1); "
            "echo CONFDIR=$(uci -q get dhcp.@dnsmasq[0].confdir || true); "
            "echo IPV6_RA=$(uci -q get dhcp.lan.ra || echo server); "
            f"echo MODE=$(cat '{REMOTE_MODE_FILE}' 2>/dev/null || echo selective); "
            f"echo DOM_CNT=$(grep -Evc '^\\s*(#|$)' '{REMOTE_DOMAINS_FILE}' 2>/dev/null || echo 0); "
            "echo NFT_DNS=$(nft list ruleset 2>/dev/null | grep -c 'dport 53 redirect' || true); "
            "echo NFT_QUIC=$(nft list ruleset 2>/dev/null | grep -c 'dport 443 reject' || true); "
            f"echo ROUTER_DNS=$(nslookup '{safe_dom}' 127.0.0.1 2>/dev/null | awk '/^Address:/{{a=$2}} END{{print a}}'); "
            "echo EXIT_JSON=$(http_proxy=http://127.0.0.1:10809 uclient-fetch -T 8 -qO- http://ipinfo.io/json 2>/dev/null | tr -d '\\r\\n' || true)"
        )
        client = self._connect()
        try:
            _, out, _ = self._exec(client, cmd, timeout=25)
        finally:
            client.close()

        kv = {}
        for line in out.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                kv[k.strip()] = v.strip()

        checks = []
        needs_repair = False

        # 1. Xray process
        if kv.get("XRAY_PID"):
            checks.append(("ok", "Роутер: служба Xray запущена", f"PID: {kv['XRAY_PID']}"))
        else:
            needs_repair = True
            checks.append(("err", "Роутер: служба Xray НЕ запущена", "Трафик VPN не работает. Нажмите «Починить на роутере»."))

        # 2. Router clock (TLS)
        try:
            yr = int(kv.get("YEAR") or "1970")
        except Exception:
            yr = 1970
        if yr >= 2025:
            checks.append(("ok", "Роутер: системное время корректно", f"UTC: {kv.get('UTC_NOW', '?')}"))
        else:
            needs_repair = True
            checks.append(("err", f"Роутер: сбиты часы ({kv.get('UTC_NOW', yr)})", "При неверном времени TLS-подключение к VPN-серверу блокируется."))

        # 3. dnsmasq rebind_protection + confdir
        rebind = kv.get("REBIND", "1")
        confdir = kv.get("CONFDIR", "")
        if rebind == "0" and confdir == "/etc/dnsmasq.d":
            checks.append(("ok", "Роутер: dnsmasq настроен правильно", f"rebind_protection=0, confdir={confdir}, режим={kv.get('MODE')}, доменов={kv.get('DOM_CNT')}"))
        else:
            needs_repair = True
            checks.append(("err", "Роутер: ошибка настроек dnsmasq", f"rebind_protection={rebind} (нужно 0), confdir={confdir or 'пусто'} (нужно /etc/dnsmasq.d)."))

        # 4. nftables DNS Hijack & QUIC/DoH guard
        nft_dns = int(kv.get("NFT_DNS") or "0")
        nft_quic = int(kv.get("NFT_QUIC") or "0")
        if nft_dns >= 1 and nft_quic >= 1:
            checks.append(("ok", "Роутер: перехват DNS (53) и защита от QUIC/DoH активны", f"nftables: DNS Hijack={nft_dns}, QUIC/DoH блоки={nft_quic}"))
        else:
            needs_repair = True
            checks.append(("warn", "Роутер: неполные правила nftables", f"DNS Hijack={nft_dns}, QUIC/DoH={nft_quic}. Рекомендуется нажать «Починить на роутере»."))

        # 5. IPv6 RA disabled
        ipv6_ra = kv.get("IPV6_RA", "")
        if ipv6_ra == "disabled":
            checks.append(("ok", "Роутер: IPv6 RA на LAN выключен", "IPv6 не обходит FakeDNS роутера."))
        else:
            needs_repair = True
            checks.append(("warn", f"Роутер: IPv6 RA активен ({ipv6_ra})", "Устройства могут уходить в обход VPN по IPv6. Починка отключит IPv6 RA на LAN."))

        # 6. Router FakeDNS test
        r_ip = kv.get("ROUTER_DNS", "")
        if r_ip.startswith(("198.18.", "198.19.")):
            checks.append(("ok", f"Роутер: FakeDNS для {safe_dom} работает", f"Ответ dnsmasq роутера: {r_ip} (идёт в VPN)"))
        else:
            needs_repair = True
            checks.append(("err", f"Роутер: {safe_dom} НЕ попал в FakeDNS", f"Ответ роутера: {r_ip or 'пусто'}. Проверьте список доменов или нажмите починку."))

        # 7. Tunnel exit IP check
        exit_raw = kv.get("EXIT_JSON", "")
        if exit_raw.startswith("{"):
            try:
                j = json.loads(exit_raw)
                checks.append(("ok", "Роутер: выход в интернет через VPN работает", f"IP: {j.get('ip')} ({j.get('city', '?')}, {j.get('country', '?')} — {j.get('org', '?')})"))
            except Exception:
                checks.append(("warn", "Роутер: не удалось разобрать ответ ipinfo.io", exit_raw[:120]))
        else:
            needs_repair = True
            checks.append(("err", "Роутер: нет ответа через VPN-туннель (ipinfo.io)", "Проверьте активность подписки VPN, выбранную страну или нажмите «Починить на роутере»."))

        return {"checks": checks, "needs_repair": needs_repair, "raw": kv}

    def repair_router_dns_vpn(self) -> str:
        """Автоматическая починка DNS, часов, dnsmasq, nftables (DNS Hijack + QUIC/DoH) и Xray на роутере."""
        now_utc = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        client = self._connect()
        try:
            # Обновляем скрипт применения правил до актуальной версии с DNS Hijack + QUIC/DoH защитой
            self._put_bytes(client, UNIVERSAL_APPLY_SCRIPT.encode("utf-8"), REMOTE_APPLY_SCRIPT)
            cmd = (
                f"chmod +x '{REMOTE_APPLY_SCRIPT}' && "
                f"date -u -s '{now_utc}' >/dev/null 2>&1 || true; "
                "uci set dhcp.@dnsmasq[0].rebind_protection='0' && "
                "uci set dhcp.@dnsmasq[0].confdir='/etc/dnsmasq.d' && "
                "uci set dhcp.lan.ra='disabled' 2>/dev/null || true; "
                "uci set dhcp.lan.dhcpv6='disabled' 2>/dev/null || true; "
                "uci commit dhcp && "
                f"'{REMOTE_XRAY_INIT}' enable 2>/dev/null || true; "
                f"'{REMOTE_XRAY_INIT}' restart && "
                f"'{REMOTE_APPLY_SCRIPT}' && sync"
            )
            rc, out, err = self._exec(client, cmd, timeout=45)
            if rc != 0:
                raise RuntimeError(f"Ошибка починки на роутере (код {rc}): {err or out}")
            flush_windows_dns()
            return out or "Правила и службы роутера восстановлены."
        finally:
            client.close()


# ---------------- WINDOWS DPAPI (ENCRYPTED SAVED PASSWORD) ----------------
class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", ctypes.wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def dpapi_encrypt_str(plain: str) -> str:
    """Шифрует строку встроенным Windows DPAPI (привязка к текущему профилю Windows)."""
    if not plain:
        return ""
    raw = plain.encode("utf-8")
    if os.name != "nt":
        return base64.b64encode(raw).decode("ascii")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(raw, len(raw))
    in_blob = _DATA_BLOB(len(raw), buf)
    out_blob = _DATA_BLOB()
    if not crypt32.CryptProtectData(
        ctypes.byref(in_blob), "OpenWrtVPNMaster", None, None, None, 0, ctypes.byref(out_blob)
    ):
        raise OSError("CryptProtectData failed")
    try:
        enc = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return base64.b64encode(enc).decode("ascii")
    finally:
        kernel32.LocalFree(out_blob.pbData)


def dpapi_decrypt_str(b64: str) -> str:
    """Расшифровывает строку, зашифрованную dpapi_encrypt_str на этом ПК."""
    if not b64:
        return ""
    raw = base64.b64decode(b64.encode("ascii"))
    if os.name != "nt":
        return raw.decode("utf-8", "ignore")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    buf = ctypes.create_string_buffer(raw, len(raw))
    in_blob = _DATA_BLOB(len(raw), buf)
    out_blob = _DATA_BLOB()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(in_blob), None, None, None, None, 0, ctypes.byref(out_blob)
    ):
        return ""
    try:
        dec = ctypes.string_at(out_blob.pbData, out_blob.cbData)
        return dec.decode("utf-8", "ignore")
    finally:
        kernel32.LocalFree(out_blob.pbData)


# ---------------- DESKTOP SHORTCUT (WINDOWS) ----------------
def _windows_desktop_dir() -> str:
    if os.name == "nt":
        # Нативный Win32 API SHGetFolderPathW (CSIDL_DESKTOPDIRECTORY = 0x0010) — чистый Unicode, без PowerShell!
        try:
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.shell32.SHGetFolderPathW(0, 0x0010, 0, 0, buf) == 0:
                p = buf.value.strip()
                if p and os.path.isdir(p):
                    return p
        except Exception:
            pass
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            r = subprocess.run(
                [
                    "powershell",
                    "-NoProfile",
                    "-Command",
                    "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; [Environment]::GetFolderPath('Desktop')",
                ],
                capture_output=True,
                timeout=6,
                startupinfo=si,
            )
            p = r.stdout.decode("utf-8", errors="ignore").strip()
            if p and os.path.isdir(p):
                return p
        except Exception:
            pass
    return os.path.join(os.path.expanduser("~"), "Desktop")


def desktop_shortcut_path() -> str:
    return os.path.join(_windows_desktop_dir(), "OpenWrt VPN Master.lnk")


def create_desktop_shortcut() -> str:
    """Создаёт ярлык OpenWrt VPN Master.lnk на Рабочем столе Windows (поддерживает кириллицу и OneDrive)."""
    lnk_path = desktop_shortcut_path()
    if getattr(sys, "frozen", False):
        target = sys.executable
        args = ""
        workdir = os.path.dirname(sys.executable)
    else:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        target = pyw if os.path.exists(pyw) else sys.executable
        script_path = os.path.join(app_base_dir(), "openwrt_vpn_master.pyw")
        args = f'"{script_path}"'
        workdir = app_base_dir()

    def _ps_esc(s: str) -> str:
        return s.replace("'", "''")

    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$sc = $ws.CreateShortcut('{_ps_esc(lnk_path)}'); "
        f"$sc.TargetPath = '{_ps_esc(target)}'; "
        f"$sc.Arguments = '{_ps_esc(args)}'; "
        f"$sc.WorkingDirectory = '{_ps_esc(workdir)}'; "
        "$sc.Description = 'OpenWrt VPN Master — безопасная настройка и управление VPN на роутере'; "
        "$sc.Save()"
    )
    # UTF-16LE base64 гарантирует передачу кириллических путей (OneDrive\Рабочий стол) без искажений
    enc_cmd = base64.b64encode(ps_script.encode("utf-16le")).decode("ascii")
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    r = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc_cmd],
        capture_output=True,
        timeout=10,
        startupinfo=si,
    )
    if r.returncode != 0 or not os.path.exists(lnk_path):
        err = r.stderr.decode("cp866", errors="ignore").strip() or r.stderr.decode("utf-8", errors="ignore").strip()
        raise RuntimeError(err or f"Не удалось создать ярлык: {lnk_path}")
    return lnk_path


# ---------------- GITHUB UPDATE CHECK ----------------
def _parse_semver(v: str):
    nums = [int(x) for x in re.findall(r"\d+", v or "")]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums[:3])


def check_github_update(current_version: str) -> dict:
    """Проверяет наличие нового релиза в GitHub Releases."""
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"OpenWrtVPNMaster/{current_version}",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=8) as resp:
        data = json.loads(resp.read().decode("utf-8", "ignore"))
    tag = (data.get("tag_name") or "").strip()
    latest_ver = tag.lstrip("vV")
    has_update = _parse_semver(latest_ver) > _parse_semver(current_version)
    download_url = f"https://github.com/{GITHUB_REPO}/releases/latest/download/OpenWrt_VPN_Master.exe"
    for a in data.get("assets") or []:
        if (a.get("name") or "").lower().endswith(".exe"):
            download_url = a.get("browser_download_url") or download_url
            break
    return {
        "has_update": has_update,
        "current_version": current_version,
        "latest_version": latest_ver or current_version,
        "tag": tag,
        "release_url": data.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases/latest",
        "download_url": download_url,
        "notes": (data.get("body") or "").strip(),
    }


# ---------------- PC DNS & VPN DIAGNOSTICS (WINDOWS) ----------------
def diagnose_pc_dns_vpn(router_host: str, test_domain: str = "youtube.com") -> dict:
    """Проверяет локальные настройки Windows: активные VPN/TUN, прокси, DNS адаптера и FakeDNS-резолв."""
    checks = []
    adapter_name = ""
    adapter_index = 0
    needs_dns_reset = False
    has_local_vpn = False

    router_host = (router_host or "").strip()
    subnet_prefix = ".".join(router_host.split(".")[:3]) + "." if is_ipv4(router_host) else ""

    if os.name == "nt":
        ps_cmd = (
            "[Console]::OutputEncoding = [System.Text.Encoding]::UTF8; "
            "$OutputEncoding = [System.Text.Encoding]::UTF8; "
            "$ErrorActionPreference='SilentlyContinue'; "
            "$defIfs = @(Get-NetRoute -AddressFamily IPv4 | Where-Object { $_.DestinationPrefix -in @('0.0.0.0/0','0.0.0.0/1','128.0.0.0/1') } | Select-Object -ExpandProperty InterfaceIndex -Unique); "
            "$vpn = @(Get-NetAdapter | Where-Object { "
            "  $_.Status -eq 'Up' -and "
            "  -not ($_.Name -match 'radmin|hamachi|zerotier|virtualbox|vmware|hyper-v' -or $_.InterfaceDescription -match 'radmin|famatech|hamachi|zerotier|virtualbox|vmware|hyper-v') -and "
            "  ($_.ifIndex -in $defIfs) -and "
            "  ($_.Name -match 'tun|tap|wintun|wireguard|amnezia|sing|neko|openvpn|xray|v2ray|warp|vpn' -or $_.InterfaceDescription -match 'tun|tap|wintun|wireguard|amnezia|sing|neko|openvpn|warp') "
            "} | ForEach-Object { $_.Name + ' (' + $_.InterfaceDescription + ')' }); "
            "$ips = @(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -like '" + subnet_prefix + "*' }); "
            "$ifAlias = if ($ips.Count -gt 0) { [string]$ips[0].InterfaceAlias } else { '' }; "
            "$ifIdx = if ($ips.Count -gt 0) { [int]$ips[0].InterfaceIndex } else { 0 }; "
            "$dns4 = @(); $dns6 = @(); "
            "if ($ifIdx -gt 0) { "
            "  $dns4 = @((Get-DnsClientServerAddress -InterfaceIndex $ifIdx -AddressFamily IPv4).ServerAddresses); "
            "  $dns6 = @((Get-DnsClientServerAddress -InterfaceIndex $ifIdx -AddressFamily IPv6).ServerAddresses); "
            "}; "
            "$reg = Get-ItemProperty 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Internet Settings'; "
            "$obj = [PSCustomObject]@{ vpn=$vpn; adapter=$ifAlias; ifIndex=$ifIdx; dns4=$dns4; dns6=$dns6; proxy_en=[int]$reg.ProxyEnable; proxy_srv=[string]$reg.ProxyServer }; "
            "$obj | ConvertTo-Json -Compress"
        )
        try:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                capture_output=True,
                timeout=10,
                startupinfo=si,
            )
            raw = r.stdout.decode("utf-8", errors="ignore").strip()
            info = json.loads(raw) if raw.startswith("{") else {}
        except Exception:
            info = {}

        vpn_list = info.get("vpn") or []
        if isinstance(vpn_list, str):
            vpn_list = [vpn_list] if vpn_list else []
        proxy_en = bool(info.get("proxy_en"))
        proxy_srv = (info.get("proxy_srv") or "").strip()

        if vpn_list or proxy_en:
            has_local_vpn = True
            det = []
            if vpn_list:
                det.append("TUN/VPN-адаптеры: " + ", ".join(vpn_list))
            if proxy_en:
                det.append(f"Системный прокси Windows: {proxy_srv or 'включён'}")
            checks.append(
                (
                    "warn",
                    "ПК: включён локальный VPN или прокси на компьютере",
                    "; ".join(det)
                    + ". Локальный VPN перехватывает трафик раньше роутера — чтобы проверить VPN самого роутера, временно выключите его.",
                )
            )
        else:
            checks.append(("ok", "ПК: конфликтующих локальных VPN / прокси не найдено", "Трафик ПК идёт напрямую через роутер."))

        adapter_name = info.get("adapter") or ""
        try:
            adapter_index = int(info.get("ifIndex") or 0)
        except Exception:
            adapter_index = 0
        dns4 = info.get("dns4") or []
        dns6 = info.get("dns6") or []
        if isinstance(dns4, str):
            dns4 = [dns4] if dns4 else []
        if isinstance(dns6, str):
            dns6 = [dns6] if dns6 else []

        if adapter_name or adapter_index > 0:
            disp_name = adapter_name or f"Интерфейс #{adapter_index}"
            foreign_v4 = [d for d in dns4 if d and d != router_host]
            if not foreign_v4 and not dns6 and router_host in dns4:
                checks.append(("ok", f"ПК: DNS адаптера «{disp_name}» настроен правильно", f"DNS IPv4: {', '.join(dns4)} (указывает на роутер)."))
            else:
                needs_dns_reset = True
                details = []
                if dns4:
                    details.append("IPv4 DNS: " + ", ".join(dns4))
                if dns6:
                    details.append("IPv6 DNS: " + ", ".join(dns6))
                checks.append(
                    (
                        "warn",
                        f"ПК: на адаптере «{disp_name}» заданы сторонние или IPv6 DNS",
                        ("; ".join(details) or "DNS не указывает на роутер")
                        + f". Рекомендуется сбросить DNS Windows на автоматическое получение от роутера ({router_host}).",
                    )
                )
        else:
            checks.append(("warn", "ПК: не найден адаптер в подсети роутера", f"Убедитесь, что ПК подключён к Wi-Fi / LAN роутера {router_host}."))

    # Проверка реального резолва Windows
    try:
        pc_ip = socket.gethostbyname(test_domain)
        if pc_ip.startswith(("198.18.", "198.19.")):
            checks.append(
                (
                    "ok",
                    f"ПК: Windows получает FakeDNS для {test_domain}",
                    f"IP в Windows: {pc_ip}. Если в Chrome всё равно старый IP — отключите «Безопасный DNS (DoH)» в Chrome и перезапустите браузер.",
                )
            )
        else:
            checks.append(
                (
                    "warn" if has_local_vpn else "err",
                    f"ПК: Windows НЕ получает FakeDNS для {test_domain}",
                    f"Windows получила обычный IP ({pc_ip}) вместо 198.18.x.x. "
                    + (
                        "Вероятно, из-за включённого локального VPN на ПК."
                        if has_local_vpn
                        else "Нажмите «Починить на роутере + очистить кэш ПК» и/или «Сбросить DNS Windows на авто»."
                    ),
                )
            )
    except Exception as exc:
        checks.append(("err", f"ПК: не удалось разрешить домен {test_domain}", str(exc)))

    return {
        "checks": checks,
        "adapter_name": adapter_name,
        "adapter_index": adapter_index,
        "needs_dns_reset": needs_dns_reset,
        "has_local_vpn": has_local_vpn,
    }


def reset_windows_adapter_dns_dhcp(adapter_name: str, adapter_index: int = 0):
    """Сбрасывает IPv4 и IPv6 DNS адаптера Windows на авто (от роутера) с запросом прав администратора (UAC)."""
    if os.name != "nt":
        raise RuntimeError("Функция доступна только на Windows.")
    if adapter_index and int(adapter_index) > 0:
        inner = (
            f"Set-DnsClientServerAddress -InterfaceIndex {int(adapter_index)} -ResetServerAddresses; "
            "Clear-DnsClientCache"
        )
    elif adapter_name:
        safe_name = adapter_name.replace("'", "''")
        inner = (
            f"Set-DnsClientServerAddress -InterfaceAlias '{safe_name}' -ResetServerAddresses; "
            "Clear-DnsClientCache"
        )
    else:
        raise ValueError("Не указан сетевой адаптер Windows.")
    enc_cmd = base64.b64encode(inner.encode("utf-16le")).decode("ascii")
    ps = (
        "Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden "
        f"-ArgumentList '-NoProfile','-EncodedCommand','{enc_cmd}'"
    )
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps],
        capture_output=True,
        timeout=30,
        startupinfo=si,
    )
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", errors="ignore").strip()
        raise RuntimeError(err or "Пользователь отменил запрос прав администратора или произошла ошибка сброса DNS.")
    flush_windows_dns()
