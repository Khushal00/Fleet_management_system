import { Navigate, Route, Routes } from "react-router-dom";
import AppLayout from "./components/AppLayout";
import ProtectedRoute from "./components/ProtectedRoute";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import VehiclesPage from "./pages/VehiclesPage";
import AlertsPage from "./pages/AlertsPage";
import LiveMonitorPage from "./pages/LiveMonitorPage";
import AnalyticsPage from "./pages/AnalyticsPage";
import FleetsPage from "./pages/FleetsPage";
import DispatchPage from "./pages/DispatchPage";
import GeospatialPage from "./pages/GeospatialPage";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />

      <Route
        path="/"
        element={
          <ProtectedRoute>
            <AppLayout />
          </ProtectedRoute>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="vehicles" element={<VehiclesPage />} />
        <Route path="alerts" element={<AlertsPage />} />
        <Route path="live" element={<LiveMonitorPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="fleets" element={<FleetsPage />} />
        <Route path="dispatch" element={<DispatchPage />} />
        <Route path="geospatial" element={<GeospatialPage />} />
      </Route>

      <Route path="*" element={<Navigate to="/dashboard" replace />} />
    </Routes>
  );
}
