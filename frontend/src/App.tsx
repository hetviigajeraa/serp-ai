import { Route, Routes, Link } from "react-router-dom";
import AppLayout from "./components/layout/AppLayout";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import SignUp from "./pages/SignUp";
import Dashboard from "./pages/Dashboard";
import NewAudit from "./pages/NewAudit";
import AuditHistory from "./pages/AuditHistory";
import LiveMonitor from "./pages/LiveMonitor";
import AuditResults from "./pages/AuditResults";
import IssueExplorer from "./pages/IssueExplorer";
import Recommendations from "./pages/Recommendations";
import Observatory from "./pages/Observatory";
import PageExplorer, { PageDetail } from "./pages/PageExplorer";
import Optimization from "./pages/Optimization";
import Verification from "./pages/Verification";
import Reports from "./pages/Reports";
import Evaluation from "./pages/Evaluation";
import KnowledgeBase from "./pages/KnowledgeBase";
import Overview from "./pages/Overview";
import Help from "./pages/Help";
import SettingsPage from "./pages/Settings";
import { EmptyState } from "./components/ui/primitives";

function NotFound() {
  return (
    <EmptyState
      title="Page not found"
      description="The page you're looking for doesn't exist."
      action={<Link to="/app" className="text-sm text-primary hover:underline">Go to dashboard</Link>}
    />
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/signup" element={<SignUp />} />
      <Route path="/app" element={<AppLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="audits" element={<AuditHistory />} />
        <Route path="audits/new" element={<NewAudit />} />
        <Route path="audits/:id" element={<Overview />} />
        <Route path="audits/:id/details" element={<AuditResults />} />
        <Route path="audits/:id/live" element={<LiveMonitor />} />
        <Route path="audits/:id/issues" element={<IssueExplorer />} />
        <Route path="audits/:id/recommendations" element={<Recommendations />} />
        <Route path="audits/:id/pages" element={<PageExplorer />} />
        <Route path="audits/:id/optimization" element={<Optimization />} />
        <Route path="audits/:id/verification" element={<Verification />} />
        <Route path="pages/:pageId" element={<PageDetail />} />
        <Route path="observatory" element={<Observatory />} />
        <Route path="reports" element={<Reports />} />
        <Route path="help" element={<Help />} />
        <Route path="knowledge" element={<KnowledgeBase />} />
        <Route path="evaluation" element={<Evaluation />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
      <Route path="*" element={<div className="p-10"><NotFound /></div>} />
    </Routes>
  );
}
