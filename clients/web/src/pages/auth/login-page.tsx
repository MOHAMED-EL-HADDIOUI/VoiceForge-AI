import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import toast from "react-hot-toast";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getErrorDetail, getErrorStatus } from "@/lib/api-error";
import { login } from "@/services/api/auth";
import { useAuthStore } from "@/store/auth-store";

const schema = z.object({
  email: z.string().email(),
  password: z.string().min(6),
});

export default function LoginPage(): JSX.Element {
  const navigate = useNavigate();
  const setSession = useAuthStore((state) => state.setSession);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const parsed = schema.safeParse({ email, password });
    if (!parsed.success) {
      toast.error("Please enter a valid email and password");
      return;
    }

    setIsSubmitting(true);
    try {
      const session = await login(parsed.data);
      setSession(session);
      toast.success("Welcome back");
      navigate("/chat", { replace: true });
    } catch (error) {
      const status = getErrorStatus(error);
      const detail = getErrorDetail(error);
      if (status === 401) {
        toast.error("Invalid credentials. Check your email and password.");
        return;
      }
      if (status === 429) {
        toast.error("Too many attempts. Please wait a moment.");
        return;
      }
      toast.error(detail ?? "Login failed. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-100 px-4 dark:bg-zinc-950">
      <div className="w-full max-w-md rounded-2xl border border-zinc-300 bg-white p-6 shadow-2xl dark:border-zinc-700 dark:bg-zinc-900">
        <h1 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-100">Sign in</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
          Continue to your voice conversation workspace.
        </p>

        <form className="mt-5 space-y-4" onSubmit={submit}>
          <label className="block text-sm text-zinc-700 dark:text-zinc-300">
            Email
            <Input
              type="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              autoComplete="email"
              required
            />
          </label>
          <label className="block text-sm text-zinc-700 dark:text-zinc-300">
            Password
            <Input
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />
          </label>
          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? "Signing in..." : "Sign in"}
          </Button>
        </form>

        <p className="mt-4 text-sm text-zinc-600 dark:text-zinc-400">
          Need an account?{" "}
          <Link className="text-brand hover:underline" to="/register">
            Register
          </Link>
        </p>
      </div>
    </div>
  );
}
