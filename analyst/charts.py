"""Small animated HTML/SVG charts (CSS only, respects reduced motion)."""
from base64 import b64encode
from html import escape

from .engine import money


SVG_CSS = (
    ".stroke{fill:none;stroke:#0F766E;stroke-width:3;stroke-linejoin:round;"
    "stroke-dasharray:1;animation:draw 1.3s ease-out both}"
    ".area{fill:#CFE7E2;opacity:.45;animation:fade 1.6s ease-in both}"
    ".dot{fill:#fff;stroke:#0F766E;stroke-width:2;animation:fade .4s 1.1s both}"
    ".peak{fill:#E8A317;animation:fade .4s 1.2s both}"
    "@keyframes draw{from{stroke-dashoffset:1}}@keyframes fade{from{opacity:0}}"
    "@media(prefers-reduced-motion:reduce){*{animation:none!important}}")


def bars(points) -> str:
    top = max((abs(v) for _, v in points), default=0) or 1
    rows = "".join(
        f'<div class="bar-row"><span class="bar-name">{escape(k)}</span>'
        f'<span class="bar-track"><i style="width:{abs(v) / top * 100:.1f}%;'
        f'animation-delay:{i * 70}ms"></i></span>'
        f'<span class="bar-value">{money(v)}</span></div>'
        for i, (k, v) in enumerate(points))
    return f'<div class="bars">{rows}</div>'


def line(points) -> str:
    values = [v for _, v in points]
    low, high = min(0, *values), max(values) or 1
    w, h = 720, 220
    step = w / max(len(points) - 1, 1)
    xy = [(i * step, h - (v - low) / ((high - low) or 1) * (h - 16) - 4)
          for i, v in enumerate(values)]
    path = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    best = values.index(max(values))
    dots = "".join(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{7 if i == best else 4}" '
        f'class="{"peak" if i == best else "dot"}"/>' for i, (x, y) in enumerate(xy))
    # st.html strips inline SVG, so the chart is sent as an image with its own animation.
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-10 -10 {w + 20} {h + 20}">'
           f'<style>{SVG_CSS}</style>'
           f'<polygon class="area" points="0,{h} {path} {xy[-1][0]:.1f},{h}"/>'
           f'<polyline class="stroke" pathLength="1" points="{path}"/>{dots}</svg>')
    data = b64encode(svg.encode()).decode()
    return (f'<div class="line"><img src="data:image/svg+xml;base64,{data}" '
            f'alt="Monthly trend. Highest: {escape(points[best][0])}, {money(values[best])}">'
            f'<div class="axis"><span>{escape(points[0][0])}</span>'
            f'<span>{escape(points[-1][0])}</span></div></div>')


def changes(items) -> str:
    """Rises and falls, each labelled with a sign so colour is not the only cue."""
    top = max((abs(v) for _, v in items), default=0) or 1
    rows = "".join(
        f'<div class="bar-row change {"up" if v > 0 else "down"}">'
        f'<span class="bar-name">{escape(k)}</span><span class="bar-track">'
        f'<i style="width:{abs(v) / top * 100:.1f}%;animation-delay:{i * 70}ms"></i></span>'
        f'<span class="bar-value">{"+" if v > 0 else "-"}{money(abs(v))}</span></div>'
        for i, (k, v) in enumerate(items))
    return f'<div class="bars">{rows}</div>'


def forecast_line(history, future) -> str:
    """Solid line for the past, dashed line and shaded range for the estimate."""
    w, h = 720, 220
    top = max([v for _, v in history] + [f[3] for f in future]) or 1
    step = w / (len(history) + len(future) - 1)

    def point(i, v):
        return f"{i * step:.1f},{h - v / top * (h - 16) - 4:.1f}"

    n = len(history) - 1
    past = " ".join(point(i, v) for i, (_, v) in enumerate(history))
    start = point(n, history[-1][1])
    ahead = " ".join([start] + [point(n + i + 1, f[1]) for i, f in enumerate(future)])
    band = " ".join([start] + [point(n + i + 1, f[3]) for i, f in enumerate(future)]
                    + [point(n + i + 1, f[2]) for i, f in reversed(list(enumerate(future)))])
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-10 -10 {w + 20} {h + 20}">'
           f'<style>{SVG_CSS}.band{{fill:#E8A317;opacity:.22;animation:fade .6s 1.2s both}}'
           f'.ahead{{fill:none;stroke:#B57A06;stroke-width:3;stroke-dasharray:8 6;'
           f'animation:fade .6s 1.1s both}}</style><polygon class="band" points="{band}"/>'
           f'<polyline class="stroke" pathLength="1" points="{past}"/>'
           f'<polyline class="ahead" points="{ahead}"/></svg>')
    data = b64encode(svg.encode()).decode()
    return (f'<div class="line"><img src="data:image/svg+xml;base64,{data}" '
            f'alt="Past sales and a forecast for the next {len(future)} months">'
            f'<div class="axis"><span>{escape(history[0][0])}</span>'
            f'<span>{escape(future[-1][0])}</span></div></div>')
