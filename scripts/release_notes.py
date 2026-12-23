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
        on = lambda d: [f for f in bands if f["trip_id"] == f"{rid}-{d}"]
        hours = lambda b: f"{min(f['start_time'] for f in b)[:5]}-{max(f['end_time'] for f in b)[:5]}"
        every = " / ".join(f"{s / 60:g}" for s in sorted({int(f["headway_secs"]) for f in on("weekday")}))
        return f"{hours(on('weekday'))} | {hours(on('sunday'))} | {every}"

    table = "\n".join(f"| {r['route_short_name']} | {r['route_long_name']} | {agencies[r['agency_id']]} | {cell(r['route_id'])} |" for r in routes)
    print(f"""GTFS feed for the city buses (TPC) of Barranquilla, Soledad, Malambo, Galapa and Puerto Colombia. Unofficial: made by ColombiaTransit, not by the Área Metropolitana de Barranquilla (AMB). The buses of Transmetro are in [another feed](https://github.com/ColombiaTransit/gtfs-barranquilla/releases/latest).

**Lines, headways and most stops come from the AMB. The hours are partly estimated. All passing times are estimates.**

**Download:** {REPO}/releases/latest/download/gtfs-barranquilla-urbanas.zip

Valid from {day(info['feed_start_date'])} to {day(info['feed_end_date'])}. {len(routes)} routes, {len(agencies)} companies, {len(stops)} stops. MobilityData validator: errors 0, warnings {count('WARNING')}.

## From published sources

- **Lines:** the [route maps of the AMB](https://www.ambq.gov.co/transporte/transporte-publico-colectivo/). They were the same on 23 December 2026 as in November.
- **Stops:** {source['siu']} stops with coordinates from SIU, the information system of the AMB. Another {source['transmetro']} are stops of Transmetro feeder buses in the same street and direction.
- **Headways:** the resolutions of the AMB for each route.
- **Hours of Coolitoral:** the [timetable of the company](https://coolitoral.com/pages/rutas.html), with other hours on Saturdays, Sundays and public holidays. It covers A1 to A4, B1, B2A, B3, B17, C19 and PT1 to PT5. The page has no date.
- **Hours of C11:** a post of Sobusa, the company. It does not mention Saturdays.
- **First departures of the other routes:** posters of the AMB of July 2020.

## Assumptions

- **Last departure of the other routes:** 21:00 where the poster of 2020 says 18:00 or gives no usable time, and 20:00 where it gives another time before 20:00. The posters are from the time of the curfews. In 2022 the companies told the AMB that the last buses leave [between 20:00 and 22:00](https://elheraldo.co/barranquilla/transporte-publico-una-rueda-suelta-para-los-estudiantes-885633).
- **Peak:** 07:00-09:00 and 17:00-20:00 on weekdays. The resolutions do not say which hours are peak.
- **Saturdays, Sundays and public holidays:** the off-peak headway. Routes without their own source have the weekday hours on Saturdays. On Sundays and public holidays they start 30 minutes later and end 90 minutes earlier, which is about the usual difference at Coolitoral.
- **PT1 has two variants:** one by Juan Mina and one from Vía 40 to Villas de San Pablo. The second has no code of the AMB, but both SIU and Coolitoral show it. The headway of PT1 is divided over the two, so each comes half as often. The timetable gives 8:30 AM and 6:50 AM as its last departures. These were read as PM.
- **Other stops:** {source['estimated']} stops are placed near street crossings where no known stop was found.
- **Stops of SIU on other routes:** SIU gives the stops of 33 routes and of the second variant of PT1. The other routes use the same stops where they follow the same street in the same direction.
- **Travel time:** 15 km/h. This is the middle value that follows from the number of buses and the headway in the resolutions.
- **Turning point:** every route is one loop. The bus shows another destination from the point that is furthest away.

## Known limits

- **PT4 and PT5:** the trial with the new streets was approved until 21 December 2026. No decision about an extension was found. Both routes are still on the page of the AMB.
- **PT2 B** follows the stops of the SIU route *Calle 30 - Prado - Los Manantiales*. The AMB has no map for it, and the link with variant B is an assumption.
- **PT2, PT3, PT4 and PT5:** the resolutions give a headway for variant A and one for variant B. Only PT2 has both variants in this feed, so buses can come more often than shown.
- **A4 and D8:** the maps of the AMB have loose pieces. They were joined with the street list of the resolution (A4) or the ends of the pieces (D8).
- **C5** has the code 4135 on the page of the AMB and 4136 in the resolution.
- **Terms of use:** the source of the lines, headways and most stops is the Área Metropolitana de Barranquilla (AMB). Its [terms](https://www.ambq.gov.co/condiciones-de-uso/) allow non-commercial use with credit to the source. Commercial use needs written permission from the AMB. The terms do not mention SIU, where the stops come from.
- **Fares** are not included.

## Routes

With two headways, the short one is for the peak on weekdays. At weekends only the long one is used. PT1 is shown for the variant by Juan Mina.

| Route | Name | Company | Weekday | Sunday | Every (min) |
|---|---|---|---|---|---|
{table}

Corrections are welcome as an [issue]({REPO}/issues), in Spanish or English. [PROVENANCE.md]({REPO}/blob/main/data/PROVENANCE.md) describes how the data was made.

Stop names contain data © OpenStreetMap contributors, available under the [ODbL](https://www.openstreetmap.org/copyright).

> **En español:** feed no oficial. Los recorridos, las frecuencias y la mayoría de los paraderos son del AMB. Los horarios de Coolitoral vienen de la empresa. En las demás rutas, la última salida y el servicio de fines de semana son suposiciones, y las horas pico lo son en todas. Las horas de paso son aproximadas.""")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
