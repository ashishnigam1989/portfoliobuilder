"""Validate ThemeTokensPayloadV1 against a template schema. Unknown keys fail earlier."""

from app.modules.templates.domain.contrast import contrast_ratio

_DENSITIES = frozenset({"COMPACT", "COMFORTABLE", "SPACIOUS"})
_MODES = frozenset({"LIGHT", "DARK", "SYSTEM"})


class ThemeRejected(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def _string_list(schema: dict[str, object], key: str) -> list[str]:
    value = schema.get(key)
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise ThemeRejected("VALIDATION_ERROR", "The template schema is missing token choices.")
    return [str(item) for item in value]


def _backgrounds(schema: dict[str, object]) -> dict[str, str]:
    value = schema.get("palette_backgrounds")
    if not isinstance(value, dict):
        raise ThemeRejected(
            "VALIDATION_ERROR", "The template schema is missing palette backgrounds."
        )
    backgrounds: dict[str, str] = {}
    for key, item in value.items():
        if not isinstance(key, str) or not isinstance(item, str):
            raise ThemeRejected("VALIDATION_ERROR", "Palette backgrounds are not valid.")
        backgrounds[key] = item
    return backgrounds


def _ratio(schema: dict[str, object]) -> float:
    value = schema.get("min_contrast_ratio", 4.5)
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ThemeRejected("VALIDATION_ERROR", "The contrast floor is not valid.")
    return float(value)


def validate_theme_tokens(
    payload: dict[str, object], schema: dict[str, object]
) -> dict[str, object]:
    allowed_keys = {
        "schema_version",
        "palette_preset_id",
        "accent_hex",
        "heading_font_id",
        "body_font_id",
        "density",
        "color_mode",
    }
    unknown = sorted(set(payload) - allowed_keys)
    if unknown:
        raise ThemeRejected(
            "VALIDATION_ERROR",
            f"Unknown theme token keys: {', '.join(unknown)}.",
        )
    if payload.get("schema_version") != 1:
        raise ThemeRejected("VALIDATION_ERROR", "Theme tokens must use schema version 1.")
    palette = payload.get("palette_preset_id")
    heading = payload.get("heading_font_id")
    body = payload.get("body_font_id")
    density = payload.get("density")
    color_mode = payload.get("color_mode")
    if not isinstance(palette, str) or palette not in _string_list(schema, "allowed_palettes"):
        raise ThemeRejected("VALIDATION_ERROR", "That palette is not in this template schema.")
    if not isinstance(heading, str) or heading not in _string_list(schema, "allowed_heading_fonts"):
        raise ThemeRejected("VALIDATION_ERROR", "That heading font is not in this template schema.")
    if not isinstance(body, str) or body not in _string_list(schema, "allowed_body_fonts"):
        raise ThemeRejected("VALIDATION_ERROR", "That body font is not in this template schema.")
    if density not in _DENSITIES or not isinstance(density, str):
        raise ThemeRejected(
            "VALIDATION_ERROR", "Density must be COMPACT, COMFORTABLE, or SPACIOUS."
        )
    if color_mode not in _MODES or not isinstance(color_mode, str):
        raise ThemeRejected("VALIDATION_ERROR", "Color mode must be LIGHT, DARK, or SYSTEM.")
    accent = payload.get("accent_hex")
    if accent is not None:
        if not isinstance(accent, str) or len(accent) != 7 or accent[0] != "#":
            raise ThemeRejected("VALIDATION_ERROR", "Accent must be a #RRGGBB color.")
        hex_body = accent[1:]
        if len(hex_body) != 6 or any(
            character not in "0123456789abcdefABCDEF" for character in hex_body
        ):
            raise ThemeRejected("VALIDATION_ERROR", "Accent must be a #RRGGBB color.")
        backgrounds = _backgrounds(schema)
        background = backgrounds.get(palette)
        if background is None:
            raise ThemeRejected("VALIDATION_ERROR", "That palette has no background in the schema.")
        if contrast_ratio(accent, background) < _ratio(schema):
            raise ThemeRejected(
                "THEME_CONTRAST_VIOLATION",
                "That accent does not meet this template's contrast floor.",
            )
    return {
        "schema_version": 1,
        "palette_preset_id": palette,
        "accent_hex": accent,
        "heading_font_id": heading,
        "body_font_id": body,
        "density": density,
        "color_mode": color_mode,
    }


def compatible_tokens(
    current: dict[str, object],
    defaults: dict[str, object],
    schema: dict[str, object],
    *,
    preserve: bool,
) -> dict[str, object]:
    if not preserve:
        return validate_theme_tokens(defaults, schema)
    candidate = dict(defaults)
    for key in ("palette_preset_id", "heading_font_id", "body_font_id", "density", "color_mode"):
        if key in current:
            candidate[key] = current[key]
    if "accent_hex" in current:
        candidate["accent_hex"] = current["accent_hex"]
    try:
        return validate_theme_tokens(candidate, schema)
    except ThemeRejected:
        return validate_theme_tokens(defaults, schema)
