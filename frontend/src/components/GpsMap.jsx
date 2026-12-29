import { useEffect, useRef } from "react";
import L from "leaflet";
import { formatCoords, formatPercent, formatTimestamp } from "../lib/format";

const DEFAULT_CENTER = [28.6129332, 77.2294928]; // New Delhi fallback center before GPS lock

export default function GpsMap({
  coords,
  detections = [],
  height = "360px",
  allowPinClick = false,
  onPinSelect,
  focusCoords = null,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const userLayerRef = useRef(null);
  const detLayerRef = useRef(null);
  const hasCenteredRef = useRef(false);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const initialCenter = coords
      ? [coords.latitude, coords.longitude]
      : DEFAULT_CENTER;

    const map = L.map(containerRef.current, {
      center: initialCenter,
      zoom: coords ? 15 : 5,
      zoomControl: true,
    });

    L.tileLayer(
      "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png",
      {
        attribution: "&copy; OpenStreetMap &copy; CARTO",
        subdomains: "abcd",
        maxZoom: 20,
      }
    ).addTo(map);

    userLayerRef.current = L.layerGroup().addTo(map);
    detLayerRef.current = L.layerGroup().addTo(map);
    mapRef.current = map;

    setTimeout(() => map.invalidateSize(), 120);

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const handler = (e) => {
      if (allowPinClick && onPinSelect) {
        onPinSelect(e.latlng.lat, e.latlng.lng);
      }
    };
    map.on("click", handler);
    return () => map.off("click", handler);
  }, [allowPinClick, onPinSelect]);

  // Update live user GPS marker & accuracy circle
  useEffect(() => {
    const map = mapRef.current;
    const layer = userLayerRef.current;
    if (!map || !layer) return;

    layer.clearLayers();
    if (!coords) return;

    const latlng = [coords.latitude, coords.longitude];

    if (coords.accuracy) {
      L.circle(latlng, {
        radius: Math.min(Math.max(coords.accuracy, 5), 1500),
        color: coords.source === "manual_override" ? "#f59e0b" : "#22d3ee",
        weight: 1.5,
        fillColor: coords.source === "manual_override" ? "#f59e0b" : "#06b6d4",
        fillOpacity: 0.14,
      }).addTo(layer);
    }

    const color = coords.source === "manual_override" ? "#fbbf24" : "#22d3ee";
    const icon = L.divIcon({
      className: "custom-user-marker",
      html: `<div style="width:16px;height:16px;border-radius:9999px;background:${color};border:3px solid #040814;box-shadow:0 0 18px ${color};"></div>`,
      iconSize: [16, 16],
      iconAnchor: [8, 8],
    });

    L.marker(latlng, { icon })
      .bindPopup(
        `<div style="min-width:170px;">
          <div style="font-weight:700;color:${color};margin-bottom:4px;">${
            coords.source === "manual_override" ? "Manual Pin Location" : "Live Device GPS"
          }</div>
          <div style="font-family:monospace;font-size:11px;color:#cbd5e1;">${formatCoords(
            coords.latitude,
            coords.longitude
          )}</div>
          <div style="font-size:11px;color:#94a3b8;margin-top:4px;">Accuracy: ±${Math.round(
            coords.accuracy || 0
          )} m</div>
        </div>`
      )
      .addTo(layer);

    if (!hasCenteredRef.current) {
      hasCenteredRef.current = true;
      map.setView(latlng, 16, { animate: true });
    }
  }, [coords]);

  // Focus explicit coordinates (e.g. clicking a history row)
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !focusCoords) return;
    map.setView([focusCoords.latitude, focusCoords.longitude], 17, {
      animate: true,
    });
  }, [focusCoords]);

  // Plot detected pothole markers
  useEffect(() => {
    const layer = detLayerRef.current;
    if (!layer) return;
    layer.clearLayers();

    detections.forEach((det) => {
      if (det.latitude === null || det.latitude === undefined) return;
      if (det.longitude === null || det.longitude === undefined) return;

      const color =
        det.status === "submitted"
          ? "#10b981"
          : det.status === "pending_approval"
          ? "#f59e0b"
          : det.status === "error"
          ? "#f43f5e"
          : "#38bdf8";

      const icon = L.divIcon({
        className: "pothole-marker",
        html: `<div style="width:12px;height:12px;border-radius:9999px;background:${color};border:2px solid #040814;box-shadow:0 0 12px ${color};"></div>`,
        iconSize: [12, 12],
        iconAnchor: [6, 6],
      });

      const imgHtml = det.annotated_image_url
        ? `<img src="${det.annotated_image_url}" style="width:100%;height:90px;object-fit:cover;border-radius:6px;margin-bottom:6px;border:1px solid rgba(56,189,248,0.2);" />`
        : "";

      L.marker([det.latitude, det.longitude], { icon })
        .bindPopup(
          `<div style="width:200px;">
            ${imgHtml}
            <div style="font-weight:700;color:#e2e8f0;font-size:12px;">${
              det.pothole_count
            } pothole(s) detected</div>
            <div style="font-family:monospace;font-size:11px;color:#38bdf8;margin-top:2px;">Confidence: ${formatPercent(
              det.max_confidence
            )}</div>
            <div style="font-family:monospace;font-size:10px;color:#94a3b8;margin-top:2px;">${formatCoords(
              det.latitude,
              det.longitude,
              5
            )}</div>
            <div style="font-size:10px;color:#64748b;margin-top:2px;">${formatTimestamp(
              det.timestamp
            )}</div>
          </div>`
        )
        .addTo(layer);
    });
  }, [detections]);

  return (
    <div
      ref={containerRef}
      style={{ height }}
      className="w-full overflow-hidden rounded-xl border border-cyan-500/15"
    />
  );
}
