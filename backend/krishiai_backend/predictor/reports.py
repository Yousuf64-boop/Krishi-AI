"""Render only stored, authenticated snapshots, without re-querying a changing provider."""

from io import BytesIO

from django.http import FileResponse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from .models import Recommendation
from .regional.models import REGIONAL_VERSIONS
from .workspace import authenticated, error

INK = "#12382e"
GREEN = "#19744e"
MUTED = "#50665f"
LIGHT = "#e9f4ee"
AMBER = "#a85018"


def render(row):
    buf = BytesIO()
    c = Canvas(buf, pagesize=A4)
    c.setTitle(f"KrishiAI | Farm report {row.pk}")
    w, h = A4
    data = row.inputs
    analysis = data.get("analysis")
    pages = 2 if analysis else 1

    def rect(x, y, width, height, color):
        c.setFillColor(HexColor(color))
        c.roundRect(x, h - y - height, width, height, 4, fill=1, stroke=0)

    def label(x, y, value, size=10, bold=False, color=INK, width=503):
        font = "Helvetica-Bold" if bold else "Helvetica"
        value = " ".join(str(value).split()).encode("cp1252", "replace").decode("cp1252")[:180]
        if stringWidth(value, font, size) > width:
            while value and stringWidth(value + "...", font, size) > width:
                value = value[:-1]
            value += "..."
        c.setFont(font, size)
        c.setFillColor(HexColor(color))
        c.drawString(x, h - y, value)

    def page(n, title):
        rect(0, 0, w, 98, INK)
        label(
            38,
            30,
            f"KRISHIAI    /    FARM REPORT   #{row.pk}     /    {row.created_at:%d %b %Y  %H:%M} UTC",
            10,
            True,
            "#b1eace",
        )
        label(38, 71, title, 22, True, "#ffffff")
        label(38, 120, f"{data['district']}, {data['state']}   /   {data['season']}", 12, True)
        rect(38, 789, 516, 1, "#d4dfd9")
        label(
            38,
            811,
            "KrishiAI 2.6    /    Historical crop patterns and field observations",
            9,
            False,
            MUTED,
        )
        label(513, 811, f"{n} / {pages}", 9, True)

    page(1, "Regional crop comparison")
    f = data["features"]
    for i, (name, value) in enumerate(
        [
            ("Rainfall", f"{f['rainfall_mm']:g} mm"),
            ("Temperature", f"{f['temp_mean_c']:g} °C"),
            ("Humidity", f"{f['humidity_pct']:g}%"),
            ("Soil pH", f"{f['soil_ph_h2o_0_30cm']:g}"),
        ]
    ):
        x = 38 + i * 131
        rect(x, 140, 121, 58, LIGHT)
        label(x + 10, 159, name, 9, False, MUTED)
        label(x + 10, 183, value, 14, True)
    label(38, 229, "Which crop led by planted area under similar conditions?", 13, True)
    for i, record in enumerate([None] + row.results[:5]):
        y = 259 + 26 * i
        if i % 2 == 0:
            rect(38, y - 16, 516, 23, LIGHT)
        values = (
            ["Crop", "Forest", "KNN", "Soft vote", "Years leading"]
            if record is None
            else [
                record["name"],
                f"{record['forest']:.2f}%",
                f"{record['knn']:.2f}%",
                f"{record['confidence']:.2f}%",
                f"{record['years_leading']} of {record['years_observed']}",
            ]
        )
        for x, v in zip([47, 214, 295, 370, 460], values):
            label(x, y, v, 10, i == 0 or x == 370, width=155 if x == 47 else 89)
    prior = data.get("last_leader")
    context = (f"Previous area leader: {prior['crop']} ({prior['year']})"
               if prior else "Selected district excluded from training")
    label(38, 414, f"{data['train_count']:,} training rows   /   {context}", 10, False, MUTED)
    label(
        38,
        430,
        f"{data.get('trees',80)} trees   /   KNN with {data.get('neighbours',17)} neighbours   /   2 parts forest to 1 part KNN",
        10,
        False,
        MUTED,
    )
    top = row.results[0]
    if decision := data.get("bandit"):
        label(38, 445, f"Experimental RL (LinUCB) chose {decision['crop']}   /   "
              f"Soft vote rank {decision['original_rank']} of {decision['candidates']}", 10, True, GREEN)
    label(38, 468, "Why the soft vote ranked " + top["name"] + " first", 14, True)
    explanation = top["shap"]
    label(
        38,
        485,
        f"Permutation SHAP   /   Reference {explanation['base']:.2f}%   /   Final score {top['confidence']:.2f}%",
        10,
    )
    effects = sorted(explanation["effects"].items(), key=lambda t: -abs(t[1]))[:6]
    maximum = max(0.1, max(abs(v) for _, v in effects))
    for i, (k, v) in enumerate(effects):
        y = 512 + i * 23
        length = abs(v) / maximum * 115
        label(38, y, k)
        rect(325, y - 12, 1, 16, MUTED)
        if length > 0.1:
            rect(325 if v > 0 else 325 - length, y - 9, length, 8, GREEN if v > 0 else AMBER)
        label(472, y, f"{v:+.2f} pp", 10, True, GREEN if v > 0 else AMBER)
    label(
        38,
        658,
        "Six largest effects in percentage points. Estimated contributions describe the model, not causation.",
        9,
        False,
        MUTED,
    )
    rect(38, 680, 516, 88, LIGHT)
    label(50, 702, "How to read this report", 11, True)
    label(
        50,
        722,
        "Scores describe historical area leadership. They cannot predict yield or confirm farm suitability.",
        10,
    )
    label(
        50,
        740,
        "Regional data: India District Crop Dataset, 1997–2014 subset (CC BY 4.0), priyanshupriyank04.",
        9,
    )
    label(
        50,
        755,
        "Sources: Government of India, ISRIC SoilGrids and NASA POWER. See REGIONAL-DATA.md.",
        9,
    )
    if analysis:
        c.showPage()
        page(2, "Field observations")
        a = analysis
        point = a["point"]
        field = (
            f"Saved field #{point['farm']} ({point['area']:g} acres)"
            if point["farm"]
            else "District reference point"
        )
        label(38, 145, f"{field}   /   {point['lat']:.5f}, {point['lon']:.5f}", 11)
        label(
            38,
            165,
            "The field point and chosen regional scenario are independent. Live data do not change the ranking.",
            9,
            False,
            MUTED,
        )
        wth = a.get("weather")
        soil = a.get("soil")
        missing = a.get("unavailable", {})
        rect(38, 184, 516, 97, LIGHT)
        label(50, 205, "OpenWeather", 11, True)
        label(
            50,
            222,
            (
                f"{wth['temp']:g} °C   /   Humidity {wth['humidity']:g}%   /   Next forecast rain chance {wth['rain']}%   /   {wth['observed']}"
                if wth
                else missing.get("weather", "Unavailable")
            ),
            9,
        )
        label(50, 248, "SoilGrids · modelled surface pH (0–5 cm)", 11, True)
        label(50, 266, str(soil["ph"]) if soil else missing.get("soil", "Unavailable"), 10)
        label(38, 312, "Sentinel-2   /   NDVI history", 14, True)
        series = a.get("satellite", {}).get("series", [])
        if series:
            for i, s in enumerate(series):
                y = 341 + i * 22
                label(40, y, s["timestamp"][:10])
                rect(155, y - 9, 250, 9, LIGHT)
                rect(155, y - 9, max(1, 125 * (1 + s["ndvi"])), 9, GREEN)
                label(420, y, f"{s['ndvi']:.3f}  /  {s['valid_percent']}% valid", 9)
            label(
                38,
                478,
                "Scale -1 to +1. One usable acquisition per sampled week. Gaps omitted. Modified Copernicus Sentinel data.",
                9,
                False,
                MUTED,
            )
        else:
            label(38, 343, missing.get("satellite", "Unavailable"), 10, False, MUTED)
        label(38, 511, "State market sample   /   data.gov.in", 13, True)
        prices = a.get("market", [])
        if prices:
            for i, r in enumerate(prices[:4]):
                y = 538 + i * 21
                label(38, y, r["crop"], 10, True, width=135)
                label(185, y, r["market"], width=125)
                label(320, y, r["date"], width=88)
                label(416, y, f"INR {r['price']:,.2f} / q", width=130)
        else:
            label(38, 538, missing.get("market", "Unavailable"), color=MUTED)
        label(38, 630, "Selected leaf screen", 13, True)
        scan = a.get("scan")
        label(
            38,
            654,
            (
                f"{scan['date']}   /   {scan['crop']}   /   {scan['condition'] or 'Inconclusive'}"
                if scan
                else "No scan attached."
            ),
        )
        rect(38, 690, 516, 73, LIGHT)
        label(50, 712, "Check field conditions before acting", 11, True)
        label(
            50,
            733,
            "NDVI measures greenness. Leaf screening cannot establish a diagnosis. Check source dates and",
            10,
        )
        label(
            50,
            748,
            "confirm any treatment decision with an agricultural extension professional.",
            10,
        )
    c.save()
    buf.seek(0)
    return buf


@require_GET
@authenticated
@never_cache
def report(request, pk):
    row = Recommendation.objects.filter(
        pk=pk, owner=request.user, model_version__in=REGIONAL_VERSIONS
    ).first()
    if not row or not row.results or "shap" not in row.results[0]:
        return error("No report available. Run a new regional analysis.", 404)
    return FileResponse(
        render(row),
        as_attachment=True,
        filename=f"KrishiAI-farm-{pk}.pdf",
        content_type="application/pdf",
    )
