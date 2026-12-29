import { useCallback, useEffect, useRef, useState } from "react";

export function useGeolocation() {
  const [coords, setCoords] = useState(null);
  const [manualCoords, setManualCoords] = useState(null);
  const [error, setError] = useState(null);
  const [status, setStatus] = useState("idle"); // idle | requesting | active | denied | error
  const watchIdRef = useRef(null);

  const stopWatch = useCallback(() => {
    if (watchIdRef.current !== null && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
    }
  }, []);

  const startWatch = useCallback(() => {
    if (!navigator.geolocation) {
      setStatus("error");
      setError("Browser Geolocation API is not supported in this browser.");
      return;
    }

    stopWatch();
    setStatus("requesting");
    setError(null);

    watchIdRef.current = navigator.geolocation.watchPosition(
      (position) => {
        setCoords({
          latitude: position.coords.latitude,
          longitude: position.coords.longitude,
          accuracy: position.coords.accuracy,
          heading: position.coords.heading,
          speed: position.coords.speed,
          altitude: position.coords.altitude,
          timestamp: new Date(position.timestamp).toISOString(),
          source: "browser_gps",
        });
        setStatus("active");
        setError(null);
      },
      (err) => {
        if (err.code === err.PERMISSION_DENIED) {
          setStatus("denied");
          setError("Location permission denied. Enable GPS access or set a pin manually.");
        } else if (err.code === err.POSITION_UNAVAILABLE) {
          setStatus("error");
          setError("Location unavailable. Check device GPS / network.");
        } else {
          setStatus("error");
          setError("GPS request timed out. Retrying or use manual pin override.");
        }
      },
      {
        enableHighAccuracy: true,
        maximumAge: 3000,
        timeout: 15000,
      }
    );
  }, [stopWatch]);

  useEffect(() => {
    return () => stopWatch();
  }, [stopWatch]);

  const effectiveCoords = manualCoords || coords;

  const setManualPin = useCallback((lat, lng) => {
    if (lat === null || lng === null) {
      setManualCoords(null);
      return;
    }
    setManualCoords({
      latitude: Number(lat),
      longitude: Number(lng),
      accuracy: 5,
      heading: null,
      speed: null,
      altitude: null,
      timestamp: new Date().toISOString(),
      source: "manual_override",
    });
  }, []);

  return {
    coords: effectiveCoords,
    rawCoords: coords,
    manualCoords,
    status,
    error,
    startWatch,
    stopWatch,
    setManualPin,
  };
}
