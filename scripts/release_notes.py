"""Check the built feed and print the release notes in Markdown."""
import csv
import io
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = "https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas"


def main(directory):
    notices = json.loads((directory / "validation/report.json").read_text())["notices"]
    count = lambda level: sum(n.get("totalNotices", 0) for n in notices if n.get("severity") == level)
    if count("ERROR"):
        raise SystemExit("Validator errors; refusing release")
    with zipfile.ZipFile(directory / "gtfs-barranquilla-urbanas.zip") as z:
        rows = lambda name: list(csv.DictReader(io.StringIO(z.read(name + ".txt").decode())))
        routes, stops, info, bands = rows("routes"), rows("stops"), rows("feed_info")[0], rows("frequencies")
        agencies = {a["agency_id"]: a["agency_name"] for a in rows("agency")}
    with (ROOT / "data/stops.csv").open(encoding="utf-8", newline="") as f:
        source = Counter(r["source"] for r in csv.DictReader(f))
    day = lambda d: f"{d[:4]}-{d[4:6]}-{d[6:]}"

    def cell(rid):
        b = [f for f in bands if f["trip_id"] == f"{rid}-weekday"]
        every = " / ".join(f"{s / 60:g}" for s in sorted({int(f["headway_secs"]) for f in b}))
        return f"{min(f['start_time'] for f in b)[:5]}-{max(f['end_time'] for f in b)[:5]} | {every}"

    table = "\n".join(f"| {r['route_short_name']} | {r['route_long_name']} | {agencies[r['agency_id']]} | {cell(r['route_id'])} |" for r in routes)
    print(f"""GTFS feed for the city buses (TPC) of Barranquilla, Soledad, Malambo, Galapa and Puerto Colombia. Unofficial: made by ColombiaTransit, not by the Área Metropolitana de Barranquilla (AMB). The buses of Transmetro are in [another feed](https://github.com/ColombiaTransit/gtfs-barranquilla/releases/latest).

**Lines, headways and most stops come from the AMB. The hours are partly from 2020. All passing times are estimates.**

**Download:** {REPO}/releases/latest/download/gtfs-barranquilla-urbanas.zip

Valid from {day(info['feed_start_date'])} to {day(info['feed_end_date'])}. {len(routes)} routes, {len(agencies)} companies, {len(stops)} stops. MobilityData validator: errors 0, warnings {count('WARNING')}.

## From published sources

- **Lines:** the [route maps of the AMB](https://www.ambq.gov.co/transporte/transporte-publico-colectivo/). They were the same on 23 December 2026 as in November.
- **Stops:** {source['siu']} stops with coordinates from SIU, the information system of the AMB. Another {source['transmetro']} are stops of Transmetro feeder buses in the same street and direction.
- **Headways:** the resolutions of the AMB for each route.
- **First departures, and some last departures:** posters of the AMB of July 2020.

## Assumptions

- **Last departure at 21:00** for the routes where the poster of 2020 says 18:00 or gives no usable time. No newer list of hours was found. The other routes keep the time of 2020, which can be too early: 40 routes end before 20:00. Examples are A1 to A4 and B18 (16:00), B1 (15:00) and D13 (15:30).
- **Peak:** 07:00-09:00 and 17:00-20:00 on weekdays. The resolutions do not say which hours are peak.
- **Weekends and public holidays:** the hours of a weekday with the off-peak headway. No source gives a separate service.
- **Other stops:** {source['estimated']} stops are placed near street crossings where no known stop was found.
- **Stops of SIU on other routes:** SIU gives the stops of 33 routes. The other routes use the same stops where they follow the same street in the same direction.
- **Travel time:** 15 km/h. This is the middle value that follows from the number of buses and the headway in the resolutions.
- **Turning point:** every route is one loop. The bus shows another destination from the point that is furthest away.

## Known limits

- **PT4 and PT5:** the trial with the new streets was approved until 21 December 2026. No decision about an extension was found. Both routes are still on the page of the AMB.
- **PT2 B** follows the stops of the SIU route *Calle 30 - Prado - Los Manantiales*. The AMB has no map for it, and the link with variant B is an assumption.
- **PT2, PT3, PT4 and PT5:** the resolutions give a headway for variant A and one for variant B. Only PT2 has both variants in this feed, so buses can come more often than shown.
- **A4 and D8:** the maps of the AMB have loose pieces. They were joined with the street list of the resolution (A4) or the ends of the pieces (D8).
- **C5** has the code 4135 on the page of the AMB and 4136 in the resolution.
- **SIU has one more route**, *Villa San Pablo*, that could not be linked to an AMB code. It is not included.
- **Fares** are not included.

## Routes

With two headways, the short one is for the peak on weekdays. At weekends only the long one is used.

| Route | Name | Company | Weekday | Every (min) |
|---|---|---|---|---|
{table}

Corrections are welcome as an [issue]({REPO}/issues), in Spanish or English. [PROVENANCE.md]({REPO}/blob/main/data/PROVENANCE.md) describes how the data was made.

Stop names contain data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

> **En español:** feed no oficial. Los recorridos, las frecuencias y la mayoría de los paraderos son del AMB. Parte de los horarios viene de afiches de 2020 y puede haber cambiado. La última salida de las 21:00, las horas pico y el servicio de fines de semana son suposiciones. Las horas de paso son aproximadas.""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
