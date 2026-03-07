import { BrowserRouter } from "react-router-dom";
import { Toaster } from "react-hot-toast";

import { ErrorBoundary } from "@/app/error-boundary";
import { AppRouter } from "@/app/router";
import { useSystemTheme } from "@/hooks/use-system-theme";

export default function App(): JSX.Element {
  useSystemTheme();

  return (
    <ErrorBoundary>
      <BrowserRouter>
        <AppRouter />
        <Toaster
          position="top-right"
          toastOptions={{
            className: "!border !border-zinc-300 !bg-white !text-zinc-900 dark:!border-zinc-700 dark:!bg-zinc-900 dark:!text-zinc-100",
          }}
        />
      </BrowserRouter>
    </ErrorBoundary>
  );
}
