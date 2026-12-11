import { Link, Navigate, Route, Routes } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "./auth";
import Layout from "./components/Layout";
import Login from "./pages/Login";
import CustomerDashboard from "./pages/customer/Dashboard";
import Pay from "./pages/customer/Pay";
import CustomerTransactions from "./pages/customer/Transactions";
import MerchantDashboard from "./pages/merchant/Dashboard";
import MerchantPayments from "./pages/merchant/Payments";
import MerchantSettlements from "./pages/merchant/Settlements";
import AdminDashboard from "./pages/admin/Dashboard";
import AdminTransactions from "./pages/admin/Transactions";
import AdminSettlements from "./pages/admin/Settlements";
import Ledger from "./pages/admin/Ledger";
import Reconciliation from "./pages/admin/Reconciliation";
import Users from "./pages/admin/Users";

function Protected({ role }) {
  const { user } = useAuth();
  if (!user) return <Navigate to="/login" replace />;
  if (user.role !== role) return <AccessDenied />;
  return <Layout />;
}

function AccessDenied() {
  const { user, logout } = useAuth();
  return (
    <div className="center-page">
      <div className="card denied">
        <div className="denied-icon">
          <ShieldAlert size={28} />
        </div>
        <h1>Access denied</h1>
        <p className="muted">Your account doesn't have access to this portal.</p>
        <div className="row gap">
          <Link className="btn primary" to={user.landing}>
            Go to my dashboard
          </Link>
          <button className="btn ghost" onClick={logout}>
            Log out
          </button>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const { user } = useAuth();
  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to={user.landing} replace /> : <Login />} />
      <Route path="/customer" element={<Protected role="customer" />}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<CustomerDashboard />} />
        <Route path="pay" element={<Pay />} />
        <Route path="transactions" element={<CustomerTransactions />} />
      </Route>
      <Route path="/merchant" element={<Protected role="merchant" />}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<MerchantDashboard />} />
        <Route path="payments" element={<MerchantPayments />} />
        <Route path="settlements" element={<MerchantSettlements />} />
      </Route>
      <Route path="/admin" element={<Protected role="admin" />}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<AdminDashboard />} />
        <Route path="transactions" element={<AdminTransactions />} />
        <Route path="settlements" element={<AdminSettlements />} />
        <Route path="ledger" element={<Ledger />} />
        <Route path="reconciliation" element={<Reconciliation />} />
        <Route path="users" element={<Users />} />
      </Route>
      <Route path="*" element={<Navigate to={user ? user.landing : "/login"} replace />} />
    </Routes>
  );
}
