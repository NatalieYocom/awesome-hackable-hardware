from dataclasses import dataclass
import pathlib
import re
import yaml

SRC_DIR = pathlib.Path("src")
DEVICES_DIR = SRC_DIR / "devices"
TEMPLATE_FILE = SRC_DIR / "readme-source.md"
README_FILE = pathlib.Path("README.md")

DEVICES_PLACEHOLDER = "{{DEVICES}}"
TOC_PLACEHOLDER = "{{TOC}}"
PLACEHOLDER_TOOLS = {"", "tool 1", "tool 2", "tool 3"}

DIFFICULTY_BADGES = {
    "trivial": "🟢 Trivial",
    "easy": "🟢 Easy",
    "intermediate": "🟡 Intermediate",
    "difficult": "🔴 Difficult",
    "hard": "🔴 Hard",
}

BRICK_BADGES = {
    "none": "🟢 None",
    "unlikely": "🟡 Unlikely",
    "likely": "🔴 Likely",
}


@dataclass(frozen=True)
class Device:
    name: str
    mod_type: str
    difficulty: str
    firmware: str
    reversible: str
    brick: str
    tools: str
    guide_url: str
    cfw_url: str
    image_url: str
    notes: str


def slugify(text: str) -> str:
    """Match GitHub's heading anchor generation."""
    slug = text.strip().lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    return re.sub(r"\s+", "-", slug)


def clean_url(raw_url: object) -> str:
    url = str(raw_url or "").strip()
    if not url or "example.com" in url:
        return ""
    if not url.startswith(("http://", "https://")):
        return f"https://{url}"
    return url


def format_badge(raw_value: object, badges: dict[str, str]) -> str:
    value = str(raw_value or "").strip()
    if not value or value == "-":
        return "-"
    return badges.get(value.lower(), value.capitalize())


def format_reversible(raw_value: object) -> str:
    if isinstance(raw_value, bool):
        return "Yes" if raw_value else "No"
    if isinstance(raw_value, str):
        normalized = raw_value.strip().lower()
        if normalized in {"true", "yes", "1"}:
            return "Yes"
        if normalized in {"false", "no", "0"}:
            return "No"
    return "-"


def format_tools(raw_tools: object) -> str:
    if isinstance(raw_tools, list):
        items = [
            str(tool).strip()
            for tool in raw_tools
            if str(tool).strip().lower() not in PLACEHOLDER_TOOLS
        ]
        return ", ".join(items)
    value = str(raw_tools or "").strip()
    return "" if value.lower() in PLACEHOLDER_TOOLS else value

def clean_image_path(raw_img: object) -> str:
    img = str(raw_img or "").strip()
    if not img or "example.com" in img:
        return ""
    if img.startswith(("http://", "https://")):
        return img
    return img.lstrip("./")

def parse_device(raw_data: dict) -> Device | None:
    data = {str(k).strip().lower(): v for k, v in raw_data.items()}
    name = str(data.get("name") or "").strip()
    if not name:
        return None

    notes = str(data.get("notes") or "").strip()
    notes = "" if notes.lower() == "example" else " ".join(notes.split())

    return Device(
        name=name,
        mod_type=str(data.get("type") or "-").strip(),
        difficulty=format_badge(data.get("difficulty"), DIFFICULTY_BADGES),
        firmware=str(data.get("firmware") or "-").strip(),
        reversible=format_reversible(data.get("reversible")),
        brick=format_badge(data.get("brick"), BRICK_BADGES),
        tools=format_tools(data.get("tools")),
        guide_url=clean_url(data.get("guide")),
        cfw_url=clean_url(data.get("cfw")),
        image_url=clean_image_path(data.get("image")),
        notes=notes,
    )


def get_category_heading(category_dir: pathlib.Path) -> str:
    name_file = category_dir / "foldername_"
    if name_file.exists():
        custom_name = name_file.read_text(encoding="utf-8").strip()
        if custom_name:
            return custom_name
    return category_dir.name.replace("-", " ").title()


def load_categories(devices_dir: pathlib.Path) -> list[tuple[str, list[Device]]]:
    if not devices_dir.exists():
        return []

    categories: list[tuple[str, list[Device]]] = []
    for category_dir in sorted(p for p in devices_dir.iterdir() if p.is_dir()):
        devices: list[Device] = []
        for yml_file in sorted(category_dir.glob("*.yml")):
            if yml_file.name.startswith("_"):
                continue
            raw_data = yaml.safe_load(yml_file.read_text(encoding="utf-8")) or {}
            if not isinstance(raw_data, dict):
                continue
            device = parse_device(raw_data)
            if device:
                devices.append(device)

        if devices:
            devices.sort(key=lambda d: d.name.lower())
            categories.append((get_category_heading(category_dir), devices))

    return categories


def render_toc(categories: list[tuple[str, list[Device]]]) -> str:
    lines = ["## Categories", ""]
    for heading, devices in categories:
        count = len(devices)
        noun = "device" if count == 1 else "devices"
        lines.append(f"- [{heading}](#{slugify(heading)}) *({count} {noun})*")
    return "\n".join(lines)


def render_device_card(device: Device) -> str:
    lines = [f"### {device.name}"]

    if device.image_url:
        lines.append(f'<img src="{device.image_url}" alt="{device.name}" height="140" />')
        lines.append("")

    lines.append(
        f"> **Type:** `{device.mod_type}` &nbsp;|&nbsp; "
        f"**Difficulty:** {device.difficulty} &nbsp;|&nbsp; "
        f"**Firmware:** `{device.firmware}` &nbsp;|&nbsp; "
        f"**Reversible:** {device.reversible} &nbsp;|&nbsp; "
        f"**Brick Risk:** {device.brick}"
    )

    links = [
        f"[{label}]({url})"
        for label, url in (("📖 Guide", device.guide_url), ("⚙️ CFW", device.cfw_url))
        if url
    ]

    meta_lines = [
        ("Tools", device.tools),
        ("Links", " &nbsp;•&nbsp; ".join(links)),
        ("Notes", device.notes),
    ]
    for label, value in meta_lines:
        if value:
            lines.append(f"- **{label}:** {value}")

    return "\n".join(lines)


def render_categories(categories: list[tuple[str, list[Device]]]) -> str:
    sections = []
    for heading, devices in categories:
        blocks = [f"## {heading}", *(render_device_card(d) for d in devices)]
        sections.append("\n\n---\n\n".join(blocks))
    return "\n\n<br>\n\n".join(sections)


def inject_sections(template: str, toc: str, devices_md: str) -> str:
    if TOC_PLACEHOLDER in template:
        output = template.replace(TOC_PLACEHOLDER, toc)
    else:
        devices_md = f"{toc}\n\n---\n\n{devices_md}"
        output = template

    if DEVICES_PLACEHOLDER in output:
        return output.replace(DEVICES_PLACEHOLDER, devices_md)
    return f"{output.rstrip()}\n\n{devices_md}\n"


def build() -> None:
    if not TEMPLATE_FILE.exists():
        raise FileNotFoundError(f"Missing template file: {TEMPLATE_FILE}")

    template = TEMPLATE_FILE.read_text(encoding="utf-8")
    categories = load_categories(DEVICES_DIR)
    toc = render_toc(categories)
    devices_md = render_categories(categories)
    output = inject_sections(template, toc, devices_md)

    README_FILE.write_text(output, encoding="utf-8")
    print(f"Successfully generated {README_FILE} with {len(categories)} categories.")


if __name__ == "__main__":
    build()
