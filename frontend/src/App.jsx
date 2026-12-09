import { BrowserRouter, Routes, Route, Outlet } from "react-router-dom";

import Layout from "./components/Layout.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Exceptions from "./pages/Exceptions.jsx";
import ExceptionDetails from "./pages/ExceptionDetails.jsx";
import Runs from "./pages/Runs.jsx";
import RunDetails from "./pages/RunDetails.jsx";
import Account from "./pages/Account.jsx";

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Account key="login" action="login" />} />
        <Route path="/register" element={<Account key="register" action="register" />} />
        <Route path="/forgot-password" element={<Account key="forgot" action="forgot-password" />} />
        <Route path="/verify-email" element={<Account key="verify" action="verify-email" />} />
        <Route path="/reset-password" element={<Account key="reset" action="reset-password" />} />
        <Route path="/account" element={<Account key="session" action="session" />} />
        <Route element={<Layout><Outlet /></Layout>}>
          {/* Dashboard */}
          <Route
            path="/"
            element={<Dashboard />}
          />

          {/* Exceptions */}
          <Route
            path="/exceptions"
            element={<Exceptions />}
          />

          <Route
            path="/exceptions/:exceptionId"
            element={<ExceptionDetails />}
          />

          {/* Reconciliation Runs */}
          <Route
            path="/runs"
            element={<Runs />}
          />

          <Route
            path="/runs/:runId"
            element={<RunDetails />}
          />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}

export default App;
