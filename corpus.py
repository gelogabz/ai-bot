"""Load the local bettergov.ph snapshot into a flat list of documents.

Two sources are merged:

- ``data/services.json`` — the site's own directory index: services, government
  offices, and agency websites.
- ``data/guides.json`` — rendered ``/guides/*`` pages, split into passages so a
  long how-to does not drown the ranking.

Both files are produced by the tools in ``tools/`` and committed, so the
assistant runs without network access.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"

GUIDE_CHUNK_CHARS = 1000
GUIDE_CHUNK_OVERLAP = 160


@dataclass
class Document:
    id: str
    title: str
    text: str
    url: str
    kind: str
    meta: dict = field(default_factory=dict)


def _join(*parts):
    return " ".join(str(p).strip() for p in parts if p)


def _service_record(record):
    category = (record.get("category") or {}).get("name", "")
    subcategory = (record.get("subcategory") or {}).get("name", "")
    return Document(
        id=record.get("id") or record["slug"],
        title=record.get("service") or record.get("name") or record["slug"],
        text=_join(
            f"Service: {record.get('service', '')}",
            f"Category: {category}" if category else "",
            f"Subcategory: {subcategory}" if subcategory else "",
            f"Official link: {record.get('url', '')}" if record.get("url") else "",
        ),
        url=record.get("url") or f"https://bettergov.ph/services",
        kind="service",
        meta={"category": category, "subcategory": subcategory},
    )


def _office_record(record):
    officials = "; ".join(
        f"{o.get('role', '')}: {o.get('name', '')}".strip(": ")
        for o in record.get("officials", [])
    )
    label = record.get("name") or record["slug"]
    return Document(
        id=record.get("id") or record["slug"],
        title=label,
        text=_join(
            f"Government office: {label}",
            f"Type: {record.get('office_type')}" if record.get("office_type") else "",
            f"Officials — {officials}" if officials else "",
            f"Address: {record.get('address')}" if record.get("address") else "",
            f"Website: {record.get('website')}" if record.get("website") else "",
            f"Email: {record.get('email')}" if record.get("email") else "",
            f"Contact: {record.get('contact')}" if record.get("contact") else "",
        ),
        url=f"https://bettergov.ph/directory/{record['slug']}",
        kind="office",
    )


def _website_record(record):
    label = record.get("name") or record["slug"]
    return Document(
        id=record.get("id") or record["slug"],
        title=label,
        text=_join(
            f"Agency: {label}",
            f"Address: {record.get('address')}" if record.get("address") else "",
            f"Website: {record.get('website')}" if record.get("website") else "",
            f"Email: {record.get('email')}" if record.get("email") else "",
            f"Contact: {record.get('contact')}" if record.get("contact") else "",
            f"Parent department: {record.get('parent_department')}" if record.get("parent_department") else "",
        ),
        url=(f"https://{record['website']}" if record.get("website") else f"https://bettergov.ph/directory/{record['slug']}"),
        kind="agency",
    )


_RECORD_BUILDERS = {
    "service": _service_record,
    "directory_item": _office_record,
    "website": _website_record,
}


def _guide_documents(guide):
    title = guide.get("title") or guide["slug"]
    text = guide.get("text", "")
    if len(text) <= GUIDE_CHUNK_CHARS:
        return [Document(id=guide["slug"], title=title, text=text, url=guide["url"], kind="guide")]

    documents = []
    start = 0
    index = 0
    step = GUIDE_CHUNK_CHARS - GUIDE_CHUNK_OVERLAP
    while start < len(text):
        chunk = text[start:start + GUIDE_CHUNK_CHARS].strip()
        if chunk:
            documents.append(Document(
                id=f"{guide['slug']}#{index}",
                title=f"{title} (part {index + 1})",
                text=chunk,
                url=guide["url"],
                kind="guide",
            ))
        index += 1
        start += step
    return documents


def load_documents(data_dir=DATA_DIR):
    """Return every document, services first then guides."""
    documents = []

    services_path = data_dir / "services.json"
    if services_path.exists():
        for record in json.loads(services_path.read_text()):
            builder = _RECORD_BUILDERS.get(record.get("type"))
            if builder:
                documents.append(builder(record))

    guides_path = data_dir / "guides.json"
    if guides_path.exists():
        for guide in json.loads(guides_path.read_text()):
            documents.extend(_guide_documents(guide))

    return documents
