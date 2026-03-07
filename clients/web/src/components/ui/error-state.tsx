import { Component, type ReactNode } from "react";
import { AlertTriangle, RefreshCw, Home } from "lucide-react";
import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";

interface ErrorBoundaryProps {
  children: ReactNode;
  fallback?: ReactNode;
}

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

export class AppErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: React.ErrorInfo): void {
    console.error("ErrorBoundary caught an error:", error, errorInfo);
  }

  handleReset = (): void => {
    this.setState({ hasError: false, error: null });
  };

  render(): ReactNode {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }

      return (
        <ErrorDisplay
          title="Something went wrong"
          message={this.state.error?.message ?? "An unexpected error occurred"}
          onRetry={this.handleReset}
        />
      );
    }

    return this.props.children;
  }
}

interface ErrorDisplayProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
  showHome?: boolean;
}

export function ErrorDisplay({ title = "Error", message, onRetry, showHome = true }: ErrorDisplayProps): JSX.Element {
  return (
    <div className="flex min-h-[400px] flex-col items-center justify-center gap-4 p-8 text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-red-100 dark:bg-red-900/20">
        <AlertTriangle className="h-8 w-8 text-red-600 dark:text-red-400" />
      </div>
      <div className="space-y-2">
        <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">{title}</h2>
        {message && <p className="max-w-md text-sm text-zinc-500 dark:text-zinc-400">{message}</p>}
      </div>
      <div className="flex gap-3 pt-2">
        {onRetry && (
          <Button onClick={onRetry} className="gap-2">
            <RefreshCw className="h-4 w-4" /> Try Again
          </Button>
        )}
        {showHome && (
          <Link to="/">
            <Button variant="secondary" className="gap-2">
              <Home className="h-4 w-4" /> Go Home
            </Button>
          </Link>
        )}
      </div>
    </div>
  );
}

interface ErrorCardProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
}

export function ErrorCard({ title = "Failed to load", message, onRetry }: ErrorCardProps): JSX.Element {
  return (
    <div className="flex flex-col items-center gap-3 rounded-xl border border-red-200 bg-red-50 p-6 dark:border-red-900/30 dark:bg-red-900/10">
      <AlertTriangle className="h-6 w-6 text-red-500" />
      <div className="text-center">
        <h3 className="font-semibold text-red-900 dark:text-red-200">{title}</h3>
        {message && <p className="mt-1 text-sm text-red-700 dark:text-red-300">{message}</p>}
      </div>
      {onRetry && (
        <Button size="sm" variant="secondary" onClick={onRetry} className="gap-2 border-red-300 text-red-700 hover:bg-red-100 dark:border-red-800 dark:text-red-300">
          <RefreshCw className="h-3 w-3" /> Retry
        </Button>
      )}
    </div>
  );
}

interface AuthErrorDisplayProps {
  message?: string;
}

export function AuthErrorDisplay({ message = "Your session has expired. Please sign in again." }: AuthErrorDisplayProps): JSX.Element {
  return (
    <div className="flex min-h-[400px] flex-col items-center justify-center gap-4 p-8 text-center">
      <div className="flex h-16 w-16 items-center justify-center rounded-full bg-amber-100 dark:bg-amber-900/20">
        <AlertTriangle className="h-8 w-8 text-amber-600 dark:text-amber-400" />
      </div>
      <div className="space-y-2">
        <h2 className="text-xl font-bold text-zinc-900 dark:text-zinc-100">Session Expired</h2>
        <p className="max-w-md text-sm text-zinc-500 dark:text-zinc-400">{message}</p>
      </div>
      <Link to="/login">
        <Button>Sign In</Button>
      </Link>
    </div>
  );
}
