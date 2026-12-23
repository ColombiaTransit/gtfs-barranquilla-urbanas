# Where the data comes from

Made on 23 December 2026 from:

- **Route maps of the AMB:** 93 KMZ files, in [research](../research/amb_route_maps/). A check on 23 December 2026 found no changes since 8 November.
- **SIU**, the information system of the AMB: routes with stops in order and coordinates, in [research](../research/siu/). On 23 December 2026 it had the same number of routes and stops as on 8 November.
- **Resolutions of the AMB:** headways. The table [route_service.csv](../research/route_service.csv) names the resolution per route.
- **Coolitoral:** hours from its [timetable](https://coolitoral.com/pages/rutas.html), read on 23 December 2026. The page has no date. The hours are in [company_hours.csv](../research/company_hours.csv).
- **Sobusa:** hours of C11 from a post on Facebook, read through a search engine.
- **Posters of the AMB of July 2020:** other hours, in [research](../research/dispatch_times_2020.csv).
- **Transmetro:** stops of the feeder buses, from the [feed](https://github.com/ColombiaTransit/gtfs-barranquilla) of 23 December 2026.
- **OpenStreetMap:** streets, crossings and neighbourhoods.

| File | Contents |
|---|---|
| `agencies.csv` | Companies |
| `routes.csv` | Routes, with the code of the AMB in `amb_code`. The colours show the company and were chosen for this feed |
| `stops.csv` | Stops. `source` is `siu`, `transmetro`, `terminal` (first stop of a route) or `estimated` |
| `patterns.csv` | Stop order, with the distance along the line in metres, the run time in seconds and the headsign |
| `shapes.csv` | Route lines |
| `service.csv` | Service hours and headway per day type |

## How it was made

- **Lines:** the maps of the AMB. Every route is one loop in the driving direction. In a check against the streets of OpenStreetMap, 99.3 per cent was within 15 metres of a street and 0.2 per cent went against a one-way street.
- **Repairs:** where a map used the wrong side of a dual carriageway, that part was moved to the right side. This was most in PT2 and PT5.
- **A4:** the map has six loose pieces. They were joined in the [street order of the resolution](../research/coolitoral-a4-4109-official-recorrido-geometry-review-2026-11-05.md) (in Dutch). The parts between the pieces near Calle 93 were filled in along the streets.
- **D8:** the map has 237 pieces. They were joined at their ends. The result is 48.2 km, and the resolution says 47.9 km.
- **PT2 B:** no map. The line follows the 217 stops of the SIU route *Calle 30 - Prado - Los Manantiales*.
- **PT1:** the second variant (`PT1VSP`) follows the 141 stops of the SIU route *Villa San Pablo*, along the streets of OpenStreetMap. That route starts on Vía 40. In the timetable of Coolitoral, *Villas de San Pablo* is below PT1 at the depot on Vía 40.
- **Hours:** first those of the companies. For the other routes: the first departure of the poster of 2020, and a last departure of at least 20:00. A last departure of 18:00 became 21:00. On Sundays and public holidays the service starts 30 minutes later and ends 90 minutes earlier. In the published timetables the median difference is 30 and 95 minutes.
- **Stops:** first the stops of SIU for the route itself. Then stops of SIU from other routes, and stops of Transmetro feeders, in the same street and direction. The remaining gaps got an estimated stop just before a crossing. Routes in the same street share their stops.
- **Stops of SIU that are also Transmetro stops:** 141 stops within 15 metres and in the same direction. They have the ID, name and place of Transmetro. Another 104 stops of Transmetro were used where SIU has none.
- **Routes of SIU:** the [matches of November](../research/siu/route_matches.csv), with one change. *Villa Carolina Zoológico* belongs to B11 and not to B11-B: 94 per cent of its stops are on the line of B11, and 68 per cent on that of B11-B.
- **Names of stops:** from SIU, with the same style for all, accents and spelling corrected and the marks for the direction (*NS*, *SN*, *EO*, *OE*) removed.
- **Names of routes:** from the resolutions, press releases and a study of the AMB, made shorter.
- **Travel time:** 15 km/h. The number of buses and the headway in 53 rows of the resolutions give a middle value of 14.8 km/h.
