"""mkdocs-macros-plugin hook module (module_name: main) + native MkDocs hook.

This is the ONLY place technical logic lives for turning docs/data/**
(plain YAML/Markdown content, safe for non-technical editors) into the
HTML structure defined by templates/*.html (owns all CSS classes).
"""
import re
from datetime import datetime, timezone
from pathlib import Path

import markdown as md
import yaml
from babel.dates import format_date
from jinja2 import Environment, FileSystemLoader

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "docs" / "data"
TEMPLATES_DIR = ROOT / "templates"

jinja_env = Environment(loader=FileSystemLoader(TEMPLATES_DIR))
jinja_env.filters["markdown"] = lambda text: md.markdown(text.strip()) if text else ""


def load_yaml(name):
    return yaml.safe_load((DATA_DIR / name).read_text(encoding="utf-8"))


def load_engagement(path):
    """One engagement from a Markdown file: YAML front matter (period,
    organisation, role, keywords) plus `## Werkzaamheden` and
    `## Belangrijkste prestaties` sections in the body."""
    text = path.read_text(encoding="utf-8")
    _, front, body = text.split("---\n", 2)
    item = yaml.safe_load(front)
    item["id"] = "opdracht-" + path.stem.replace("_", "-")
    sections = {}
    for chunk in re.split(r"^## +", body, flags=re.M)[1:]:
        title, _, content = chunk.partition("\n")
        sections[title.strip()] = content.strip()
    item["activities"] = sections.get("Werkzaamheden", "")
    item["achievements"] = sections.get("Belangrijkste prestaties", "")
    return item


def load_engagements():
    """All engagements, newest first. The file name (YYYY_organisation.md)
    is the only sort key."""
    files = sorted((DATA_DIR / "opdrachten").glob("*.md"), reverse=True)
    return [load_engagement(f) for f in files]


def courses_text(group):
    """Flat comma-separated text for one course group (name, institute, ...)."""
    parts = []
    for item in group["items"]:
        parts.append(item["name"])
        if item.get("institute"):
            parts.append(item["institute"])
    return ", ".join(parts)


def expertise_tags():
    """Twee groepen: handmatig gekozen kernexpertise (expertise.yml) en de rest,
    afgeleid uit de trefwoorden van de opdrachten plus de certificeringen,
    zonder dubbelen en zonder wat al door een uitgelicht trefwoord gedekt is."""
    config = load_yaml("expertise.yml")
    uitgelicht = [item["tag"] for item in config["uitgelicht"]]
    gedekt = {t.lower() for t in uitgelicht}
    for item in config["uitgelicht"]:
        gedekt.update(d.lower() for d in item.get("dekt", []))

    seen = set()
    overig = []

    def add(raw):
        tag = (raw or "").strip()
        key = tag.lower()
        if tag and key not in seen and key not in gedekt:
            seen.add(key)
            overig.append(tag)

    for engagement in load_engagements():
        for kw in (engagement.get("keywords") or "").split(","):
            add(kw)
    for cert in load_yaml("certifications.yml") or []:
        add(cert.get("name", ""))
    return uitgelicht, overig


def render(template, **context):
    return jinja_env.get_template(template).render(**context)


def define_env(env):
    """mkdocs-macros-plugin hook: registers {{ render_cv() }} for docs/cv.md.

    The page layout (order, titles, which parts are collapsible and open by
    default) comes from docs/data/cv.yml; the content from the files it names.
    """

    def inhoud(sectie):
        soort = sectie["type"]
        if soort == "profiel":
            return render("personal_data.html", **load_yaml(sectie["bron"]))
        if soort == "expertise":
            uitgelicht, overig = expertise_tags()
            return render("expertise_tags.html", uitgelicht=uitgelicht, overig=overig)
        if soort == "tekst":
            text = (DATA_DIR / sectie["bron"]).read_text(encoding="utf-8")
            return f"<div class='tekstblok tekst-md'>{md.markdown(env.render(text).strip())}</div>"
        if soort == "tabellen":
            return "\n".join(
                f"<div class=\"engagement-detail-item\"><div class=\"detail-label\">{t['label']}</div>"
                + render("education_table.html", rows=load_yaml(t["bron"]), bold=t.get("vet", False))
                + "</div>"
                for t in sectie["tabellen"]
            )
        if soort == "cursussen":
            groups = [{"period": g["period"], "items_text": courses_text(g)} for g in load_yaml(sectie["bron"])]
            return render("course_table.html", groups=groups)
        raise ValueError(f"Onbekend sectietype in cv.yml: {soort}")

    def render_sectie(sectie):
        if sectie["type"] == "opdrachten":
            body = render("engagement_item.html", items=load_engagements(), open_eerste=sectie.get("open_eerste", 0))
        else:
            body = inhoud(sectie)
            if sectie.get("inklapbaar"):
                body = render("uitklap_sectie.html", label=sectie["label"], inhoud=body, open=sectie.get("open", False))
        return render("sectie.html", id=sectie["id"], title=sectie["title"], inhoud=body)

    @env.macro
    def render_cv():
        secties = load_yaml("cv.yml")["sections"]
        return "<div class='block-sep'></div>\n\n".join(render_sectie(x) for x in secties)


def on_env(env, config, files):
    """Native MkDocs hook (separate mechanism from mkdocs-macros-plugin's define_env
    above): makes the contact sidebar available to overrides/main.html, the page
    shell template, which is rendered outside mkdocs-macros-plugin's per-page
    macro context.
    """
    links = load_yaml("contact.yml")
    env.globals["site"] = load_yaml("site.yml")
    env.globals["contact_sidebar_html"] = jinja_env.get_template("contact_sidebar.html").render(links=links)

    # Single source of truth for "today", computed once per build, so the
    # visible publication date and the PDF download filename can never drift
    # apart. Dutch month name via Babel's CLDR data - locale-independent
    # (doesn't rely on the OS/browser locale) and no hardcoded month names.
    today = datetime.now(timezone.utc).date()
    env.globals["publicatiedatum_nl"] = format_date(today, format="d MMMM y", locale="nl_NL")
    env.globals["publicatiedatum_iso"] = today.isoformat()
    env.globals["publicatiedatum_spaced"] = today.strftime("%Y %m %d")
    return env
