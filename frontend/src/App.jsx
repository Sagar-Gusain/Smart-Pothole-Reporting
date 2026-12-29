import { useState } from "react";
import Sidebar from "./components/Sidebar";
import TopBar from "./components/TopBar";
import { useBackendStream } from "./hooks/useBackendStream";
import { useGeolocation } from "./hooks/useGeolocation";
import DashboardView from "./views/DashboardView";
import LiveDetectionView from "./views/LiveDetectionView";
import LiveGpsView from "./views/LiveGpsView";
import HistoryView from "./views/HistoryView";
import WorkflowView from "./views/WorkflowView";

export default function App() {
  const [activeTab, setActiveTab] = useState("dashboard");
  const [mobileOpen, setMobileOpen] = useState(false);
  const [focusCoords, setFocusCoords] = useState(null);

  const stream = useBackendStream();
  const geo = useGeolocation();

  const handleOpenReport = (threadId) => {
    stream.setActiveReportId(threadId);
    setActiveTab("workflow");
  };

  const handleViewOnMap = (coords) => {
    setFocusCoords({ ...coords, _ts: Date.now() });
    setActiveTab("map");
  };

  const handleRefresh = () => {
    stream.refreshHealth();
    stream.refreshDashboard();
  };

  const handleDeleteLocal = (id) => {
    stream.setDetections((prev) => prev.filter((d) => d.id !== id));
  };

  return (
    <div className="bg-app-shell flex min-h-screen w-full text-slate-100">
      <Sidebar
        activeTab={activeTab}
        onSelect={setActiveTab}
        pendingApprovals={stream.metrics.pending_approvals}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar
          activeTab={activeTab}
          connected={stream.connected}
          health={stream.health}
          onOpenMobile={() => setMobileOpen(true)}
          onRefresh={handleRefresh}
        />

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6">
          {activeTab === "dashboard" && (
            <DashboardView
              metrics={stream.metrics}
              detections={stream.detections}
              reports={stream.reports}
              activity={stream.activity}
              coords={geo.coords}
              health={stream.health}
              onNavigate={setActiveTab}
              onOpenReport={handleOpenReport}
            />
          )}

          {activeTab === "detect" && (
            <LiveDetectionView
              coords={geo.coords}
              gpsStatus={geo.status}
              gpsError={geo.error}
              onStartGps={geo.startWatch}
              health={stream.health}
              onWorkflowStarted={handleOpenReport}
              pushActivity={stream.pushActivity}
            />
          )}

          {activeTab === "map" && (
            <LiveGpsView
              coords={geo.coords}
              rawCoords={geo.rawCoords}
              manualCoords={geo.manualCoords}
              status={geo.status}
              error={geo.error}
              onStartGps={geo.startWatch}
              onSetManualPin={geo.setManualPin}
              detections={stream.detections}
              focusCoords={focusCoords}
            />
          )}

          {activeTab === "history" && (
            <HistoryView
              detections={stream.detections}
              coords={geo.coords}
              onDeleteLocal={handleDeleteLocal}
              onViewOnMap={handleViewOnMap}
              onWorkflowStarted={handleOpenReport}
              onOpenReport={handleOpenReport}
            />
          )}

          {activeTab === "workflow" && (
            <WorkflowView
              reports={stream.reports}
              activeReportId={stream.activeReportId}
              onSelectReport={stream.setActiveReportId}
              onNavigate={setActiveTab}
            />
          )}
        </main>
      </div>
    </div>
  );
}
