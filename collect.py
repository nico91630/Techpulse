
import json
import urllib.request
import xml.etree.ElementTree as ET
import datetime
import email.utils
import html
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlparse, quote, urljoin

# Flux francophones
FEEDS = [
    "https://www.frandroid.com/feed",
    "https://www.lesnumeriques.com/rss-news.xml",
    "https://www.lesnumeriques.com/intelligence-artificielle/rss.xml",
    "https://www.clubic.com/feed/clubic.rss",
    "https://www.numerama.com/feed/",
    "https://www.01net.com/feed/",
    "https://www.journaldugeek.com/feed/",
    "https://www.usinenouvelle.com/rss/",
    "https://www.industrie-techno.com/rss.xml",
    "https://www.actuia.com/feed/",
    "https://www.lembarque.com/rss.xml",
    "https://www.maddyness.com/feed/",
    "https://www.neozone.org/feed/",
    "https://www.blogdumoderateur.com/feed/",
    "https://www.frandroid.com/produits-android/console/feed",
    "https://www.01net.com/actualites/produits/smartphones-produits/feed/",
    "https://www.clubic.com/feed/antivirus-securite-informatique/rss",
]

# Sources directes complémentaires (disponibilité suivie par feed_health).
FEEDS += [
    "https://www.home-assistant.io/atom.xml",
    "https://www.controleng.com/feed/",
    "https://www.automationworld.com/rss.xml",
    "https://www.industrialcyber.co/feed/",
    "https://www.pv-magazine.fr/feed/",
    "https://www.cert.ssi.gouv.fr/avis/feed/",
    "https://www.cert.ssi.gouv.fr/alerte/feed/",
]

# Veille francophone sur les nouveautes industrielles et logiciels SCADA.
SPECIALIZED_SEARCHES = {
    "Automatisme": [
        "WAGO nouvel automate nouveaute",
        "WAGO PFC200 firmware e!COCKPIT CODESYS nouveauté",
        "Schneider Modicon M241 M340 EcoStruxure Machine Expert mise à jour",
        "Sofrel S550 télégestion eau potable nouveautés",
        "PCVue 16 supervision SCADA mise à jour",
        "site:pcvue.com actualités supervision PCVue",
        "site:wago.com/fr nouveaux produits automatisation",
        "site:se.com/fr/fr automatisme Modicon nouveautés",
        "site:siemens.com SIMATIC industrial automation nouveautés",
        "site:lacroix-environment.com SOFREL nouveautés télégestion",
        "site:codra.net Panorama Suite Ozone nouvelles versions",
        "site:areal-topkapi.com TOPKAPI supervision nouveautés",
        "Codra Panorama Suite Ozone supervision version",
        "Phoenix Contact PLCnext automate industriel nouveautés",
        "SOFREL tele gestion nouveau produit",
        "Schneider Electric Modicon nouvel automate",
        "Siemens SIMATIC nouvel automate",
        "PCVue supervision SCADA nouvelle version",
        "Codra Panorama supervision nouveaute",
        "TOPKAPI supervision SCADA nouvelle version",
        "robotique industrielle cobot nouveau modèle",
        "capteur industriel débitmètre instrumentation nouveau",
        "OPC UA MQTT réseau industriel nouveauté",
        "maintenance prédictive intelligence artificielle industrie",
        "jumeau numérique usine industrie 4.0",
        "SCADA supervision industrielle logiciel nouvelle version",
    ],
    "SCADA": ["PCVue ARC Informatique SCADA nouveautés", "CODRA Panorama Suite Ozone supervision", "AREAL TOPKAPI supervision actualités", "Ignition Inductive Automation SCADA", "WinCC Unified Siemens supervision", "AVEVA InTouch SCADA nouveautés", "FactoryTalk Optix Rockwell SCADA"],
    "Réseaux industriels": ["WAGO PFC200 PFC300 CODESYS", "Schneider Modicon M340 M580 M241", "Siemens S7-1200 G2 S7-1500 TIA Portal", "Phoenix Contact PLCnext nouveautés", "Beckhoff TwinCAT EtherCAT", "OPC UA FX MQTT Sparkplug Profinet Modbus TCP"],
    "Industrie 4.0": ["edge computing IIoT industrie", "jumeau numérique usine connectée", "maintenance prédictive industrielle", "cybersécurité OT IEC 62443 SCADA", "robotique cobot usine intelligente", "instrumentation industrielle débit pression niveau", "télégestion eau potable pompage"],
    "Domotique": [
        "Matter domotique nouveau produit",
        "Home Assistant nouveautés intégrations",
        "Zigbee Thread maison connectée nouveauté",
    ],
    "IA": [
        "nouvel agent intelligence artificielle outils",
        "intelligence artificielle automatisation industrielle",
    ],
    "Innovation": [
        "nouvelle invention technologie prototype recherche",
        "innovation électronique microcontrôleur processeur",
    ],
    "Cybersécurité": [
        "cybersécurité industrielle OT automate vulnérabilité",
    ],
    "Électricité": [
        "Legrand nouveau disjoncteur appareillage",
        "Schneider Electric nouvelle gamme protection electrique",
        "WAGO nouvelles bornes raccordement alimentation electrique",
        "Phoenix Contact nouveaux blocs alimentation bornes protection",
        "Schneider Electric nouveaux appareillages tableaux electriques",
        "innovation stockage énergie batterie réseau électrique",
        "nouveauté onduleur solaire photovoltaïque",
    ],
}
SPECIALIZED_SEARCHES["Automatisme"] += [
    "site:codesys.com release security update",
    "site:beckhoff.com TwinCAT nouveauté",
    "site:siemens.com TIA Portal firmware update",
    "site:se.com Modicon firmware security advisory",
    "site:pcvue.com release SCADA",
    "site:codra.net Panorama version",
    "site:areal-topkapi.com Topkapi version",
    "site:endress.com débitmètre instrumentation nouveauté",
    "site:vega.com capteur radar niveau nouveauté",
    "site:prominent.com pompe doseuse nouveauté",
    "site:abb.com instrumentation automation release",
    "site:rockwellautomation.com FactoryTalk release",
]
SPECIALIZED_SEARCHES["Automatisme"] += [
    "Sofrel S4W S550 firmware télégestion eau",
    "WAGO PFC200 CODESYS structured text tutorial",
    "Schneider Machine Expert Control Expert Modicon firmware",
    "Panorama Suite Codra PCVue Topkapi SCADA version",
    "Weintek EasyBuilder Pro cMT firmware release",
    "Modbus RTU TCP diagnostic communication automate",
    "OPC UA MQTT Sparkplug industrial gateway",
    "automatisme station pompage eau potable régulation PID",
    "instrumentation eau potable débit pression niveau radar",
    "automatisation station épuration télégestion",
    "simulateur automate PLC gratuit structured text",
    "CODESYS PLC open source tools industrial automation",
    "site:inductiveautomation.com Ignition release",
    "site:vega.com Modbus radar level",
    "site:endress.com water wastewater instrumentation",
]
# Independent technical feeds; failures remain visible in feed_health.
DIRECT_INDUSTRY = {
    "https://www.plcopen.org/news/rss.xml",
    "https://www.controlglobal.com/rss",
    "https://www.automation.com/en-us/rss",
    "https://www.waterworld.com/rss",
}
FEEDS.extend(sorted(DIRECT_INDUSTRY))
SPECIALIZED_FEEDS = {}
for category, searches in SPECIALIZED_SEARCHES.items():
    for search in searches:
        url = ("https://news.google.com/rss/search?q="
               + quote(search + " when:30d")
               + "&hl=fr&gl=FR&ceid=FR:fr")
        FEEDS.append(url)
        SPECIALIZED_FEEDS[url] = "Automatisme" if category in ("SCADA", "Réseaux industriels", "Industrie 4.0") else category

# Classement automatique par mots-cles
KEYWORDS = {
    "Cybersécurité": [
        "cyberattaque", "ransomware", "piratage",
        "malware", "phishing", "vulnerabilite",
        "securite informatique", "fuite de donnees",
    ],
    "Automatisme": [
        "automate programmable", "automatisme",
        "plc", "scada", "supervision industrielle",
        "industrie 4.0", "robot industriel",
        "schneider electric", "siemens s7",
        "wago", "modbus", "codesys",
        "sofrel", "telegestion", "tele gestion",
        "pcvue", "pc vue", "codra", "topkapi",
        "panorama suite", "modicon", "simatic",
        "phoenix contact", "cobot", "robotique industrielle",
        "maintenance predictive", "maintenance predicitive",
        "jumeau numerique", "opc ua", "mqtt", "iiot",
        "instrumentation industrielle", "debimetre",
    ],
    "Électricité": [
        "installation electrique", "tableau electrique",
        "disjoncteur", "reseau electrique",
        "distribution electrique", "transformateur",
        "electricien", "triphasé", "triphas",
        "legrand", "hager", "appareillage electrique",
        "phoenix contact", "bornier electrique",
        "bloc alimentation", "protection surtension",
    ],
    "Énergie": [
        "photovoltaique", "panneau solaire",
        "batterie domestique", "nucleaire",
        "eolienne", "energie renouvelable",
        "stockage energie", "pompe a chaleur",
        "electricite verte",
    ],
    "Domotique": [
        "domotique", "maison connectee",
        "home assistant", "matter", "zigbee",
        "thermostat connecte", "alarme connectee",
        "objet connecte", "smart home",
    ],
    "Gaming": [
        "jeu video", "playstation", "xbox",
        "nintendo", "steam", "gaming",
        "console de jeu",
    ],
    "Smartphones": [
        "smartphone", "iphone", "galaxy",
        "android", "pixel", "xiaomi",
        "telephone mobile", "oneplus",
    ],
    "Mobilité": [
        "voiture electrique", "vehicule electrique",
        "tesla", "renault 5", "borne de recharge",
        "mobilite electrique", "velo electrique",
        "trottinette electrique",
    ],
    "IA": [
        "intelligence artificielle", "chatgpt",
        "openai", "gemini", "claude",
        "generative", "llm", "deepseek",
        "mistral ai", "copilot",
    ],
    "Électronique": [
        "microcontroleur", "raspberry pi",
        "arduino", "circuit imprime",
        "semi-conducteur", "composant electronique",
        "capteur electronique",
    ],
    "Informatique": [
        "ordinateur", "processeur", "windows",
        "linux", "macbook", "intel",
        "amd", "stockage ssd", "pc portable",
        "carte graphique",
    ],
    "Innovation": [
        "innovation", "invention", "prototype",
        "nouvelle technologie", "recherche scientifique",
        "decouverte", "startup",
    ],
}

def normalize(s):
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(
        c for c in s if not unicodedata.combining(c)
    )

def clean(s, limit=320):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()[:limit]

def get_text(element, names):
    for name in names:
        node = element.find(name)
        if node is not None and node.text:
            return node.text.strip()
    return ""

def category_for(title, description):
    # Donner la priorite aux mots-cles presents dans le titre.
    # Les correspondances doivent etre des mots entiers.
    title_norm = normalize(title)
    description_norm = normalize(description)
    scores = {}
    for category, words in KEYWORDS.items():
        score = 0
        for word in words:
            pattern = r"(?<!\w)" + re.escape(normalize(word)) + r"(?!\w)"
            if re.search(pattern, title_norm):
                score += 5
            elif re.search(pattern, description_norm):
                score += 1
        scores[category] = score
    best = max(scores, key=scores.get)
    return best if scores[best] >= 5 else "Actualités générales"

def parse_date(value):
    try:
        dt = email.utils.parsedate_to_datetime(value)
        return dt.astimezone(
            datetime.timezone.utc
        ).isoformat()
    except Exception:
        pass

    try:
        dt = datetime.datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(
            datetime.timezone.utc
        ).isoformat()
    except Exception:
        return datetime.datetime.now(
            datetime.timezone.utc
        ).isoformat()

def parse_feed(raw, source, forced_category=None):
    root = ET.fromstring(raw)
    entries = (
        root.findall(".//item")
        + root.findall(
            ".//{http://www.w3.org/2005/Atom}entry"
        )
    )

    results = []

    for entry in entries:
        title = clean(get_text(entry, [
            "title",
            "{http://www.w3.org/2005/Atom}title"
        ]), 220)

        description = clean(get_text(entry, [
            "description",
            "{http://www.w3.org/2005/Atom}summary",
            "{http://www.w3.org/2005/Atom}content"
        ]))

        link = get_text(entry, ["link"])

        if not link:
            for node in entry.findall(
                "{http://www.w3.org/2005/Atom}link"
            ):
                if node.attrib.get("rel", "alternate") == "alternate":
                    link = node.attrib.get("href", "")
                    break

        if not title or not link.startswith("http"):
            continue

        date = parse_date(get_text(entry, [
            "pubDate",
            "{http://www.w3.org/2005/Atom}published",
            "{http://www.w3.org/2005/Atom}updated"
        ]))

        image = ""
        for node in entry.iter():
            tag = node.tag.lower()
            if tag.endswith("}thumbnail") or tag.endswith("}content") or tag == "enclosure":
                candidate = node.attrib.get("url", "")
                medium = node.attrib.get("medium", "")
                kind = node.attrib.get("type", "")
                if candidate.startswith("http") and (tag.endswith("}thumbnail") or medium == "image" or kind.startswith("image/")):
                    image = candidate
                    break
        publisher = get_text(entry, ["source"]) or source
        if source == "news.google.com" and title.endswith(" - " + publisher):
            title = title[:-(len(publisher) + 3)]
        results.append({
            "image": image,
            "title": title,
            "url": link,
            "category": forced_category or category_for(title, description),
            "source": publisher,
            "date": date,
            "description": description
        })

    return results

items = []
successful = 0
feed_health = []

def collect_feed(url):
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TechpulsePersonal/1.0", "Accept": "application/rss+xml, application/xml, text/xml, */*"})
        with urllib.request.urlopen(request, timeout=9) as response:
            raw = response.read(2_000_000)
        forced = SPECIALIZED_FEEDS.get(url) or ("Automatisme" if url in DIRECT_INDUSTRY else None) or ("Automatisme" if urlparse(url).netloc in ("www.controleng.com", "www.automationworld.com", "www.industrialcyber.co") else None)
        found = parse_feed(raw, urlparse(url).netloc.replace("www.", ""), forced)
        return url, found, None
    except Exception as error:
        return url, [], str(error)[:150]

with ThreadPoolExecutor(max_workers=12) as executor:
    futures = [executor.submit(collect_feed, url) for url in FEEDS]
    for future in as_completed(futures):
        url, found, error = future.result()
        source = urlparse(url).netloc.replace("www.", "")
        if error is None:
            items.extend(found[:40])
            successful += 1
            feed_health.append({"source": source, "ok": True, "articles": len(found)})
            print("OK", source, len(found))
        else:
            feed_health.append({"source": source, "ok": False, "articles": 0})
            print("ERREUR", url, error)

# Si tous les flux echouent, conserver les donnees
# precedentes au lieu de vider le site.
path = Path("articles.json")

if successful == 0:
    print("Aucun flux accessible. Fichier conserve.")
    raise SystemExit(1)

seen = set()
seen_titles = set()
recent_titles = []
representatives = {}
unique = []
def title_fingerprint(value):
    words = re.findall(r"[a-z0-9]{3,}", normalize(value))
    ignored = {"les", "des", "une", "dans", "pour", "avec", "sur", "par", "plus", "son", "ses", "nouveau", "nouvelle", "voici", "comment"}
    return " ".join(sorted(w for w in words if w not in ignored))

# Preserve enriched images across collection runs.
previous_images = {}
previous_summaries = {}
previous_full_summaries = {}
if path.exists():
    try:
        old_articles = json.loads(path.read_text(encoding="utf-8")).get("articles", [])
        previous_images = {a.get("url", "").split("?")[0]: a.get("image") for a in old_articles if a.get("image")}
        previous_summaries = {a.get("url", "").split("?")[0]: a.get("ai_summary") for a in old_articles if a.get("ai_summary")}
        previous_full_summaries = {a.get("url", "").split("?")[0]: a.get("full_summary") for a in old_articles if a.get("full_summary")}
    except (OSError, ValueError):
        pass

for article in sorted(
    items,
    key=lambda a: a["date"],
    reverse=True
):
    key = article["url"].split("?")[0]
    fingerprint = title_fingerprint(article["title"])
    tokens = set(fingerprint.split())
    match = next((rep for category, other, rep in recent_titles if category == article["category"] and len(tokens) >= 6 and len(tokens & other) / max(1, len(tokens | other)) >= 0.85), None)
    rep = representatives.get(fingerprint) or match
    if rep is not None and key != rep["url"].split("?")[0]:
        links = rep.setdefault("related_sources", [])
        if article["source"] != rep["source"] and not any(x["url"] == article["url"] for x in links):
            links.append({k: article[k] for k in ("title", "source", "url", "date")})
    near_duplicate = match is not None
    if key not in seen and fingerprint not in seen_titles and not near_duplicate:
        recent_titles.append((article["category"], tokens, article))
        representatives[fingerprint] = article
        seen.add(key)
        seen_titles.add(fingerprint)
        if not article.get("image") and previous_images.get(key):
            article["image"] = previous_images[key]
        if previous_summaries.get(key):
            article["ai_summary"] = previous_summaries[key]
        if previous_full_summaries.get(key):
            article["full_summary"] = previous_full_summaries[key]
        unique.append(article)

# Preserve recent industrial coverage during specialized-feed outages.
if path.exists():
    try:
        old = json.loads(path.read_text(encoding="utf-8")).get("articles", [])
        cutoff = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=30)
        current_industry = sum(a["category"] in ("Automatisme", "Industrie 4.0") for a in unique)
        if current_industry < 30:
            for a in old:
                if a.get("category") not in ("Automatisme", "Industrie 4.0"):
                    continue
                key = a.get("url", "").split("?")[0]
                fp = title_fingerprint(a.get("title", ""))
                if key and key not in seen and fp not in seen_titles and datetime.datetime.fromisoformat(parse_date(a.get("date", ""))) >= cutoff:
                    unique.append(a)
                    seen.add(key)
                    seen_titles.add(fp)
            print("Couverture industrielle conservée:", sum(a["category"] in ("Automatisme", "Industrie 4.0") for a in unique))
    except (OSError, ValueError, TypeError):
        pass

# Protect the public feed against an abnormally degraded collection.
if path.exists():
    try:
        previous = json.loads(path.read_text(encoding="utf-8"))
        previous_count = len(previous.get("articles", []))
        if previous_count >= 80 and len(unique) < max(25, int(previous_count * 0.25)):
            print("Collecte anormalement faible:", len(unique), "vs", previous_count, "- ancienne version conservée")
            raise SystemExit(1)
    except (OSError, ValueError):
        pass

data = {
    "feed_health": {"checked": len(feed_health), "successful": successful, "failed": len(feed_health) - successful, "sources": feed_health},
    "updated_at": datetime.datetime.now(
        datetime.timezone.utc
    ).isoformat(),
    "successful_feeds": successful,
    "articles": ([a for a in unique if a["category"] == "Automatisme"][:180] + [a for a in unique if a["category"] != "Automatisme"][:270] + [a for a in unique if a["category"] == "Automatisme"][180:])[:450]
}

path.write_text(
    json.dumps(data, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("Articles:", len(data["articles"]))
print("Flux fonctionnels:", successful)
