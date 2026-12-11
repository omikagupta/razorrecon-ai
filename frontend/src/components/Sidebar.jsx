import { Link, NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  AlertTriangle,
  History,
  ShieldCheck,
  ReceiptText,
  Upload,
} from "lucide-react";

const navigation = [
  {
    name: "Dashboard",
    path: "/app",
    icon: LayoutDashboard,
  },
  {
    name: "Transactions",
    path: "/app/transactions",
    icon: ReceiptText,
  },
  {
    name: "Imports",
    path: "/app/imports",
    icon: Upload,
  },
  {
    name: "Exceptions",
    path: "/app/exceptions",
    icon: AlertTriangle,
  },
  {
    name: "Reconciliation Runs",
    path: "/app/runs",
    icon: History,
  },
];

function Sidebar({ isOpen = false, onClose, demo }) {
  return (
    <aside className={`sidebar ${isOpen ? "open" : ""}`}>
      <div className="brand">
        <div className="brand-icon">
          <ShieldCheck size={21} strokeWidth={2.2} />
        </div>

        <div>
          <h2>Maritime Ledger</h2>
          <span>Financial workspace</span>
        </div>
      </div>

      <nav className="navigation" id="workspace-navigation" aria-label="Workspace navigation">
        <p className="nav-label">OPERATIONS</p>

        {navigation.filter(item => !demo || !["/app/transactions", "/app/imports"].includes(item.path)).map((item) => {
          const Icon = item.icon;

          return (
            <NavLink
              key={item.path}
              to={item.path}
              end={item.path === "/app"}
              onClick={onClose}
              className={({ isActive }) =>
                `nav-item ${isActive ? "active" : ""}`
              }
            >
              <Icon size={18} strokeWidth={2} />
              <span>{item.name}</span>
            </NavLink>
          );
        })}
      </nav>

      <div className="sidebar-footer">
        <Link to="/" className="nav-item">Maritime Ledger home</Link>
      </div>
    </aside>
  );
}

export default Sidebar;
