"""WCAG relative luminance. Palette hex values stay in template schema data."""


def _channel(value: int) -> float:
    scaled = value / 255
    if scaled <= 0.04045:
        return float(scaled / 12.92)
    powered = ((scaled + 0.055) / 1.055) ** 2.4
    return float(powered)


def relative_luminance(hex_color: str) -> float:
    cleaned = hex_color.removeprefix("#")
    red = int(cleaned[0:2], 16)
    green = int(cleaned[2:4], 16)
    blue = int(cleaned[4:6], 16)
    return 0.2126 * _channel(red) + 0.7152 * _channel(green) + 0.0722 * _channel(blue)


def contrast_ratio(foreground: str, background: str) -> float:
    lighter = relative_luminance(foreground)
    darker = relative_luminance(background)
    if darker > lighter:
        lighter, darker = darker, lighter
    return (lighter + 0.05) / (darker + 0.05)
