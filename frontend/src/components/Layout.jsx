import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  ArrowDownLeft,
  ArrowLeftRight,
  BookOpen,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  ReceiptText,
  Scale,
  Send,
  Users,
  Wallet,
} from "lucide-react";
import { useAuth } from "../auth";
import { Avatar } from "./ui";

const NAV_ITEMS = {
  customer: [
    { to: "/customer/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/customer/pay", label: "Send payment", icon: Send },
    { to: "/customer/transactions", label: "Transactions", icon: ReceiptText },
  ],
  merchant: [
    { to: "/merchant/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/merchant/payments", label: "Incoming payments", icon: ArrowDownLeft },
    { to: "/merchant/settlements", label: "Settlements", icon: ArrowLeftRight },
  ],
  admin: [
    { to: "/admin/dashboard", label: "Overview", icon: LayoutDashboard },
    { to: "/admin/transactions", label: "Transactions", icon: ReceiptText },
    { to: "/admin/settlements", label: "Settlements", icon: ArrowLeftRight },
    { to: "/admin/ledger", label: "Ledger", icon: BookOpen },
    { to: "/admin/reconciliation", label: "Reconciliation", icon: ListChecks },
    { to: "/admin/users", label: "Customers & merchants", icon: Users },
  ],
};

const PORTAL_NAMES = {
  customer: "Customer",
  merchant: "Merchant",
  admin: "Operations",
};

export default function Layout() {
  const { user, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const location = useLocation();
  const handle = user.customer?.mobile || user.merchant?.code || user.username;

  return (
    <div className={`shell theme-${user.role}`}>
      <aside className={`sidebar ${menuOpen ? "open" : ""}`}>
        <div className="brand">
          <span className="logo">
            <Wallet size={18} />
          </span>
          <div>
            <div className="brand-name">WalletSim</div>
            <div className="brand-portal">{PORTAL_NAMES[user.role]} portal</div>
          </div>
        </div>

        <nav onClick={() => setMenuOpen(false)}>
          {NAV_ITEMS[user.role].map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to}>
              <Icon size={18} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="sim-note">
            <Scale size={14} />
            Simulation only. No real money moves.
          </div>
          <div className="me">
            <Avatar name={user.name} size={36} />
            <div className="me-text">
              <strong>{user.name}</strong>
              <span>{handle}</span>
            </div>
            <button className="icon-btn" onClick={logout} title="Log out" aria-label="Log out">
              <LogOut size={18} />
            </button>
          </div>
        </div>
      </aside>

      {menuOpen && <div className="scrim" onClick={() => setMenuOpen(false)} />}

      <div className="main">
        <div className="mobile-bar">
          <button className="icon-btn" aria-label="Open menu" onClick={() => setMenuOpen(true)}>
            <Menu size={20} />
          </button>
          <span className="brand-name">WalletSim</span>
          <Avatar name={user.name} size={30} />
        </div>
        <main className="content" key={location.pathname}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
