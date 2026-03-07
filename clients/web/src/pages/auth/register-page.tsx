import { Link, useNavigate } from "react-router-dom";
import { z } from "zod";
import toast from "react-hot-toast";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { getErrorDetail, getErrorStatus } from "@/lib/api-error";
import { register } from "@/services/api/auth";
import { useAuthStore } from "@/store/auth-store";

const schema = z
  .object({
    email: z.string().email(),
    password: z.string().min(8),
    confirmPassword: z.string().min(8),
  })
  .refine((payload) => payload.password === payload.confirmPassword, {
    message: "Passwords do not match",
    path: ["confirmPassword"],
  });

export default function RegisterPage(): JSX.Element {
  const navigate = useNavigate();
  const setSession = useAuthStore((state) => state.setSession);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  const submit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const parsed = schema.safeParse({ email, password, confirmPassword });
    if (!parsed.success) {
      toast.error(parsed.error.issues[0]?.message ?? "Validation failed");
      return;
    }

    setIsSubmitting(true);
    try {
      const session = await register({ email: parsed.data.email, password: parsed.data.password });
      setSession(session);
      toast.success("Account created");
      navigate("/chat", { replace: true });
    } catch (error) {
      const status = getErrorStatus(error);
      const detail = getErrorDetail(error);
      if (status === 409) {
        toast.error("This email is already registered.");
        return;
      }
      if (status === 429) {
        toast.error("Too many attempts. Please wait a moment.");
        return;
      }
      toast.error(detail ?? "Registration failed. Please retry.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-zinc-100 px-4 dark:bg-zinc-950">
      <div className="w-full max-w-md rounded-2xl border border-zinc-300 bg-white p-6 shadow-2xl dark:border-zinc-700 dark:bg-zinc-900">
        <h1 className="text-2xl font-semibold text-zinc-900 dark:text-zinc-100">Create account</h1>
        <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">Register to start voice-first conversations.</p>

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
              autoComplete="new-password"
              required
            />
          </label>
          <label className="block text-sm text-zinc-700 dark:text-zinc-300">
            Confirm password
            <Input
              type="password"
              value={confirmPassword}
              onChange={(event) => setConfirmPassword(event.target.value)}
              autoComplete="new-password"
              required
            />
          </label>
          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? "Creating account..." : "Register"}
          </Button>
        </form>

        <p className="mt-4 text-sm text-zinc-600 dark:text-zinc-400">
          Already have an account?{" "}
          <Link className="text-brand hover:underline" to="/login">
            Sign in
          </Link>
        </p>
      </div>
    </div>
  );
}
