import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { HelmetProvider } from "react-helmet-async";
import { Toaster } from "sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import { AuthGuard } from "@/components/layout/auth-guard";
import { AppLayout } from "@/components/layout/app-layout";
import { ErrorBoundary } from "@/components/error-boundary";
import { PageLoading } from "@/components/page-loading";

const LoginPage = lazy(() => import("@/pages/login"));
const DashboardPage = lazy(() => import("@/pages/dashboard"));
const OnboardingPage = lazy(() => import("@/pages/onboarding"));
const SessionsPage = lazy(() => import("@/pages/sessions/index"));
const SessionDetailPage = lazy(() => import("@/pages/sessions/detail"));
const ProjectsPage = lazy(() => import("@/pages/projects/index"));
const ProjectDetailPage = lazy(() => import("@/pages/projects/detail"));
const AnalysisPage = lazy(() => import("@/pages/analysis"));
const AnalyticsPage = lazy(() => import("@/pages/analytics"));
const OptimizationPage = lazy(() => import("@/pages/optimization"));
const BudgetsPage = lazy(() => import("@/pages/budgets"));
const AlertsPage = lazy(() => import("@/pages/alerts"));
const OrganizationsPage = lazy(() => import("@/pages/organizations"));
const SettingsPage = lazy(() => import("@/pages/settings"));
const MonitoringPage = lazy(() => import("@/pages/monitoring"));
const RootCausePage = lazy(() => import("@/pages/root-cause"));
const RoutingPage = lazy(() => import("@/pages/routing"));
const AgentPage = lazy(() => import("@/pages/agent"));
const ChatPage = lazy(() => import("@/pages/chat"));
const NotFoundPage = lazy(() => import("@/pages/not-found"));

import "@/i18n";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function App() {
  return (
    <HelmetProvider>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider>
          <BrowserRouter>
          <Routes>
            <Route
              path="/login"
              element={
                <Suspense fallback={<PageLoading />}>
                  <LoginPage />
                </Suspense>
              }
            />
            <Route element={<AuthGuard />}>
              <Route element={<AppLayout />}>
                <Route
                  path="onboarding"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <OnboardingPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  index
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <DashboardPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="sessions"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <SessionsPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="sessions/:id"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <SessionDetailPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="projects"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <ProjectsPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="projects/:name"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <ProjectDetailPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="analysis"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <AnalysisPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="analytics"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <AnalyticsPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="optimization"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <OptimizationPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="budgets"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <BudgetsPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="alerts"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <AlertsPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="organizations/*"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <OrganizationsPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="settings"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <SettingsPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="monitoring"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <MonitoringPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="root-cause"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <RootCausePage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="agent"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <AgentPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="routing"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <RoutingPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="chat"
                  element={
                    <ErrorBoundary>
                      <Suspense fallback={<PageLoading />}>
                        <ChatPage />
                      </Suspense>
                    </ErrorBoundary>
                  }
                />
                <Route
                  path="*"
                  element={
                    <Suspense fallback={<PageLoading />}>
                      <NotFoundPage />
                    </Suspense>
                  }
                />
              </Route>
            </Route>
          </Routes>
          <Toaster position="bottom-right" richColors closeButton />
          </BrowserRouter>
        </TooltipProvider>
      </QueryClientProvider>
    </HelmetProvider>
  );
}

export default App;
