
"""Live GPS page: browser GPS and interactive pydeck map of pothole locations."""

import pandas as pd
import pydeck as pdk
import streamlit as st

from streamlit_geolocation import streamlit_geolocation

from ui.api_client import (
    format_coords,
    format_timestamp,
    get_detections,
    status_label,
)

st.caption(
    "Get your current GPS location and inspect all geotagged pothole detections."
)

# Get actual GPS location from the browser
with st.card(
    "Current GPS position",
    icon=":material/my_location:",
    caption="Allow browser location access to detect your current position",
):
    location = streamlit_geolocation()

    if isinstance(location, dict) and location.get("latitude") is not None:
        st.session_state.gps_lat = float(location["latitude"])
        st.session_state.gps_lng = float(location["longitude"])
        st.session_state.gps_accuracy = float(location["accuracy"] or 10.0)

        st.success("Your current location was detected!")

        st.write(
            f"**Latitude:** {st.session_state.gps_lat:.6f}"
        )
        st.write(
            f"**Longitude:** {st.session_state.gps_lng:.6f}"
        )
        st.write(
            f"**Accuracy:** ±{st.session_state.gps_accuracy:.1f} metres"
        )

    else:
        st.info(
            "Click the Get Location button above and allow your browser "
            "to access your location."
        )

# Fetch saved detections for map markers
detections, err = get_detections()

if err:
    st.error(err, title="Could not load detections")

points = [
    {
        "lat": float(d["latitude"]),
        "lon": float(d["longitude"]),
        "label": f"{d.get('pothole_count', 0)} pothole(s) · {d.get('max_confidence', 0) * 100:.1f}%",
        "status": status_label(d.get("status")),
        "time": format_timestamp(d.get("timestamp")),
        "color": (
            [16, 185, 129, 220]
            if d.get("status") == "submitted"
            else [245, 158, 11, 220]
            if d.get("status") == "pending_approval"
            else [56, 189, 248, 220]
        ),
    }
    for d in detections
    if d.get("latitude") is not None and d.get("longitude") is not None
]

# Create active GPS marker only after location is available
user_pin = []

if st.session_state.get("gps_lat") is not None:
    user_pin = [
        {
            "lat": float(st.session_state.gps_lat),
            "lon": float(st.session_state.gps_lng),
            "label": "Current GPS position",
            "status": f"Accuracy ±{st.session_state.gps_accuracy:.0f} m",
            "time": "Current location",
            "color": [34, 211, 238, 240],
        }
    ]

layers = []

# Active GPS layer
if user_pin:
    layers.append(
        pdk.Layer(
            "ScatterplotLayer",
            data=pd.DataFrame(user_pin),
            get_position="[lon, lat]",
            get_fill_color="color",
            get_radius=120,
            radius_min_pixels=8,
            radius_max_pixels=18,
            pickable=True,
        )
    )

# Saved pothole detection layer
if points:
    layers.append(
        pdk.Layer(
            "ScatterplotLayer",
            data=pd.DataFrame(points),
            get_position="[lon, lat]",
            get_fill_color="color",
            get_radius=90,
            radius_min_pixels=7,
            radius_max_pixels=16,
            pickable=True,
        )
    )

# Display map only when at least one marker exists
if layers:
    if user_pin:
        map_lat = st.session_state.gps_lat
        map_lng = st.session_state.gps_lng
    else:
        map_lat = points[0]["lat"]
        map_lng = points[0]["lon"]

    deck = pdk.Deck(
        map_style=None,
        initial_view_state=pdk.ViewState(
            latitude=float(map_lat),
            longitude=float(map_lng),
            zoom=13,
            pitch=0,
        ),
        layers=layers,
        tooltip={
            "html": "<b>{label}</b><br/>Status: {status}<br/>{time}",
            "style": {
                "backgroundColor": "#0d1630",
                "color": "#f1f5f9",
            },
        },
    )

    with st.card(
        "Interactive pothole map",
        icon=":material/map:",
        caption=f"Showing {len(points)} geotagged detection(s) and your active GPS pin",
    ):
        st.pydeck_chart(
            deck,
            height=460,
            alt="Map plotting the active GPS pin and saved pothole detections",
        )

        legend = (
            "Cyan = active GPS · Amber = pending approval · Green = submitted."
        )

        if user_pin:
            legend += (
                f" Active coordinates: "
                f"`{format_coords(map_lat, map_lng)}`"
            )

        st.caption(legend)

else:
    st.info("Get your GPS location or save a pothole detection to display the map.")
