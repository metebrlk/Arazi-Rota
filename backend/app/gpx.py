"""Rotayı GPX dosyasına çevirme (GPS cihazları ve telefon uygulamaları için)."""
import gpxpy.gpx

from .routing import Route


def route_to_gpx(route: Route, name: str = "Arazi rotası") -> str:
    gpx = gpxpy.gpx.GPX()
    gpx.creator = "Arazi Rota"
    n = len(route.waypoint_index)
    for i, idx in enumerate(route.waypoint_index):
        lon, lat = route.coordinates[idx]
        label = "Başlangıç" if i == 0 else "Bitiş" if i == n - 1 else f"Ara nokta {i}"
        gpx.waypoints.append(gpxpy.gpx.GPXWaypoint(lat, lon, elevation=route.elevations[idx], name=label))
    track = gpxpy.gpx.GPXTrack(name=name)
    segment = gpxpy.gpx.GPXTrackSegment()
    for (lon, lat), ele in zip(route.coordinates, route.elevations):
        segment.points.append(gpxpy.gpx.GPXTrackPoint(lat, lon, elevation=ele))
    track.segments.append(segment)
    gpx.tracks.append(track)
    return gpx.to_xml()
