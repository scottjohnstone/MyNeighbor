import googlemaps
import pandas as pd
import folium
import time
from itertools import combinations
from collections import defaultdict
from folium import Element

API_KEY = '*** YOUR API KEY HERE ***'  # 🔐 Replace with your Google Maps API key
zip_codes = [
    "28025", "28031", "28036", "28134", "28173",
    "28202", "28203", "28205", "28209", "28212",
    "28215", "28227", "28269", "28278"
]

# Build distance matrix
gmaps = googlemaps.Client(key=API_KEY)
matrix = pd.DataFrame(index=zip_codes, columns=zip_codes)
zip_coords = {}

for origin in zip_codes:
    for destination in zip_codes:
        if origin == destination:
            matrix.loc[origin, destination] = 0
        else:
            try:
                print(f"Fetching distance {origin} -> {destination}")
                response = gmaps.distance_matrix(
                    origins=[origin],
                    destinations=[destination],
                    mode="driving",
                    departure_time="now",
                    traffic_model="best_guess"
                )
                duration = response['rows'][0]['elements'][0]['duration']['value']  # in seconds
                minutes = round(duration / 60, 1)
                matrix.loc[origin, destination] = minutes

                if origin not in zip_coords:
                    loc = gmaps.geocode(origin + ", NC")[0]['geometry']['location']
                    zip_coords[origin] = (loc['lat'], loc['lng'])
                if destination not in zip_coords:
                    loc = gmaps.geocode(destination + ", NC")[0]['geometry']['location']
                    zip_coords[destination] = (loc['lat'], loc['lng'])

                time.sleep(.25)
            except Exception as e:
                print(f"Error {origin}->{destination}: {e}")
                matrix.loc[origin, destination] = None

# Save matrix
matrix.to_csv("zip_travel_time_matrix.csv")

# Set grouping time thresholds
groupings = {
    "≤10 min": set(),
    "11–20 min": set(),
    "21–30 min": set(),
    ">30 min": set()
}

for z1, z2 in combinations(zip_codes, 2):
    try:
        t = min(float(matrix.loc[z1, z2]), float(matrix.loc[z2, z1]))
        if t <= 10:
            groupings["≤10 min"].update([z1, z2])
        elif t <= 20:
            groupings["11–20 min"].update([z1, z2])
        elif t <= 30:
            groupings["21–30 min"].update([z1, z2])
        else:
            groupings[">30 min"].update([z1, z2])
    except:
        continue

# Set colors for each group 
colors = {
    "≤10 min": "green",
    "11–20 min": "orange",
    "21–30 min": "red",
    ">30 min": "gray"
}

# Center map
avg_lat = sum(lat for lat, _ in zip_coords.values()) / len(zip_coords)
avg_lon = sum(lon for _, lon in zip_coords.values()) / len(zip_coords)
m = folium.Map(
    location=[avg_lat, avg_lon],
    zoom_start=10,
    min_zoom=8,
    max_zoom=14,
    scrollWheelZoom=True
)

# Draw connections
for group, zips in groupings.items():
    zip_list = list(zips)
    for i in range(len(zip_list)):
        for j in range(i + 1, len(zip_list)):
            z1, z2 = zip_list[i], zip_list[j]
            try:
                t = min(float(matrix.loc[z1, z2]), float(matrix.loc[z2, z1]))
                if group == "≤10 min" and t <= 10 or \
                   group == "11–20 min" and 10 < t <= 20 or \
                   group == "21–30 min" and 20 < t <= 30 or \
                   group == ">30 min" and t > 30:
                    folium.PolyLine(
                        [zip_coords[z1], zip_coords[z2]],
                        color=colors[group],
                        weight=2,
                        opacity=0.5
                    ).add_to(m)
            except:
                continue

# Add ZIP markers
for zip_code, (lat, lon) in zip_coords.items():
    zip_group = next((grp for grp, zips in groupings.items() if zip_code in zips), "Unclustered")
    folium.CircleMarker(
        location=(lat, lon),
        radius=8,
        color=colors.get(zip_group, "black"),
        fill=True,
        fill_opacity=0.8,
        tooltip=f"{zip_code} ({zip_group})"
    ).add_to(m)

# Build legend
groupings = {
    "≤10 min": defaultdict(set),
    "11–20 min": defaultdict(set),
    "21–30 min": defaultdict(set),
    ">30 min": defaultdict(set)
}

for z1, z2 in combinations(zip_codes, 2):
    try:
        t = min(float(matrix.loc[z1, z2]), float(matrix.loc[z2, z1]))
        if t <= 10:
            groupings["≤10 min"][z1].add(z2)
            groupings["≤10 min"][z2].add(z1)
        elif t <= 20:
            groupings["11–20 min"][z1].add(z2)
            groupings["11–20 min"][z2].add(z1)
        elif t <= 30:
            groupings["21–30 min"][z1].add(z2)
            groupings["21–30 min"][z2].add(z1)
        else:
            groupings[">30 min"][z1].add(z2)
            groupings[">30 min"][z2].add(z1)
    except:
        continue

html_note = "<b>ZIP Code Commute Groups:</b><br><br>"
for label, mapping in groupings.items():
    html_note += f"<b>{label}</b><br>"
    if mapping:
        for origin, destinations in sorted(mapping.items()):
            dest_list = ", ".join(sorted(destinations))
            html_note += f"{origin} → &#123;{dest_list}&#125;<br>"
    else:
        html_note += "(none)<br>"
    html_note += "<br>"



legend = folium.Marker(
    location=[avg_lat + 0.35, avg_lon - 0.80],
    icon=folium.DivIcon(html=f"""
        <div style="
            background:white;
            padding:10px;
            border:1px solid #ccc;
            border-radius:8px;
            font-size:12px;
            width:auto;
            max-width:800px;
            min-width:400px;
            word-wrap:break-word;
            box-shadow: 0px 2px 6px rgba(0,0,0,0.2);
        ">
            {html_note}
        </div>""")
)

m.add_child(legend)


zoom_tuning_script = Element("""
<script>
    setTimeout(function () {
        if (typeof map !== 'undefined') {
            map.options.zoomSnap = 0.25;
            map.options.zoomDelta = 0.25;
        }
    }, 500);
</script>
""")

m.get_root().html.add_child(zoom_tuning_script)

# === SAVE MAP ===
m.save("zip_code_commute_clusters_map.html")
print("✅ Map saved as 'zip_code_commute_clusters_map.html'")
