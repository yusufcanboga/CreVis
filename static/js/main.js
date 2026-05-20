let map = null;
let geoJsonLayer = null;
let form = null;
let loading = null;
let errorMessage = null;
let submitButton = null;

document.addEventListener("DOMContentLoaded", () => {
  map = L.map("map", {
    worldCopyJump: true,
    preferCanvas: true,
  }).setView([20, 0], 2);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 18,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  const tilePane = document.querySelector(".leaflet-tile-pane");
  if (tilePane) {
    console.log("Leaflet tile pane position:", getComputedStyle(tilePane).position);
  }

  setTimeout(() => {
    map.invalidateSize();
  }, 250);

  form = document.getElementById("visibility-form");
  loading = document.getElementById("loading");
  errorMessage = document.getElementById("error-message");
  submitButton = document.getElementById("submit-button");

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    await loadVisibilityMap();
  });
});

async function loadVisibilityMap() {
  let conjunction;
  try {
    conjunction = buildIsoUtcFromInputs();
  } catch (error) {
    showError(error.message);
    return;
  }

  const payload = {
    conjunction,
    mode: document.getElementById("mode").value,
    fill: document.getElementById("fill").checked,
  };

  setLoading(true);
  clearError();

  try {
    const response = await fetch("/api/visibility-map", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(payload),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "Harita uretilemedi.");
    }
    if (payload.fill && data?.properties?.visibility_fill_polygon_added === false) {
      console.log("Visibility fill polygon skipped: unsafe dateline geometry");
    }
    renderGeoJson(data);
  } catch (error) {
    showError(error.message);
  } finally {
    setLoading(false);
  }
}

function buildIsoUtcFromInputs() {
  return buildIsoUtcString(
    document.getElementById("day").value.trim(),
    document.getElementById("month").value.trim(),
    document.getElementById("year").value.trim(),
    document.getElementById("hour").value.trim(),
    document.getElementById("minute").value.trim(),
  );
}

function buildIsoUtcString(day, month, year, hour, minute) {
  if (!day || !month || !year || !hour || !minute) {
    throw new Error("Lutfen gun, ay, yil, saat ve dakika alanlarini doldurun.");
  }
  if (!/^\d{4}$/.test(year)) {
    throw new Error("Yil 4 haneli olmalidir.");
  }

  const parsed = {
    day: Number(day),
    month: Number(month),
    year: Number(year),
    hour: Number(hour),
    minute: Number(minute),
  };

  if (!Number.isInteger(parsed.day) || parsed.day < 1 || parsed.day > 31) {
    throw new Error("Gun 1-31 arasinda olmalidir.");
  }
  if (!Number.isInteger(parsed.month) || parsed.month < 1 || parsed.month > 12) {
    throw new Error("Ay 1-12 arasinda olmalidir.");
  }
  if (!Number.isInteger(parsed.hour) || parsed.hour < 0 || parsed.hour > 23) {
    throw new Error("Saat 0-23 arasinda olmalidir.");
  }
  if (!Number.isInteger(parsed.minute) || parsed.minute < 0 || parsed.minute > 59) {
    throw new Error("Dakika 0-59 arasinda olmalidir.");
  }

  return `${year}-${pad2(parsed.month)}-${pad2(parsed.day)}T${pad2(parsed.hour)}:${pad2(parsed.minute)}:00Z`;
}

window.buildIsoUtcString = buildIsoUtcString;

function pad2(value) {
  return String(value).padStart(2, "0");
}

function renderGeoJson(collection) {
  if (geoJsonLayer) {
    geoJsonLayer.remove();
  }

  geoJsonLayer = L.geoJSON(collection, {
    filter: shouldShowFeature,
    style: styleFeature,
    pointToLayer: pointToLayer,
    onEachFeature: onEachFeature,
  }).addTo(map);

  const bounds = boundsForPrimaryWorldFeatures(collection);
  if (bounds && bounds.isValid()) {
    map.fitBounds(bounds.pad(0.18), {
      maxZoom: 4,
    });
  }
  setTimeout(() => {
    map.invalidateSize();
  }, 250);
}

function boundsForPrimaryWorldFeatures(collection) {
  const primaryFeatures = (collection.features || []).filter(
    (feature) => feature?.properties?.world_copy !== true,
  );
  if (!primaryFeatures.length) {
    return geoJsonLayer.getBounds();
  }
  const primaryLayer = L.geoJSON({
    type: "FeatureCollection",
    features: primaryFeatures,
  });
  return primaryLayer.getBounds();
}

function shouldShowFeature(feature) {
  const role = feature?.properties?.geometry_role;
  if (!role) {
    return true;
  }
  if (role.includes("diagnostic") || role.includes("debug")) {
    return role === "first_visibility_marker";
  }
  return true;
}

function styleFeature(feature) {
  const properties = feature.properties || {};
  const role = properties.geometry_role;

  if (role === "visibility_fill_polygon") {
    return {
      color: "#b42318",
      weight: 1,
      opacity: 0.1,
      fillColor: "#da502a",
      fillOpacity: 0.22,
      stroke: false,
    };
  }

  if (role === "dual_boundary_candidate") {
    return {
      color: "#b42318",
      weight: 2.4,
      opacity: 0.92,
      dashArray: properties.boundary_role === "lower_lat1" ? "7 5" : null,
    };
  }

  if (role === "tangent_head_closure_local_frame_boundary_candidate") {
    return {
      color: "#9f1f16",
      weight: 3,
      opacity: 0.96,
    };
  }

  return {
    color: "#b42318",
    weight: 2,
    opacity: 0.75,
    fillOpacity: 0.18,
  };
}

function pointToLayer(feature, latlng) {
  const role = feature?.properties?.geometry_role;
  if (role === "first_visibility_marker") {
    return L.circleMarker(latlng, {
      radius: 7,
      color: "#ffffff",
      weight: 2,
      fillColor: "#2f3a45",
      fillOpacity: 0.95,
    });
  }
  if (role === "sun_position") {
    return L.circleMarker(latlng, {
      radius: 8,
      color: "#9a5b00",
      weight: 2,
      fillColor: "#f6b73c",
      fillOpacity: 0.95,
    });
  }
  if (role === "moon_position") {
    return L.circleMarker(latlng, {
      radius: 7,
      color: "#53657a",
      weight: 2,
      fillColor: "#c9d6e5",
      fillOpacity: 0.95,
    });
  }
  return L.circleMarker(latlng, {
    radius: 4,
    color: "#9f1f16",
    weight: 1,
    fillColor: "#b42318",
    fillOpacity: 0.8,
  });
}

function onEachFeature(feature, layer) {
  const properties = feature.properties || {};
  if (properties.geometry_role === "first_visibility_marker") {
    const coordinates = feature.geometry?.coordinates || [];
    const lon = Number(coordinates[0]).toFixed(6);
    const lat = Number(coordinates[1]).toFixed(6);
    const mode = properties.web_mode_label || properties.source || "visibility";
    const time = properties.time_utc || "";
    layer.bindPopup(`
      <strong>Ilk gorunurluk noktasi</strong><br>
      ${time}<br>
      Mod: ${escapeHtml(mode)}<br>
      Lon/Lat: ${lon}, ${lat}
    `);
  }
  if (properties.geometry_role === "sun_position" || properties.geometry_role === "moon_position") {
    layer.bindPopup(`<strong>${escapeHtml(properties.label)}</strong><br>${escapeHtml(properties.time_utc || "")}`);
  }
}

function setLoading(isLoading) {
  loading.hidden = !isLoading;
  submitButton.disabled = isLoading;
}

function clearError() {
  errorMessage.textContent = "";
}

function showError(message) {
  errorMessage.textContent = message;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}
