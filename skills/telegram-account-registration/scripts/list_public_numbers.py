"""Enumerate free public SMS-inbox numbers for a country (default: united-states).

Usage:
    python3 list_public_numbers.py [country-slug]

Prints one line per number:  +1XXXXXXXXXX  <source page>  <inbox url>

The inbox URL is what you open to check history: a number with no Telegram
message at all is unused; one with a Telegram message already belongs to
someone else's account. Every public number is throwaway-only.
"""
import re
import sys
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122 Safari/537.36"}

SOURCES = [
    "https://temp-number.com/countries/{c}",
    "https://quackr.io/temporary-numbers/{c}",
    "https://receivesmsonline.net/",
]


def fetch(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    country = args[0] if args else "united-states"

    seen = {}
    for tpl in SOURCES:
        url = tpl.format(c=country)
        try:
            html = fetch(url)
        except Exception as exc:  # noqa: BLE001 - one dead source must not stop the rest
            print(f"# {url} failed: {exc}", file=sys.stderr)
            continue
        # deep links to per-number inboxes, when the site provides them
        for m in re.finditer(r"https://(?:temp-number\.com/temporary-numbers|quackr\.io/temporary)"
                             r"[^\"'\s]*?(\d{10,15})", html):
            seen.setdefault("+" + m.group(1), (url, m.group(0)))
        # bare numbers on listing pages (no inbox deep link)
        for m in re.finditer(r"(?<!\d)(1\d{10})(?!\d)", html):
            seen.setdefault("+" + m.group(1), (url, ""))

    for num in sorted(seen):
        print(num, seen[num][0], seen[num][1])
    print(f"# {len(seen)} numbers", file=sys.stderr)


if __name__ == "__main__":
    main()
