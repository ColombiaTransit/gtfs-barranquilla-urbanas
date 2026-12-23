# GTFS Barranquilla city buses (TPC)

GTFS feed for the city buses (*transporte público colectivo*) of Barranquilla, Soledad, Malambo, Galapa and Puerto Colombia in Atlántico, Colombia: 94 routes of 23 companies.

**Download:** https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/releases/latest/download/gtfs-barranquilla-urbanas.zip

This feed is unofficial. Lines, headways and most stops come from the Área Metropolitana de Barranquilla (AMB). The hours are partly from 2020 and all passing times are estimates. The [release notes](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/releases/latest) list all routes and assumptions.

Transmetro is in [gtfs-barranquilla](https://github.com/ColombiaTransit/gtfs-barranquilla). Stops that are the same in both feeds have the same `stop_id`.

## Building and releasing

```sh
pip install 'holidays>=0.60,<1'
python scripts/build_gtfs.py
```

This writes `build/gtfs-barranquilla-urbanas.zip` from the tables in `data/`. The calendar covers three months from the build date; use `--start` for another date. [PROVENANCE.md](data/PROVENANCE.md) describes every table and how it was made.

*Build and validate GTFS* does the same with tests and the MobilityData validator. *Release GTFS* publishes the feed when the data or scripts change on `main`, and every month to extend the calendar. The download address stays the same.

*Refresh AMB sources* reads the route maps and SIU again and saves them as an artifact. Start it by hand. It does not change the feed.

## Research

- [Route maps](research/amb_route_maps/), [stops and routes of SIU](research/siu/) and [data from the resolutions](research/amb_resolutions/)
- [Headway and hours per route, with the source](research/route_service.csv)
- [Which resolution counts for each route](research/amb_resolution_chains_gtfs_consolidated_2026-11-04.md) (in Dutch)

The full research of November 2026 is in the [history](https://github.com/ColombiaTransit/gtfs-barranquilla-urbanas/tree/34b2b47). Some research files point to files that are only there.

## Next steps

- Find the current hours, above all for the routes that now end at 15:00 or 16:00.
- Find out if PT4 and PT5 keep their streets after 21 December 2026.
- Find the maps of the B variants of PT2, PT3, PT4 and PT5.
- Link the SIU route *Villa San Pablo* to an AMB code.
