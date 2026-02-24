import { useEffect, useState } from "react";
import { useAuth } from "../context/AuthContext";
import { apiRequest } from "../lib/api";

export default function DispatchPage() {
  const { token } = useAuth();
  const [lat, setLat] = useState("28.6139");
  const [lng, setLng] = useState("77.2090");
  const [deliveryId, setDeliveryId] = useState("demo-delivery-001");
  const [available, setAvailable] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [selectedVehicle, setSelectedVehicle] = useState("");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (token) loadAssignments();
  }, [token]);

  const findVehicles = async () => {
    setMessage("");
    try {
      const d = await apiRequest(
        "/api/v1/dispatch/find-available-vehicles",
        {
          method: "POST",
          body: JSON.stringify({
            delivery_location: { lat: Number(lat), lng: Number(lng) },
          }),
        },
        token
      );
      const items = d.available_vehicles || [];
      setAvailable(items);
      if (items.length) setSelectedVehicle(items[0].vehicle_id);
    } catch (e) {
      setMessage(e.message || "Unable to find vehicles");
    }
  };

  const assignVehicle = async () => {
    if (!selectedVehicle) return;
    setMessage("");
    try {
      const d = await apiRequest(
        "/api/v1/dispatch/assign-vehicle",
        {
          method: "POST",
          body: JSON.stringify({
            vehicle_id: selectedVehicle,
            delivery_id: deliveryId,
            delivery_location: { lat: Number(lat), lng: Number(lng) },
          }),
        },
        token
      );
      setMessage(d.message || "Vehicle assigned");
      loadAssignments();
    } catch (e) {
      setMessage(e.message || "Assignment failed");
    }
  };

  const loadAssignments = async () => {
    setMessage("");
    try {
      const d = await apiRequest("/api/v1/dispatch/assignments", {}, token);
      setAssignments(d.items || []);
    } catch (e) {
      setMessage(e.message || "Unable to load assignments");
    }
  };

  return (
    <div className="stack">
      <div className="panel">
        <div className="panel-head">
          <h3>Dispatch</h3>
          <button className="btn btn-secondary" onClick={loadAssignments}>
            Refresh Assignments
          </button>
        </div>
        <div className="form-grid">
          <label>
            Latitude
            <input value={lat} onChange={(e) => setLat(e.target.value)} />
          </label>
          <label>
            Longitude
            <input value={lng} onChange={(e) => setLng(e.target.value)} />
          </label>
          <label>
            Delivery ID
            <input value={deliveryId} onChange={(e) => setDeliveryId(e.target.value)} />
          </label>
        </div>
        <div className="row-actions">
          <button className="btn btn-primary" onClick={findVehicles}>
            Find Available Vehicles
          </button>
          <button className="btn btn-secondary" onClick={assignVehicle} disabled={!selectedVehicle}>
            Assign Selected Vehicle
          </button>
        </div>
        {message ? <div className="muted">{message}</div> : null}
      </div>

      <div className="panel">
        <h3>Available Vehicles</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Pick</th>
              <th>Vehicle ID</th>
              <th>Registration</th>
              <th>Status</th>
              <th>Distance</th>
            </tr>
          </thead>
          <tbody>
            {available.map((v, idx) => (
              <tr key={v.vehicle_id || idx}>
                <td>
                  <input
                    type="radio"
                    name="selected_vehicle"
                    checked={selectedVehicle === v.vehicle_id}
                    onChange={() => setSelectedVehicle(v.vehicle_id)}
                  />
                </td>
                <td>{v.vehicle_id || "-"}</td>
                <td>{v.registration_number || "-"}</td>
                <td>{v.status || "-"}</td>
                <td>{v.distance_km ?? "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <h3>Active Assignments</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Vehicle</th>
              <th>Delivery</th>
              <th>Driver</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {assignments.map((a, idx) => (
              <tr key={a.assignment_id || idx}>
                <td>{a.registration_number || a.vehicle_id || "-"}</td>
                <td>{a.delivery_id || "-"}</td>
                <td>{a.driver_name || "-"}</td>
                <td>{a.status || "-"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
