import { AlertTriangle, RefreshCw } from "lucide-react";
import { type ErrorInfo, type ReactNode, Component } from "react";

import { Button } from "@/components/ui/button";

interface ErrorBoundaryState {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, errorInfo: ErrorInfo): void {
    console.error("React error boundary captured", error, errorInfo);
  }

  handleReset = (): void => {
    this.setState({ hasError: false, error: null });
  };

  render(): ReactNode {
    if (this.state.hasError) {
      return (
        <div className="flex h-screen items-center justify-center bg-zinc-100 p-6 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
          <div className="w-full max-w-md rounded-xl border border-zinc-300 bg-white p-6 text-center dark:border-zinc-700 dark:bg-zinc-900">
            <AlertTriangle className="mx-auto mb-3 h-8 w-8 text-amber-500" />
            <h1 className="mb-2 text-xl font-semibold">Something went wrong</h1>
            <p className="mb-2 text-sm text-zinc-600 dark:text-zinc-400">
              An unexpected error occurred.
            </p>
            {this.state.error && (
              <p className="mb-4 max-h-24 overflow-y-auto rounded bg-zinc-100 p-2 text-xs text-zinc-500 dark:bg-zinc-800 dark:text-zinc-500">
                {this.state.error.message}
              </p>
            )}
            <div className="flex gap-3 justify-center">
              <Button type="button" onClick={this.handleReset} className="gap-2">
                <RefreshCw className="h-4 w-4" /> Try Again
              </Button>
              <Button type="button" variant="secondary" onClick={() => window.location.reload()}>
                Reload app
              </Button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
