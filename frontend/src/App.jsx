import { lazy, Suspense, useEffect } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import MarketingLayout from "./components/MarketingLayout.jsx";
import Home from "./pages/Home.jsx";
import { Loading } from "./components/ui.jsx";

const Workspace = lazy(() => import("./components/Layout.jsx"));
const Dashboard = lazy(() => import("./pages/Dashboard.jsx"));
const Exceptions = lazy(() => import("./pages/Exceptions.jsx"));
const ExceptionDetails = lazy(() => import("./pages/ExceptionDetails.jsx"));
const Runs = lazy(() => import("./pages/Runs.jsx"));
const RunDetails = lazy(() => import("./pages/RunDetails.jsx"));
const Account = lazy(() => import("./pages/Account.jsx"));
const workspacePage = name => lazy(() => import("./pages/FinancialWorkspace.jsx").then(module => ({ default: module[name] })));
const Transactions = workspacePage("Transactions");
const TransactionDetail = workspacePage("TransactionDetail");
const Imports = workspacePage("Imports");
const ImportDetail = workspacePage("ImportDetail");
const NewImport = workspacePage("NewImport");
const Reports = lazy(() => import("./pages/Reports.jsx"));
const Audit = lazy(() => import("./pages/Audit.jsx"));
const Team = lazy(() => import("./pages/Team.jsx"));
const Settings = lazy(() => import("./pages/OrganizationSettings.jsx"));
const AcceptInvitation = lazy(() => import("./pages/AcceptInvitation.jsx"));
const publicPage = name => lazy(() => import("./pages/PublicPages.jsx").then(module => ({ default: module[name] })));
const publicRoutes = [["platform", "Platform"], ["solutions", "Solutions"], ["how-it-works", "HowItWorks"],
  ["security", "Security"], ["docs", "Docs"], ["about", "About"], ["contact", "Contact"]]
  .map(([path, name]) => ({ path, Page: publicPage(name) }));
const NotFound = publicPage("NotFound");
const accountRoutes = [["login", "login"], ["register", "register"], ["forgot-password", "forgot-password"],
  ["verify-email", "verify-email"], ["reset-password", "reset-password"], ["account", "session"]];

function LegacyWorkspaceRoute() {
  const { pathname, search, hash } = useLocation();
  return <Navigate replace to={{ pathname: "/app" + pathname, search, hash }} />;
}

function PagePosition() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    const active = document.activeElement;
    if (active instanceof HTMLElement && active.closest("nav")) active.blur();
    if (!hash) window.scrollTo(0, 0);
    const labels = { "/app": "Workspace", "/docs": "Documentation", "/how-it-works": "How it works" };
    const name = labels[pathname] ?? pathname.split("/")[1];
    document.title = pathname === "/" ? "Maritime Ledger | Financial reconciliation"
      : name.charAt(0).toUpperCase() + name.slice(1) + " | Maritime Ledger";
  }, [pathname, hash]);
  return null;
}

export function AppRoutes() {
  return <Suspense fallback={<Loading label="Loading page…" />}>
    <PagePosition />
    <Routes>
      <Route element={<MarketingLayout />}>
        <Route index element={<Home />} />
        {publicRoutes.map(({ path, Page }) => <Route key={path} path={path} element={<Page />} />)}
        <Route path="*" element={<NotFound />} />
      </Route>
      {accountRoutes.map(([path, action]) => <Route key={path} path={path} element={<Account key={action} action={action} />} />)}
      <Route path="/accept-invitation" element={<AcceptInvitation />} />
      <Route path="/app" element={<Workspace />}>
        <Route index element={<Dashboard />} />
        <Route path="exceptions" element={<Exceptions />} />
        <Route path="exceptions/:exceptionId" element={<ExceptionDetails />} />
        <Route path="runs" element={<Runs />} />
        <Route path="runs/:runId" element={<RunDetails />} />
        <Route path="transactions" element={<Transactions />} />
        <Route path="transactions/:transactionId" element={<TransactionDetail />} />
        <Route path="imports" element={<Imports />} />
        <Route path="imports/new" element={<NewImport />} />
        <Route path="imports/:importId" element={<ImportDetail />} />
        <Route path="reports" element={<Reports />} />
        <Route path="audit" element={<Audit />} />
        <Route path="team" element={<Team />} />
        <Route path="settings" element={<Settings />} />
      </Route>
      <Route path="/exceptions/*" element={<LegacyWorkspaceRoute />} />
      <Route path="/runs/*" element={<LegacyWorkspaceRoute />} />
    </Routes>
  </Suspense>;
}

export default function App() { return <BrowserRouter><AppRoutes /></BrowserRouter>; }
