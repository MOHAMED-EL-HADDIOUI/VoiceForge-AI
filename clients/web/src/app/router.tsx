import { lazy, Suspense, useEffect, useMemo } from "react";
import { Navigate, Outlet, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import toast from "react-hot-toast";

import { AppShell } from "@/components/layout/app-shell";
import { CommandPalette } from "@/components/command-palette";
import { AUTH_EXPIRED_EVENT } from "@/lib/auth-events";
import { logout } from "@/services/api/auth";
import { useAuthStore } from "@/store/auth-store";

const LoginPage = lazy(() => import("@/pages/auth/login-page"));
const RegisterPage = lazy(() => import("@/pages/auth/register-page"));
const DashboardPage = lazy(() => import("@/pages/dashboard/dashboard-page"));
const ChatPage = lazy(() => import("@/pages/chat/chat-page"));
const SettingsPage = lazy(() => import("@/pages/settings/settings-page"));
const ProfilePage = lazy(() => import("@/pages/profile/profile-page"));
const AnalyticsPage = lazy(() => import("@/pages/analytics/analytics-page"));
const OrganizationUsagePage = lazy(() => import("@/pages/analytics/organization-usage-page"));
const MarketplacePage = lazy(() => import("@/pages/voice/marketplace-page"));
const VoiceCloningPage = lazy(() => import("@/pages/voice/voice-cloning-page"));
const CreateProfilePage = lazy(() => import("@/pages/voice/create-profile-page"));
const MyProfilesPage = lazy(() => import("@/pages/voice/my-profiles-page"));
const ProfileDetailPage = lazy(() => import("@/pages/voice/profile-detail-page"));
const EditProfilePage = lazy(() => import("@/pages/voice/edit-profile-page"));
const AboutPage = lazy(() => import("@/pages/about-page"));
const ContactPage = lazy(() => import("@/pages/contact-page"));
const PricingPage = lazy(() => import("@/pages/pricing-page"));
const FeaturesPage = lazy(() => import("@/pages/features-page"));
const HelpPage = lazy(() => import("@/pages/help-page"));
const DocsPage = lazy(() => import("@/pages/docs-page"));
const TermsPage = lazy(() => import("@/pages/terms-page"));
const PrivacyPage = lazy(() => import("@/pages/privacy-page"));
const NotFoundPage = lazy(() => import("@/pages/not-found-page"));

function RouteFallback(): JSX.Element {
  return (
    <div className="flex h-screen items-center justify-center bg-zinc-100 text-zinc-700 dark:bg-zinc-950 dark:text-zinc-300">
      <Loader2 className="h-5 w-5 animate-spin" />
      <span className="ml-2">Loading...</span>
    </div>
  );
}

function ProtectedRoute({ children }: { children: JSX.Element }): JSX.Element {
  const session = useAuthStore((state) => state.session);
  const hydrationComplete = useAuthStore((state) => state.hydrationComplete);

  if (!hydrationComplete) {
    return <RouteFallback />;
  }

  if (!session) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

function ProtectedLayout(): JSX.Element {
  const clearSession = useAuthStore((state) => state.clearSession);
  const location = useLocation();
  const navigate = useNavigate();

  const title = useMemo(() => {
    if (location.pathname.startsWith("/dashboard")) return "Dashboard";
    if (location.pathname.startsWith("/profile")) return "Profile";
    if (location.pathname.startsWith("/settings")) return "Settings";
    if (location.pathname.startsWith("/voice/marketplace")) return "Voice Marketplace";
    if (location.pathname.startsWith("/voice/cloning")) return "Voice Cloning";
    if (location.pathname.startsWith("/voice/create")) return "Create Voice";
    if (location.pathname.startsWith("/voice/my-profiles")) return "My Voices";
    if (location.pathname.startsWith("/voice/profile")) return "Voice Profile";
    if (location.pathname.startsWith("/analytics/organization-usage")) return "Organization Usage";
    if (location.pathname.startsWith("/analytics")) return "Analytics";
    return "Voice Chat";
  }, [location.pathname]);

  return (
    <AppShell
      title={title}
      onLogout={async () => {
        try {
          await logout();
        } catch {
          // best effort logout
        }
        clearSession();
        toast.success("Logged out");
        navigate("/login", { replace: true });
      }}
    >
      <Outlet />
    </AppShell>
  );
}

function AuthExpiryHandler(): JSX.Element | null {
  const clearSession = useAuthStore((state) => state.clearSession);
  const navigate = useNavigate();

  useEffect(() => {
    const handler = () => {
      clearSession();
      if (window.location.pathname !== "/login") {
        toast.error("Session expired. Please sign in again.");
      }
      navigate("/login", { replace: true });
    };

    window.addEventListener(AUTH_EXPIRED_EVENT, handler);
    return () => window.removeEventListener(AUTH_EXPIRED_EVENT, handler);
  }, [clearSession, navigate]);

  return null;
}

export function AppRouter(): JSX.Element {
  return (
    <Suspense fallback={<RouteFallback />}>
      <AuthExpiryHandler />
      <CommandPalette />
      <Routes>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/pricing" element={<PricingPage />} />
        <Route path="/features" element={<FeaturesPage />} />
        <Route path="/help" element={<HelpPage />} />
        <Route path="/docs" element={<DocsPage />} />
        <Route path="/terms" element={<TermsPage />} />
        <Route path="/privacy" element={<PrivacyPage />} />
        <Route
          element={
            <ProtectedRoute>
              <ProtectedLayout />
            </ProtectedRoute>
          }
        >
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="/dashboard" element={<DashboardPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/chat/:conversationId" element={<ChatPage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="/analytics" element={<AnalyticsPage />} />
          <Route path="/analytics/organization-usage" element={<OrganizationUsagePage />} />
          <Route path="/voice/marketplace" element={<MarketplacePage />} />
          <Route path="/voice/cloning" element={<VoiceCloningPage />} />
          <Route path="/voice/create" element={<CreateProfilePage />} />
          <Route path="/voice/my-profiles" element={<MyProfilesPage />} />
          <Route path="/voice/profile/:profileId" element={<ProfileDetailPage />} />
          <Route path="/voice/profile/:profileId/edit" element={<EditProfilePage />} />
        </Route>
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
