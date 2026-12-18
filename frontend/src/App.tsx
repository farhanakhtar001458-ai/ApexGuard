import { Navigate, Route, Routes } from 'react-router-dom';
import Layout from './components/Layout';
import CommandCenter from './pages/CommandCenter';
import LiveMonitoring from './pages/LiveMonitoring';
import Cameras from './pages/Cameras';
import ConflictIntelligence from './pages/ConflictIntelligence';
import Analytics from './pages/Analytics';
import EventHistory from './pages/EventHistory';
import CalibrationStudio from './pages/CalibrationStudio';
import VideoAnalysis from './pages/VideoAnalysis';
import SystemHealth from './pages/SystemHealth';
import Settings from './pages/Settings';
import ProjectMemory from './pages/ProjectMemory';

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<CommandCenter />} />
        <Route path="/live" element={<LiveMonitoring />} />
        <Route path="/cameras" element={<Cameras />} />
        <Route path="/conflicts" element={<ConflictIntelligence />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/events" element={<EventHistory />} />
        <Route path="/calibration" element={<CalibrationStudio />} />
        <Route path="/analysis" element={<VideoAnalysis />} />
        <Route path="/health" element={<SystemHealth />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="/memory" element={<ProjectMemory />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
