"""Single-column ATS PDF. Text is selectable. There are no images or skill bars."""

from collections.abc import Mapping

_RENDERER_VERSION = "text-pdf-v1"


def renderer_version() -> str:
    return _RENDERER_VERSION


def render_resume_pdf(snapshot: Mapping[str, object]) -> bytes:
    lines = _lines(snapshot)
    page_size = _page_size(snapshot)
    return _document(lines, page_size)


def _page_size(snapshot: Mapping[str, object]) -> tuple[int, int]:
    layout = snapshot.get("layout")
    tokens = layout.get("formatting_tokens") if isinstance(layout, Mapping) else None
    page = tokens.get("page_size") if isinstance(tokens, Mapping) else None
    if page == "LETTER":
        return (612, 792)
    return (595, 842)


def _lines(snapshot: Mapping[str, object]) -> list[tuple[str, int]]:
    lines: list[tuple[str, int]] = []
    header = snapshot.get("header")
    if isinstance(header, Mapping):
        name = _text(header.get("full_name")) or "Resume"
        lines.append((name, 16))
        headline = _text(header.get("headline"))
        if headline:
            lines.append((headline, 11))
        contact = [
            _text(header.get("email")),
            _text(header.get("phone")),
            _text(header.get("location_label")),
        ]
        contact_line = " | ".join(part for part in contact if part)
        if contact_line:
            lines.append((contact_line, 10))
        links = header.get("links")
        if isinstance(links, list):
            for link in links:
                if not isinstance(link, Mapping):
                    continue
                label = _text(link.get("label")) or _text(link.get("url"))
                if label:
                    lines.append((label, 10))
    role = _text(snapshot.get("target_role_title"))
    if role:
        lines.append((f"Target role: {role}", 10))
    sections = snapshot.get("sections")
    if isinstance(sections, list):
        for section in sections:
            if isinstance(section, Mapping):
                lines.extend(_section_lines(section))
    if not lines:
        lines.append(("Resume", 16))
    return lines


def _section_lines(section: Mapping[str, object]) -> list[tuple[str, int]]:
    if section.get("is_visible") is False:
        return []
    title = _text(section.get("title")) or _text(section.get("slot_key")) or "Section"
    body: list[tuple[str, int]] = [(title, 13)]
    summary = _text(section.get("text"))
    if summary:
        body.extend((part, 10) for part in _wrap(summary))
    groups = section.get("groups")
    if isinstance(groups, list):
        for group in groups:
            if not isinstance(group, Mapping):
                continue
            names = group.get("names")
            category = _text(group.get("category"))
            joined = (
                ", ".join(_text(name) for name in names if _text(name))
                if isinstance(names, list)
                else ""
            )
            if joined:
                prefix = f"{category}: " if category else ""
                body.extend((part, 10) for part in _wrap(f"{prefix}{joined}"))
    grouped = section.get("groups")
    items = section.get("items")
    if isinstance(items, list) and not (isinstance(grouped, list) and grouped):
        for item in items:
            if isinstance(item, Mapping) and item.get("is_visible") is not False:
                body.extend(_item_lines(item))
    if len(body) == 1:
        return []
    return body


def _item_lines(item: Mapping[str, object]) -> list[tuple[str, int]]:
    primary = _text(item.get("role_title")) or _text(item.get("title")) or _text(item.get("name"))
    secondary = _text(item.get("organization_name")) or _text(item.get("institution_name"))
    dates = _text(item.get("dates"))
    heading = " - ".join(part for part in (primary, secondary) if part)
    if dates:
        heading = f"{heading} ({dates})" if heading else dates
    lines: list[tuple[str, int]] = []
    if heading:
        lines.append((heading, 11))
    detail = _text(item.get("detail"))
    if detail:
        lines.extend((part, 10) for part in _wrap(detail))
    highlights = item.get("highlights")
    if isinstance(highlights, list):
        for highlight in highlights:
            text = _text(highlight)
            if text:
                lines.extend((part, 10) for part in _wrap(f"- {text}"))
    return lines


def _wrap(value: str, width: int = 90) -> list[str]:
    words = value.split()
    if not words:
        return []
    rows: list[str] = []
    current = words[0]
    for word in words[1:]:
        if len(current) + 1 + len(word) > width:
            rows.append(current)
            current = word
        else:
            current = f"{current} {word}"
    rows.append(current)
    return rows


def _text(value: object) -> str:
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())


def _document(lines: list[tuple[str, int]], page_size: tuple[int, int]) -> bytes:
    width, height = page_size
    pages = _paginate(lines, height)
    objects: list[bytes] = []
    page_ids: list[int] = []
    font_id = 3 + (len(pages) * 2)
    next_id = 3
    content_ids: list[int] = []
    for _page in pages:
        content_ids.append(next_id)
        page_ids.append(next_id + 1)
        next_id += 2
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    for index, page in enumerate(pages):
        stream = _stream(page)
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")
        objects.append(
            (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {width} {height}] "
                f"/Contents {content_ids[index]} 0 R "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>"
            ).encode()
        )
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    return _assemble(objects)


def _paginate(lines: list[tuple[str, int]], height: int) -> list[list[tuple[str, int]]]:
    pages: list[list[tuple[str, int]]] = []
    current: list[tuple[str, int]] = []
    used = 56
    limit = height - 48
    for line in lines:
        step = line[1] + 6
        if current and used + step > limit:
            pages.append(current)
            current = []
            used = 56
        current.append(line)
        used += step
    if current:
        pages.append(current)
    return pages or [[("Resume", 16)]]


def _stream(lines: list[tuple[str, int]]) -> bytes:
    commands = ["BT", "50 780 Td"]
    for text, size in lines:
        commands.append(f"/F1 {size} Tf")
        commands.append(f"({_escape(text)}) Tj")
        commands.append(f"0 -{size + 6} Td")
    commands.append("ET")
    return "\n".join(commands).encode("latin-1", errors="replace")


def _escape(value: str) -> str:
    encoded = value.encode("latin-1", errors="replace").decode("latin-1")
    return encoded.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _assemble(objects: list[bytes]) -> bytes:
    chunks = [b"%PDF-1.4\n"]
    offsets = [0]
    for index, body in enumerate(objects, start=1):
        offsets.append(sum(len(chunk) for chunk in chunks))
        chunks.append(f"{index} 0 obj\n".encode() + body + b"\nendobj\n")
    xref_at = sum(len(chunk) for chunk in chunks)
    xref = [f"xref\n0 {len(objects) + 1}\n", "0000000000 65535 f \n"]
    xref.extend(f"{offset:010d} 00000 n \n" for offset in offsets[1:])
    trailer = f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n"
    return b"".join(chunks) + "".join(xref).encode() + trailer.encode()
