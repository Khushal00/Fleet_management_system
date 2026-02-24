import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";

const links = [
  ["/dashboard", "Dashboard"],
  ["/vehicles", "Vehicles"],
  ["/alerts", "Alerts"],
  ["/live", "Live Monitor"],
  ["/analytics", "Analytics"],
  ["/fleets", "Fleets"],
  ["/dispatch", "Dispatch"],
  ["/geospatial", "Geospatial"],
];

export default function AppLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">Fleet Pulse</div>
        <nav>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
              {label}
            </NavLink>
          ))}
        </nav>
      </aside>

      <section className="content">
        <header className="topbar">
          <div>
            <div className="title">Fleet Management Console</div>
            <div className="subtitle">Tenant: {user?.tenant_id || "-"}</div>
          </div>
          <button
            className="btn btn-secondary"
            onClick={() => {
              logout();
              navigate("/login");
            }}
          >
            Logout
          </button>
        </header>
        <main className="page-body">
          <Outlet />
        </main>
      </section>
    </div>
  );
}
