# -*- coding: utf-8 -*-
"""
Генерирует схемы проектной работы «Мобильный мир» в двух представлениях:
  - .drawio (рабочий файл для сдачи)
  - .png    (превью для просмотра)
Обе формы строятся из одной раскладки, поэтому всегда совпадают.

Имена сервисов взяты из docker-compose уроков:
  pymongo-api, mongos_router, configSrv, shard1/shard2 (репликация: shardN-1..3),
  redis, API Gateway, Consul.

Модель данных схемы:
  node:  (id, label, kind, x, y, w, h)
  group: (id, label, x, y, w, h)            # пунктирный контейнер, может быть концом стрелки
  edge:  (src_id, dst_id, kind[, label])    # src/dst — id узла ИЛИ группы
"""
import os
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SCALE = 2  # рендер PNG в 2x для чёткости

# ---- палитра узлов: (fill, stroke) в HEX ----
STYLE = {
    "app":     ("#DAE8FC", "#6C8EBF"),
    "router":  ("#FFE6CC", "#D79B00"),
    "config":  ("#F5F5F5", "#666666"),
    "shard":   ("#D5E8D4", "#82B366"),
    "redis":   ("#F8CECC", "#B85450"),
    "gateway": ("#FFF2CC", "#D6B656"),
    "consul":  ("#E1D5E7", "#9673A6"),
    "user":    ("#F0F0F0", "#666666"),
    "cdn":     ("#B0E3E6", "#0E8088"),
}
GROUP_STROKE = "#9673A6"

# ---- стили рёбер для PNG: kind -> (color, default_label, dashed) ----
EDGE_PNG = {
    "net":       ("#333333", None,           False),
    "repl":      ("#9673A6", "replication",  True),
    "cache":     ("#B85450", "cache",        False),
    "register":  ("#2E7D32", "регистрация",  True),
    "discovery": ("#1565C0", "discovery",    True),
    "balance":   ("#6C8EBF", None,           False),
    "gossip":    ("#999999", None,           True),
    "origin":    ("#0E8088", None,           False),
}


def hx(c):
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def font(size, bold=False):
    name = "arialbd.ttf" if bold else "arial.ttf"
    try:
        return ImageFont.truetype(os.path.join(r"C:\Windows\Fonts", name), size)
    except Exception:
        return ImageFont.load_default()


# =========================================================
#  РАСКЛАДКИ СХЕМ
# =========================================================
def scheme_sharding():
    nodes = [
        ("app",    "pymongo-api",   "app",    40,  205, 140, 60),
        ("router", "mongos_router", "router", 270, 205, 150, 60),
        ("cfg",    "configSrv",     "config", 560,  60, 140, 74),
        ("sh1",    "shard1",        "shard",  560, 195, 140, 74),
        ("sh2",    "shard2",        "shard",  560, 330, 140, 74),
    ]
    groups = []
    edges = [
        ("app", "router", "net"),
        ("router", "cfg", "net"),
        ("router", "sh1", "net"),
        ("router", "sh2", "net"),
    ]
    return nodes, groups, edges, "Схема 1. Шардирование MongoDB (2 шарда)"


def scheme_replication():
    nodes = [
        ("app",    "pymongo-api",          "app",    40,  300, 140, 60),
        ("router", "mongos_router",        "router", 270, 300, 150, 60),
        ("cfg",    "configSrv",            "config", 560,  60, 140, 74),
        ("s1_1", "shard1-1\n(PRIMARY)",    "shard",  600, 195, 130, 60),
        ("s1_2", "shard1-2\n(SECONDARY)",  "shard",  520, 300, 130, 60),
        ("s1_3", "shard1-3\n(SECONDARY)",  "shard",  680, 300, 130, 60),
        ("s2_1", "shard2-1\n(PRIMARY)",    "shard",  600, 430, 130, 60),
        ("s2_2", "shard2-2\n(SECONDARY)",  "shard",  520, 535, 130, 60),
        ("s2_3", "shard2-3\n(SECONDARY)",  "shard",  680, 535, 130, 60),
    ]
    groups = [
        ("g_s1", "Replica Set shard1", 500, 175, 330, 200),
        ("g_s2", "Replica Set shard2", 500, 410, 330, 200),
    ]
    edges = [
        ("app", "router", "net"),
        ("router", "cfg", "net"),
        ("router", "s1_1", "net"),
        ("router", "s2_1", "net"),
        ("s1_1", "s1_2", "repl"),
        ("s1_1", "s1_3", "repl"),
        ("s2_1", "s2_2", "repl"),
        ("s2_1", "s2_3", "repl"),
    ]
    return nodes, groups, edges, "Схема 2. Шардирование + репликация (по 3 реплики на шард)"


def scheme_caching():
    nodes, groups, edges, _ = scheme_replication()
    nodes = nodes + [("redis", "redis", "redis", 40, 430, 140, 64)]
    edges = edges + [("app", "redis", "cache")]
    return nodes, groups, edges, "Схема 3. Шардирование + репликация + кэширование (Redis)"


def scheme_discovery():
    nodes = [
        ("gw", "API Gateway", "gateway", 30, 300, 120, 80),
        # Инстансы приложения
        ("app-1", "pymongo-api-1", "app", 235, 140, 130, 48),
        ("app-2", "pymongo-api-2", "app", 235, 212, 130, 48),
        ("app-3", "pymongo-api-3", "app", 235, 284, 130, 48),
        # Consul cluster
        ("consul-1", "consul-1", "consul", 235, 425, 130, 48),
        ("consul-2", "consul-2", "consul", 235, 497, 130, 48),
        ("consul-3", "consul-3", "consul", 235, 569, 130, 48),
        # Кэш и кластер MongoDB (как в схеме 3)
        ("redis",  "redis",         "redis",  470, 120, 120, 64),
        ("mongos", "mongos_router", "router", 470, 280, 140, 60),
        ("cfg",    "configSrv",     "config", 630,  40, 120, 70),
        ("s1_1", "shard1-1\n(PRIMARY)", "shard", 770, 168, 120, 52),
        ("s1_2", "shard1-2", "shard", 675, 258, 120, 50),
        ("s1_3", "shard1-3", "shard", 855, 258, 120, 50),
        ("s2_1", "shard2-1\n(PRIMARY)", "shard", 770, 388, 120, 52),
        ("s2_2", "shard2-2", "shard", 675, 478, 120, 50),
        ("s2_3", "shard2-3", "shard", 855, 478, 120, 50),
    ]
    groups = [
        ("app_grp",    "Инстансы приложения",         210, 110, 180, 235),
        ("consul_grp", "Consul (Service Discovery)",  210, 395, 180, 235),
        ("g_s1",       "Replica Set shard1",          660, 150, 330, 180),
        ("g_s2",       "Replica Set shard2",          660, 370, 330, 180),
    ]
    edges = [
        # API Gateway балансирует трафик по инстансам приложения
        ("gw", "app-1", "balance"),
        ("gw", "app-2", "balance"),
        ("gw", "app-3", "balance"),
        # Service Discovery: инстансы регистрируются в Consul, Gateway берёт из него список
        ("app_grp", "consul_grp", "register", "регистрация"),
        ("gw", "consul_grp", "discovery", "discovery"),
        ("consul-1", "consul-2", "gossip"),
        ("consul-2", "consul-3", "gossip"),
        # Приложение -> кэш и БД
        ("app_grp", "redis", "cache"),
        ("app_grp", "mongos", "net", "запросы"),
        # Кластер MongoDB
        ("mongos", "cfg", "net"),
        ("mongos", "s1_1", "net"),
        ("mongos", "s2_1", "net"),
        ("s1_1", "s1_2", "repl"),
        ("s1_1", "s1_3", "repl"),
        ("s2_1", "s2_2", "repl"),
        ("s2_1", "s2_3", "repl"),
    ]
    title = "Схема 4. Горизонтальное масштабирование: API Gateway + Consul (Service Discovery)"
    return nodes, groups, edges, title


def scheme_cdn():
    # копия схемы 4, сдвинутая вправо, чтобы слева добавить пользователей и CDN
    nodes, groups, edges, _ = scheme_discovery()
    dx = 400
    nodes = [(i, l, k, x + dx, y, w, h) for (i, l, k, x, y, w, h) in nodes]
    groups = [(i, l, gx + dx, gy, gw, gh) for (i, l, gx, gy, gw, gh) in groups]

    users = [
        ("user1", "Пользователи\nрегион 1", "user", 25, 150, 150, 64),
        ("user2", "Пользователи\nрегион 2", "user", 25, 300, 150, 64),
        ("user3", "Пользователи\nрегион 3", "user", 25, 450, 150, 64),
    ]
    cdns = [
        ("cdn1", "CDN\nрегион 1", "cdn", 215, 150, 150, 64),
        ("cdn2", "CDN\nрегион 2", "cdn", 215, 300, 150, 64),
        ("cdn3", "CDN\nрегион 3", "cdn", 215, 450, 150, 64),
    ]
    nodes = users + cdns + nodes

    new_edges = [
        # пользователи каждого региона ходят в ближайший CDN
        ("user1", "cdn1", "net"),
        ("user2", "cdn2", "net"),
        ("user3", "cdn3", "net"),
        # CDN тянет статический контент из origin (API Gateway -> приложение)
        ("cdn1", "gw", "origin"),
        ("cdn2", "gw", "origin"),
        ("cdn3", "gw", "origin", "статический контент (origin)"),
    ]
    edges = new_edges + edges
    title = "Схема 5 (итоговая). + CDN для статического контента по регионам"
    return nodes, groups, edges, title


# =========================================================
#  PNG-рендер
# =========================================================
def rect_of(n):
    return n[3], n[4], n[5], n[6]


def center(n):
    x, y, w, h = rect_of(n)
    return (x + w / 2, y + h / 2)


def border_point(n, toward):
    cx, cy = center(n)
    _x, _y, w, h = rect_of(n)
    dx, dy = toward[0] - cx, toward[1] - cy
    if dx == 0 and dy == 0:
        return cx, cy
    tx = (w / 2) / abs(dx) if dx else 1e9
    ty = (h / 2) / abs(dy) if dy else 1e9
    t = min(tx, ty)
    return cx + dx * t, cy + dy * t


def dashed_line(d, p0, p1, color, width, dash=10, gap=7):
    x0, y0 = p0
    x1, y1 = p1
    dx, dy = x1 - x0, y1 - y0
    dist = (dx * dx + dy * dy) ** 0.5
    if dist == 0:
        return
    ux, uy = dx / dist, dy / dist
    pos = 0.0
    while pos < dist:
        a = (x0 + ux * pos, y0 + uy * pos)
        b = (x0 + ux * min(pos + dash, dist), y0 + uy * min(pos + dash, dist))
        d.line([a, b], fill=color, width=width)
        pos += dash + gap


def arrow_head(d, tip, frm, color, size=12):
    import math
    ang = math.atan2(tip[1] - frm[1], tip[0] - frm[0])
    a1 = ang + math.radians(150)
    a2 = ang - math.radians(150)
    p1 = (tip[0] + size * math.cos(a1), tip[1] + size * math.sin(a1))
    p2 = (tip[0] + size * math.cos(a2), tip[1] + size * math.sin(a2))
    d.polygon([tip, p1, p2], fill=color)


def draw_cylinder(d, x, y, w, h, fill, stroke):
    eh = max(10, int(h * 0.22))
    d.rectangle([x, y + eh / 2, x + w, y + h - eh / 2], fill=fill, outline=None)
    d.arc([x, y + h - eh, x + w, y + h], start=0, end=180, fill=stroke, width=2)
    d.line([x, y + eh / 2, x, y + h - eh / 2], fill=stroke, width=2)
    d.line([x + w, y + eh / 2, x + w, y + h - eh / 2], fill=stroke, width=2)
    d.ellipse([x, y, x + w, y + eh], fill=fill, outline=stroke, width=2)


def text_center(d, box, text, fnt, color=(0, 0, 0)):
    x, y, w, h = box
    lines = text.split("\n")
    asc = d.textbbox((0, 0), "Ag", font=fnt)
    lh = (asc[3] - asc[1]) + 4
    total = lh * len(lines)
    cy = y + (h - total) / 2
    for ln in lines:
        bb = d.textbbox((0, 0), ln, font=fnt)
        tw = bb[2] - bb[0]
        d.text((x + (w - tw) / 2, cy), ln, font=fnt, fill=color)
        cy += lh


def render_png(nodes, groups, edges, title, out):
    s = SCALE
    yoff = 34  # сдвиг схемы вниз под заголовок

    xs = [x + w for (_i, _l, _k, x, y, w, h) in nodes] + [gx + gw for (_i, _l, gx, gy, gw, gh) in groups]
    ys = [y + h for (_i, _l, _k, x, y, w, h) in nodes] + [gy + gh for (_i, _l, gx, gy, gw, gh) in groups]
    maxx = max(xs) + 40
    maxy = max(ys) + yoff + 30
    W, H = int(maxx * s), int(maxy * s)
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)

    f_node = font(15 * s)
    f_small = font(12 * s)
    f_grp = font(14 * s, bold=True)
    f_title = font(16 * s, bold=True)
    f_edge = font(11 * s)

    def S(v):
        return v * s

    def Sp(p):
        return (p[0] * s, p[1] * s)

    d.text((S(40), S(8)), title, font=f_title, fill=(20, 20, 20))

    # единый словарь боксов (узлы + группы) для концов стрелок; y уже со сдвигом
    box = {}
    for (nid, lbl, kind, x, y, w, h) in nodes:
        box[nid] = (nid, lbl, kind, x, y + yoff, w, h)
    for (gid, lbl, gx, gy, gw, gh) in groups:
        box[gid] = (gid, lbl, "group", gx, gy + yoff, gw, gh)

    # группы (пунктир + заголовок)
    for (gid, lbl, gx, gy, gw, gh) in groups:
        gy2 = gy + yoff
        col = hx(GROUP_STROKE)
        dashed_line(d, Sp((gx, gy2)), Sp((gx + gw, gy2)), col, s, 14 * s, 8 * s)
        dashed_line(d, Sp((gx + gw, gy2)), Sp((gx + gw, gy2 + gh)), col, s, 14 * s, 8 * s)
        dashed_line(d, Sp((gx + gw, gy2 + gh)), Sp((gx, gy2 + gh)), col, s, 14 * s, 8 * s)
        dashed_line(d, Sp((gx, gy2 + gh)), Sp((gx, gy2)), col, s, 14 * s, 8 * s)
        d.text((S(gx + 8), S(gy2 + 6)), lbl, font=f_grp, fill=col)

    # рёбра
    for e in edges:
        sid, did, kind = e[0], e[1], e[2]
        lbl_override = e[3] if len(e) > 3 else None
        na, nb = box[sid], box[did]
        ca, cb = center(na), center(nb)
        p0 = border_point(na, cb)
        p1 = border_point(nb, ca)
        color_hex, deflabel, dashed = EDGE_PNG[kind]
        col = hx(color_hex)
        if dashed:
            dashed_line(d, Sp(p0), Sp(p1), col, max(2, s), 12 * s, 7 * s)
        else:
            d.line([Sp(p0), Sp(p1)], fill=col, width=max(2, s))
        arrow_head(d, Sp(p1), Sp(p0), col, 13 * s)
        lab = lbl_override if lbl_override is not None else deflabel
        if lab:
            mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
            bb = d.textbbox((0, 0), lab, font=f_edge)
            tw, th = bb[2] - bb[0], bb[3] - bb[1]
            d.rectangle([S(mx) - 3, S(my) - 2, S(mx) + tw + 3, S(my) + th + 4], fill=(255, 255, 255))
            d.text((S(mx), S(my)), lab, font=f_edge, fill=col)

    # узлы
    for (nid, lbl, kind, x, y, w, h) in nodes:
        y = y + yoff
        fill, stroke = STYLE[kind]
        if kind in ("app", "user"):
            d.rounded_rectangle([S(x), S(y), S(x + w), S(y + h)], radius=12 * s,
                                fill=hx(fill), outline=hx(stroke), width=max(2, s))
            text_center(d, (S(x), S(y), S(w), S(h)), lbl, f_node if "\n" not in lbl else f_small)
        elif kind in ("router", "gateway", "consul", "cdn"):
            d.rectangle([S(x), S(y), S(x + w), S(y + h)], fill=hx(fill), outline=hx(stroke), width=max(2, s))
            text_center(d, (S(x), S(y), S(w), S(h)), lbl, f_node if "\n" not in lbl else f_small)
        else:  # cylinders: config / shard / redis
            draw_cylinder(d, S(x), S(y), S(w), S(h), hx(fill), hx(stroke))
            eh = max(10, int(S(h) * 0.22))
            text_center(d, (S(x), S(y) + eh, S(w), S(h) - eh), lbl,
                        f_node if "\n" not in lbl else f_small)

    img.save(out)
    return out


# =========================================================
#  DRAWIO-рендер
# =========================================================
def esc(t):
    return (t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
             .replace('"', "&quot;").replace("\n", "&#10;"))


DRAWIO_STYLE = {
    "app":     "rounded=1;whiteSpace=wrap;html=1;fillColor=#DAE8FC;strokeColor=#6C8EBF;",
    "router":  "rounded=0;whiteSpace=wrap;html=1;fillColor=#FFE6CC;strokeColor=#D79B00;",
    "config":  "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#F5F5F5;strokeColor=#666666;",
    "shard":   "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#D5E8D4;strokeColor=#82B366;",
    "redis":   "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#F8CECC;strokeColor=#B85450;",
    "gateway": "rounded=0;whiteSpace=wrap;html=1;fillColor=#FFF2CC;strokeColor=#D6B656;",
    "consul":  "rounded=0;whiteSpace=wrap;html=1;fillColor=#E1D5E7;strokeColor=#9673A6;",
    "user":    "rounded=1;whiteSpace=wrap;html=1;fillColor=#F0F0F0;strokeColor=#666666;",
    "cdn":     "rounded=0;whiteSpace=wrap;html=1;fillColor=#B0E3E6;strokeColor=#0E8088;",
}

_EDGE_BASE = "edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;endArrow=classic;"
EDGE_DRAWIO = {
    "net":       (_EDGE_BASE, ""),
    "repl":      (_EDGE_BASE + "dashed=1;strokeColor=#9673A6;fontColor=#9673A6;", "replication"),
    "cache":     (_EDGE_BASE + "strokeColor=#B85450;fontColor=#B85450;", "cache"),
    "register":  (_EDGE_BASE + "dashed=1;strokeColor=#2E7D32;fontColor=#2E7D32;", "регистрация"),
    "discovery": (_EDGE_BASE + "dashed=1;strokeColor=#1565C0;fontColor=#1565C0;", "discovery"),
    "balance":   (_EDGE_BASE + "strokeColor=#6C8EBF;fontColor=#6C8EBF;", ""),
    "gossip":    (_EDGE_BASE + "dashed=1;strokeColor=#999999;fontColor=#999999;", ""),
    "origin":    (_EDGE_BASE + "strokeColor=#0E8088;fontColor=#0E8088;", ""),
}


def render_drawio(nodes, groups, edges, title, page_name, out):
    cells = ['<mxCell id="0" />', '<mxCell id="1" parent="0" />']
    cells.append(
        '<mxCell id="title" value="%s" style="text;html=1;fontSize=16;fontStyle=1;'
        'align=left;verticalAlign=middle;" vertex="1" parent="1">'
        '<mxGeometry x="40" y="16" width="1100" height="30" as="geometry" /></mxCell>' % esc(title)
    )
    YOFF = 50
    for (gid, lbl, gx, gy, gw, gh) in groups:
        cells.append(
            '<mxCell id="%s" value="%s" style="rounded=0;whiteSpace=wrap;html=1;dashed=1;'
            'dashPattern=8 8;fillColor=none;strokeColor=%s;verticalAlign=top;fontStyle=1;'
            'fontColor=%s;" vertex="1" parent="1">'
            '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
            % (gid, esc(lbl), GROUP_STROKE, GROUP_STROKE, gx, gy + YOFF, gw, gh)
        )
    for (nid, lbl, kind, x, y, w, h) in nodes:
        cells.append(
            '<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1">'
            '<mxGeometry x="%d" y="%d" width="%d" height="%d" as="geometry" /></mxCell>'
            % (nid, esc(lbl), DRAWIO_STYLE[kind], x, y + YOFF, w, h)
        )
    for i, e in enumerate(edges):
        sid, did, kind = e[0], e[1], e[2]
        lbl_override = e[3] if len(e) > 3 else None
        est, deflabel = EDGE_DRAWIO[kind]
        val = lbl_override if lbl_override is not None else deflabel
        cells.append(
            '<mxCell id="e%d" value="%s" style="%s" edge="1" parent="1" source="%s" target="%s">'
            '<mxGeometry relative="1" as="geometry" /></mxCell>'
            % (i, esc(val), est, sid, did)
        )

    body = "\n        ".join(cells)
    xml = (
        '<mxfile host="app.diagrams.net" type="device">\n'
        '  <diagram name="%s" id="diag-%s">\n'
        '    <mxGraphModel dx="1100" dy="760" grid="1" gridSize="10" guides="1" tooltips="1" '
        'connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1169" pageHeight="827" math="0" shadow="0">\n'
        '      <root>\n        %s\n      </root>\n'
        '    </mxGraphModel>\n  </diagram>\n</mxfile>\n'
        % (esc(page_name), page_name.replace(" ", ""), body)
    )
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(xml)
    return out


def build(prefix, page_name, scheme_fn):
    nodes, groups, edges, title = scheme_fn()
    dpath = os.path.join(HERE, prefix + ".drawio")
    ppath = os.path.join(HERE, prefix + ".png")
    render_drawio(nodes, groups, edges, title, page_name, dpath)
    render_png(nodes, groups, edges, title, ppath)
    print("written:", os.path.basename(dpath), "+", os.path.basename(ppath))


if __name__ == "__main__":
    build("schema_1_sharding",    "1. Шардирование",             scheme_sharding)
    build("schema_2_replication", "2. Шардирование+Репликация",  scheme_replication)
    build("schema_3_caching",     "3. +Кэширование (Redis)",     scheme_caching)
    build("schema_4_discovery",   "4. API Gateway + Consul",     scheme_discovery)
    build("schema_5_cdn",         "5. + CDN (итоговая)",          scheme_cdn)
    print("done")
