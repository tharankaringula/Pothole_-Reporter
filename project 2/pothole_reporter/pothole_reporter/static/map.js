const map = L.map('map').setView([17.9689, 79.5941], 13);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19, attribution: '&copy; OpenStreetMap contributors'
}).addTo(map);

const colors = {'Reported': '#c62828', 'In progress': '#e68a00', 'Fixed': '#2e7d32'};
fetch('/api/reports').then(r => r.json()).then(list => list.forEach(r => {
  const box = document.createElement('div');   // textContent keeps user text safe
  box.textContent = `${r.status}, reported ${r.count} time(s). ${r.description || ''}`;
  L.circleMarker([r.lat, r.lng], {radius: 9, color: colors[r.status], fillOpacity: .8})
    .bindPopup(box).addTo(map);
}));

let pin;
function pick(latlng) {
  pin ? pin.setLatLng(latlng) : pin = L.marker(latlng).addTo(map);
  document.getElementById('lat').value = latlng.lat;
  document.getElementById('lng').value = latlng.lng;
  document.getElementById('picked').textContent =
    `Picked: ${latlng.lat.toFixed(5)}, ${latlng.lng.toFixed(5)}`;
}
map.on('click', e => pick(e.latlng.wrap()));
map.on('locationfound', e => pick(e.latlng));
map.on('locationerror', () => alert('Location unavailable. Click the map instead.'));
document.getElementById('locate').onclick = () => map.locate({setView: true, maxZoom: 17});
