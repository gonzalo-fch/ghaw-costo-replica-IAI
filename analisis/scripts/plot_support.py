"""Dibujo y rasterización de figuras PNG del paquete de replicación."""

from html import escape
from importlib.metadata import PackageNotFoundError, version
from io import BytesIO
import json
import math

INK = "#17212a"
GRID = "#dce1e5"
BLUE = "#27577e"
ORANGE = "#ad5a20"
GREEN = "#356858"
RED = "#963e49"
GRAY = "#626970"
PURPLE = "#775089"
PALETTE = (BLUE, ORANGE, GREEN, RED, GRAY, PURPLE)
LEFT, RIGHT = 159, 616
PNG_DPI = 300


def number(value):
    return f"{value:,.0f}" if abs(value) >= 1000 else f"{value:.3g}"


def number_es(value):
    return number(value).translate(str.maketrans(",.", ".,"))


def log_cost(value):
    return math.log10(1 + value / .001)


def scale_cost(values):
    max_value = max(values, default=0)
    ticks = [0] + [10.0 ** exponent for exponent in range(-4, math.ceil(math.log10(max(max_value, .0001))) + 1)]
    upper = log_cost(ticks[-1])
    separated = [0]
    for tick in ticks[1:-1]:
        if (log_cost(tick) - log_cost(separated[-1])) / upper > .075:
            separated.append(tick)
    if separated[-1] and (log_cost(ticks[-1]) - log_cost(separated[-1])) / upper <= .075:
        separated.pop()
    return log_cost, [*separated, ticks[-1]], upper


class Figure:
    def __init__(self, title, subtitle, height=330, *, width_inches=6.9):
        self.height = height
        self.width_inches = width_inches
        self.elements = []
        self.marked_values = []
        self.rect(0, 0, 640, height, "#ffffff")
        if title:
            self.text(23, 26, title, size=18, weight="bold")
        if subtitle:
            self.text(23, 48, subtitle, fill=GRAY, size=13)

    def line(self, x1, y1, x2, y2, color=GRID, width=1, dash=""):
        self.elements.append(
            f'<line x1="{x1:.3f}" y1="{y1:.3f}" x2="{x2:.3f}" y2="{y2:.3f}" '
            f'stroke="{color}" stroke-width="{width}" stroke-dasharray="{dash}"/>'
        )

    def text(self, x, y, value, anchor="start", size=14, fill=INK, weight="normal", rotation=0):
        transform = f' transform="rotate({rotation} {x} {y})"' if rotation else ""
        self.elements.append(
            f'<text x="{x:.3f}" y="{y:.3f}" text-anchor="{anchor}" font-size="{size}" '
            f'fill="{fill}" font-weight="{weight}"{transform}>{escape(str(value))}</text>'
        )

    def rect(self, x, y, width, height, color, stroke="none"):
        self.elements.append(
            f'<rect x="{x:.3f}" y="{y:.3f}" width="{max(0, width):.3f}" '
            f'height="{max(0, height):.3f}" fill="{color}" stroke="{stroke}"/>'
        )

    def dot(self, x, y, color=BLUE, radius=2, opacity=1, value=None):
        if value is not None and 0 <= x <= 640 and 0 <= y <= self.height:
            self.marked_values.append(value)
        self.elements.append(
            f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{radius}" fill="{color}" '
            f'fill-opacity="{opacity}"/>'
        )

    def path(self, points, color=BLUE, dash="", opacity=1):
        coordinates = " ".join(f"{x:.3f},{y:.3f}" for x, y in points)
        self.elements.append(
            f'<polyline points="{coordinates}" fill="none" stroke="{color}" '
            f'stroke-width="1.8" opacity="{opacity}" stroke-dasharray="{dash}"/>'
        )

    def legend(self, labels, colors, y):
        step = (RIGHT - 23) / max(1, len(labels))
        for index, (label, color) in enumerate(zip(labels, colors)):
            x = 24 + index * step
            self.rect(x, y - 9, 12, 9, color, stroke="#42484c")
            self.text(x + 17, y, label, size=12)

    def horizontal_axis(self, x, ticks, top, bottom, label, formatter=number, *, left=LEFT, right=RIGHT,
                        font_size=11):
        for tick in ticks:
            self.line(x(tick), top, x(tick), bottom)
            self.text(x(tick), bottom + font_size + 6, formatter(tick), anchor="middle", size=font_size)
        self.line(left, bottom, right, bottom, INK)
        self.text((left + right) / 2, bottom + font_size * 2 + 14, label, anchor="middle", size=font_size + 1)

    def save(self, path, title, *, check_layout=False):
        import cairosvg
        from PIL import Image, PngImagePlugin

        dimensions = f'width="{self.width_inches}in" height="{self.width_inches * self.height / 640:.6f}in"'
        drawing = (
            f'<svg xmlns="http://www.w3.org/2000/svg" {dimensions} viewBox="0 0 640 {self.height}" '
            'font-family="DejaVu Sans, sans-serif">\n'
            + "\n".join(self.elements) + "\n</svg>\n"
        )
        if check_layout:
            validate_text_layout(drawing, title)
        png_bytes = cairosvg.svg2png(bytestring=drawing.encode("utf-8"), dpi=PNG_DPI)
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("Title", title)
        if check_layout:
            metadata.add_text("TextLayout", "validated")
        if self.marked_values:
            metadata.add_text("MarkedValuesUSD", json.dumps(self.marked_values))
        path.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(BytesIO(png_bytes)) as image:
            image.save(path, dpi=(PNG_DPI, PNG_DPI), pnginfo=metadata)


def rendering_dependencies():
    import cairocffi

    dependencies = {"CairoSVG": version("CairoSVG"), "Pillow": version("Pillow"),
                    "Cairo": cairocffi.cairo_version_string(), "font_family": "DejaVu Sans"}
    for package in ("cairocffi", "cssselect2", "defusedxml", "tinycss2", "cffi", "pycparser", "webencodings"):
        try:
            dependencies[package] = version(package)
        except PackageNotFoundError:
            continue
    return dependencies


def bar_chart(title, subtitle, rows, labels, colors, unit, *, stacked=False, cost_scale=False):
    """Cada fila contiene una etiqueta y los valores que aparecen en la leyenda."""
    groups = [(name, values) for name, values in rows]
    top = 89
    row_height = max(36, 13 * len(labels) + 12) if not stacked else 29
    bottom = top + row_height * len(groups) + 7
    figure = Figure(title, subtitle, bottom + 56)
    figure.legend(labels, colors, 71)
    observed = [value for _, values in groups for value in values if value is not None]
    totals = [sum(value for value in values if value is not None) for _, values in groups]
    maximum = max(totals if stacked else observed, default=0)
    if cost_scale:
        transform, ticks, max_x = scale_cost([maximum])
    elif unit == "%":
        transform, ticks, max_x = float, [0, 25, 50, 75, 100], 100
    else:
        transform = float
        step = 10 ** math.floor(math.log10(maximum or 1))
        interval = next(factor * step for factor in (.2, .25, .5, 1, 2, 2.5, 5, 10)
                        if maximum <= 5 * factor * step)
        ticks = [interval * index for index in range(math.ceil((maximum or 1) / interval) + 1)]
        max_x = ticks[-1]
    def x(value):
        return LEFT + (RIGHT - LEFT) * transform(value) / max_x
    figure.horizontal_axis(x, ticks, top, bottom, unit)
    for index, (name, values) in enumerate(groups):
        y = top + index * row_height + 8
        short = name if len(name) <= 25 else name[:24] + "…"
        figure.text(LEFT - 7, y + 10, short, anchor="end", size=min(11, 245 / max(1, len(short))))
        base = 0
        for series, (value, color) in enumerate(zip(values, colors)):
            y_bar = y if stacked else y + 13 * series
            if value is None:
                if not stacked:
                    figure.text(LEFT + 4, y_bar + 9, "—", size=11, fill=GRAY)
                continue
            end = base + value
            if value:
                figure.rect(x(base), y_bar, x(end) - x(base), 10 if not stacked else 14, color)
                if stacked and x(end) - x(base) > 28:
                    figure.text((x(end) + x(base)) / 2, y_bar + 10.5, str(series + 1),
                                anchor="middle", fill="#ffffff", size=10)
            elif not stacked:
                figure.line(LEFT, y_bar, LEFT, y_bar + 10, color, 3)
            if stacked:
                base = end
        if stacked and all(value is None for value in values):
            figure.text(LEFT + 4, y + 10, "—", size=11, fill=GRAY)
    return figure


def validate_text_layout(drawing, name):
    from itertools import combinations
    from xml.etree import ElementTree

    import cairocffi as cairo

    root = ElementTree.fromstring(drawing)
    _, _, width, height = map(float, root.attrib["viewBox"].split())
    ctx = cairo.Context(cairo.ImageSurface(cairo.FORMAT_A8, 1, 1))
    rectangles = []
    for node in root.findall("{http://www.w3.org/2000/svg}text"):
        if not node.text:
            continue
        attrs = node.attrib
        x, y = float(attrs["x"]), float(attrs["y"])
        weight = cairo.FONT_WEIGHT_BOLD if attrs["font-weight"] == "bold" else cairo.FONT_WEIGHT_NORMAL
        ctx.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, weight)
        ctx.set_font_size(float(attrs["font-size"]))
        left, top, w, h, advance, _ = ctx.text_extents(node.text)
        shift = {"start": 0, "middle": advance / 2, "end": advance}[attrs["text-anchor"]]
        left -= shift
        angle = math.radians(float(attrs["transform"].removeprefix("rotate(").split()[0])) if "transform" in attrs else 0
        corners = [(x + a * math.cos(angle) - b * math.sin(angle),
                    y + a * math.sin(angle) + b * math.cos(angle))
                   for a in (left, left + w) for b in (top, top + h)]
        xs, ys = zip(*corners)
        box = (min(xs), min(ys), max(xs), max(ys))
        if box[0] < 1 or box[1] < 1 or box[2] > width - 1 or box[3] > height - 1:
            raise ValueError(f"Texto fuera del margen en {name}: {node.text}")
        rectangles.append((node.text, box))
    for (label, (x1, y1, x2, y2)), (other, (a1, b1, a2, b2)) in combinations(rectangles, 2):
        if min(x2, a2) - max(x1, a1) > 1 and min(y2, b2) - max(y1, b1) > 1:
            raise ValueError(f"Rótulos superpuestos en {name}: {label} / {other}")
