"""Rotayı GPX dosyasına çevirme (GPS cihazları ve telefon uygulamaları için)."""
import gpxpy.gpx

from .routing import Route


def route_to_gpx(route: Route, name: str = "Arazi rotası") -> str:
    gpx = gpxpy.gpx.GPX()
    track = gpxpy.gpx.GPXTrack(name=name)
    segment = gpxpy.gpx.GPXTrackSegment()
    for (lon, lat), ele in zip(route.coordinates, route.elevations):
        segment.points.append(gpxpy.gpx.GPXTrackPoint(lat, lon, elevation=round(ele, 1)))
    track.segments.append(segment)
    gpx.tracks.append(track)
    return gpx.to_xml()
