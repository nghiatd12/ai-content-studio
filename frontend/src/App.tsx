import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AppShell } from './components/layout/AppShell';
import { AiFilmStudioPage } from './pages/AiFilmStudioPage';
import { AiProvidersPage } from './pages/AiProvidersPage';
import { CreateFromLearnedKnowledgePage } from './pages/CreateFromLearnedKnowledgePage';
import { CreativeKnowledgeBasePage } from './pages/CreativeKnowledgeBasePage';
import { DashboardPage } from './pages/DashboardPage';
import { GenerationCenterPage } from './pages/GenerationCenterPage';
import { KnowledgeDetailPage } from './pages/KnowledgeDetailPage';
import { KnowledgeStudioPage } from './pages/KnowledgeStudioPage';
import { ProjectsPage } from './pages/ProjectsPage';
import { SettingsPage } from './pages/SettingsPage';
import { StoryboardStudioPage } from './pages/StoryboardStudioPage';
import { UsageCostsPage } from './pages/UsageCostsPage';
import { VideoAnalysisReportPage } from './pages/VideoAnalysisReportPage';
import { VideoLibraryPage } from './pages/VideoLibraryPage';
import { VideoReferenceLabPage } from './pages/VideoReferenceLabPage';
import { VisualStudioPage } from './pages/VisualStudioPage';

export function App() {
  return (
    <BrowserRouter>
      <AppShell>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/dashboard" element={<Navigate to="/" replace />} />
          <Route path="/knowledge-studio" element={<KnowledgeStudioPage />} />
          <Route path="/ai-film-studio" element={<AiFilmStudioPage />} />
          <Route path="/projects" element={<ProjectsPage />} />
          <Route path="/storyboard-studio" element={<StoryboardStudioPage />} />
          <Route path="/visual-studio" element={<VisualStudioPage />} />
          <Route path="/generation-center" element={<GenerationCenterPage />} />
          <Route path="/video-library" element={<VideoLibraryPage />} />
          <Route path="/video-reference-lab" element={<VideoReferenceLabPage />} />
          <Route path="/video-analysis-report" element={<VideoAnalysisReportPage />} />
          <Route path="/creative-knowledge-base" element={<CreativeKnowledgeBasePage />} />
          <Route path="/knowledge-detail" element={<KnowledgeDetailPage />} />
          <Route
            path="/create-from-learned-knowledge"
            element={<CreateFromLearnedKnowledgePage />}
          />
          <Route path="/ai-providers" element={<AiProvidersPage />} />
          <Route path="/usage-costs" element={<UsageCostsPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AppShell>
    </BrowserRouter>
  );
}

export default App;
