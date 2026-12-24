#!/usr/bin/env python3
"""Keyword-filtered headline RSS.

Fetches 13 public headline feeds, keeps items whose title or description
matches a keyword in keywords.txt, merges with the existing feed file
(so hourly runs accumulate history), dedupes by link, caps at 200 items.
Standard library only.
"""
import html
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import format_datetime, parsedate_to_datetime

FEEDS = [
    ("Bloomberg Markets", "https://www.bloomberg.com/feeds/markets/news.rss"),
    ("Bloomberg Politics", "https://www.bloomberg.com/feeds/politics/news.rss"),
    ("Bloomberg Technology", "https://www.bloomberg.com/feeds/technology/news.rss"),
    ("Bloomberg Economics", "https://www.bloomberg.com/feeds/economics/news.rss"),
    ("Bloomberg Businessweek", "https://www.bloomberg.com/feeds/businessweek/news.rss"),
    ("Bloomberg Industries", "https://www.bloomberg.com/feeds/industries/news.rss"),
    ("FT World", "https://www.ft.com/world?format=rss"),
    ("FT Markets", "https://www.ft.com/markets?format=rss"),
    ("WSJ World", "https://feeds.content.dowjones.io/public/rss/RSSWorldNews"),
    ("WSJ Politics", "https://feeds.content.dowjones.io/public/rss/socialpoliticsfeed"),
    ("Straits Times World", "https://www.straitstimes.com/news/world/rss.xml"),
    ("Straits Times Asia", "https://www.straitstimes.com/news/asia/rss.xml"),
    ("Bangkok Post", "https://www.bangkokpost.com/rss/data/topstories.xml"),
    ("Guardian World", "https://www.theguardian.com/world/rss"),
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("NYT World", "https://rss.nytimes.com/services/xml/rss/nyt/World.xml"),
    ("Al Jazeera", "https://aljazeera.com/xml/rss/all.xml"),
]
OUT = "docs/rss.xml"
CAP = 200
YANGON = timezone(timedelta(hours=6, minutes=30))


def load_keywords():
    kws = []
    with open("keywords.txt", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                kws.append(line)
    return kws


def matcher(keywords):
    patterns = []
    for kw in keywords:
        if re.fullmatch(r"[A-Za-z0-9 ]+", kw):
            patterns.append((kw, re.compile(r"\b" + re.escape(kw) + r"\b", re.I)))
        else:
            patterns.append((kw, re.compile(re.escape(kw), re.I)))
    return patterns


def clean(text):
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def parse_date(text):
    if not text:
        return None
    try:
        return parsedate_to_datetime(text.strip())
    except Exception:
        pass
    try:
        return datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    except Exception:
        return None


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def parse_feed(data, source):
    items = []
    root = ET.fromstring(data)
    for it in root.iter("item"):
        title = clean(it.findtext("title"))
        link = (it.findtext("link") or "").strip()
        desc = clean(it.findtext("description"))
        date = parse_date(it.findtext("pubDate") or "")
        if title and link and not re.search(
                r"/(videos?|audio|podcasts?)/", link, re.I):
            items.append({"title": title, "link": link, "desc": desc,
                          "date": date, "source": source})
    return items


def load_existing():
    items = {}
    if not os.path.exists(OUT):
        return items
    try:
        root = ET.parse(OUT).getroot()
    except Exception:
        return items
    for it in root.iter("item"):
        link = (it.findtext("link") or "").strip()
        if not link or re.search(r"/(videos?|audio|podcasts?)/", link, re.I):
            continue
        cats = [c.text for c in it.findall("category") if c.text]
        items[link] = {
            "title": re.sub(r"^\[[^\]]+\]\s*", "", clean(it.findtext("title"))),
            "link": link,
            "desc": clean(it.findtext("description")),
            "date": parse_date(it.findtext("pubDate") or ""),
            "source": cats[0] if cats else "",
            "keywords": cats[1:],
        }
    return items


def main():
    keywords = load_keywords()
    patterns = matcher(keywords)
    print(f"keywords: {len(keywords)}")
    merged = load_existing()
    print(f"existing items: {len(merged)}")
    new_count = 0
    for source, url in FEEDS:
        try:
            items = parse_feed(fetch(url), source)
        except Exception as e:
            print(f"FAIL {source}: {e}")
            continue
        hits = 0
        for it in items:
            hay = it["title"] + " " + it["desc"]
            matched = [kw for kw, pat in patterns if pat.search(hay)]
            if not matched:
                continue
            hits += 1
            if it["link"] not in merged:
                it["keywords"] = matched
                merged[it["link"]] = it
                new_count += 1
        print(f"{source}: {len(items)} items, {hits} matched")

    items = sorted(merged.values(),
                   key=lambda x: x["date"] or datetime.min.replace(tzinfo=timezone.utc),
                   reverse=True)[:CAP]

    now = datetime.now(YANGON)
    rss = ET.Element("rss", {"version": "2.0"})
    ch = ET.SubElement(rss, "channel")
    ET.SubElement(ch, "title").text = "Keyword News Headlines"
    ET.SubElement(ch, "link").text = "https://github.com/Lipchitz/keyword-rss"
    ET.SubElement(ch, "description").text = (
        "Headlines matching keywords from 17 public feeds, updated hourly. "
        "See keywords.txt in the repository.")
    ET.SubElement(ch, "lastBuildDate").text = format_datetime(now)
    for it in items:
        node = ET.SubElement(ch, "item")
        prefix = f'[{it["source"]}] ' if it.get("source") else ""
        ET.SubElement(node, "title").text = prefix + it["title"]
        ET.SubElement(node, "link").text = it["link"]
        ET.SubElement(node, "guid", {"isPermaLink": "false"}).text = it["link"]
        if it["desc"]:
            ET.SubElement(node, "description").text = it["desc"]
        if it["date"]:
            ET.SubElement(node, "pubDate").text = format_datetime(it["date"].astimezone(YANGON))
        if it.get("source"):
            ET.SubElement(node, "category").text = it["source"]
        for kw in it.get("keywords", []):
            ET.SubElement(node, "category").text = kw
    os.makedirs("docs", exist_ok=True)
    ET.ElementTree(rss).write(OUT, encoding="utf-8", xml_declaration=True)
    print(f"total {len(items)} items ({new_count} new) -> {OUT}")


if __name__ == "__main__":
    sys.exit(main())
