import { Link, NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  AlertTriangle,
  History,
  ShieldCheck,
  ReceiptText,
  Upload,
  ChartNoAxesColumn,
  ClipboardList,
  Users,
  Settings,
} from "lucide-react";
import OrganizationSwitcher from "./OrganizationSwitcher.jsx";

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
  { name: "Reports", path: "/app/reports", icon: ChartNoAxesColumn },
  { name: "Audit", path: "/app/audit", icon: ClipboardList },
  { name: "Team", path: "/app/team", icon: Users },
  { name: "Settings", path: "/app/settings", icon: Settings },
];

function Sidebar({ isOpen = false, onClose, account }) {
  const { demo, role } = account;
  const verifiedRoutes = ["/app/transactions", "/app/imports", "/app/reports", "/app/audit", "/app/team", "/app/settings"];
  const mayAudit = ["owner", "admin", "auditor"].includes(role);
  const mayManage = ["owner", "admin"].includes(role);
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
      {account.organization_id && <div className="ml-organization-nav">
        <strong>{account.organization_name}</strong>
        <OrganizationSwitcher key={account.organization_id} account={account} />
      </div>}

      <nav className="navigation" id="workspace-navigation" aria-label="Workspace navigation">
        <p className="nav-label">OPERATIONS</p>

        {navigation.filter(item => (!demo || !verifiedRoutes.includes(item.path)) &&
          (mayAudit || item.path !== "/app/audit") && (mayManage || item.path !== "/app/team")).map((item) => {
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
