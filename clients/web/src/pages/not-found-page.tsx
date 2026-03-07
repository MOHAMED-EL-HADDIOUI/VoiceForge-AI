import { Link } from "react-router-dom";

import { Button } from "@/components/ui/button";

export default function NotFoundPage(): JSX.Element {
  return (
    <div className="flex h-screen items-center justify-center bg-zinc-100 px-6 text-zinc-900 dark:bg-zinc-950 dark:text-zinc-100">
      <div className="rounded-xl border border-zinc-300 bg-white p-6 text-center dark:border-zinc-700 dark:bg-zinc-900">
        <h1 className="text-2xl font-semibold">Page not found</h1>
        <p className="mt-2 text-sm text-zinc-600 dark:text-zinc-400">The requested route does not exist.</p>
        <Button asChild className="mt-5">
          <Link to="/chat">Back to chat</Link>
        </Button>
      </div>
    </div>
  );
}
