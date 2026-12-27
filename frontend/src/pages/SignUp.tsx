import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { ArrowRight, Check, Eye, EyeOff, Loader2, Lock, Mail, User } from "lucide-react";
import { useToast } from "@/components/ui/overlay";

const ACCENT = "#6d5bd6";

export default function SignUp() {
  const [name, setName] = React.useState("");
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [showPassword, setShowPassword] = React.useState(false);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const navigate = useNavigate();
  const { notify } = useToast();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);

    const cleanName = name.trim();
    const cleanEmail = email.trim();

    if (!cleanName) {
      setError("Please enter your name");
      return;
    }
    if (!cleanEmail || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(cleanEmail)) {
      setError("Please enter a valid work email address");
      return;
    }
    if (!password || password.length < 6) {
      setError("Password must be at least 6 characters long");
      return;
    }

    setLoading(true);
    try {
      await new Promise((r) => setTimeout(r, 650));
      localStorage.setItem("serpai.user", JSON.stringify({ name: cleanName, email: cleanEmail, loggedIn: true }));
      notify("Welcome to SERP AI! Your account has been created.", "success");
      navigate("/app", { replace: true });
    } catch {
      setError("Could not create account. Please try again.");
      notify("Registration failed", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#fafafc] text-[#151426] flex flex-col justify-between antialiased selection:bg-[#6d5bd6]/20">
      {/* Top Header */}
      <header className="w-full border-b border-[#ecebf3] bg-white/70 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-[1280px] items-center justify-between px-4 sm:px-6 lg:px-8">
          <Link
            to="/"
            className="inline-flex items-center select-none text-[20px] sm:text-[21px] font-semibold tracking-[-0.025em] text-[#151426] transition-opacity hover:opacity-80"
            aria-label="SERP AI home"
          >
            SERP AI
          </Link>
          <div className="flex items-center gap-2 text-[14px]">
            <span className="hidden sm:inline text-[#6c6c80]">Already have an account?</span>
            <Link
              to="/login"
              className="font-medium text-[#6d5bd6] hover:underline"
            >
              Log in
            </Link>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="relative flex flex-1 items-center justify-center px-4 py-12 sm:px-6 lg:px-8 overflow-hidden">
        {/* Subtle background glow */}
        <div className="pointer-events-none absolute inset-0">
          <div
            className="absolute inset-0"
            style={{
              background:
                "radial-gradient(60% 70% at 50% 20%, rgba(109,91,214,0.10) 0%, rgba(109,91,214,0.02) 50%, rgba(250,250,252,0) 80%)",
            }}
          />
        </div>

        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
          className="relative w-full max-w-[440px]"
        >
          {/* Card Container */}
          <div className="rounded-[22px] border border-[#e5e3f1] bg-white p-7 sm:p-9 shadow-[0_24px_60px_-18px_rgba(40,30,100,0.14),0_8px_20px_-8px_rgba(20,15,60,0.04)]">
            <div className="text-center">
              <span className="inline-flex items-center gap-1.5 rounded-full border border-[#dedcec] bg-[#f8f7fd] px-3 py-0.5 text-[11.5px] font-semibold uppercase tracking-[0.12em] text-[#5a47c8]">
                Get Started Free
              </span>
              <h1 className="mt-3 text-[26px] font-bold tracking-tight text-[#151426]">
                Create your account
              </h1>
              <p className="mt-1.5 text-[14px] text-[#6c6c80]">
                Deploy six specialist AI agents and run polite site audits in minutes.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              <div>
                <label className="block text-[13px] font-medium text-[#151426] mb-1.5" htmlFor="signup-name">
                  Full name
                </label>
                <div className="relative">
                  <User className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8a89a0]" />
                  <input
                    id="signup-name"
                    type="text"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Alex Morgan"
                    autoComplete="name"
                    className="h-[46px] w-full rounded-[12px] border border-[#dedcec] bg-white pl-10 pr-4 text-[14px] text-[#151426] outline-none transition placeholder:text-[#a3a2b5] focus:border-[#6d5bd6] focus:ring-4 focus:ring-[#6d5bd6]/15"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[13px] font-medium text-[#151426] mb-1.5" htmlFor="signup-email">
                  Work email
                </label>
                <div className="relative">
                  <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8a89a0]" />
                  <input
                    id="signup-email"
                    type="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="alex@company.com"
                    autoComplete="email"
                    className="h-[46px] w-full rounded-[12px] border border-[#dedcec] bg-white pl-10 pr-4 text-[14px] text-[#151426] outline-none transition placeholder:text-[#a3a2b5] focus:border-[#6d5bd6] focus:ring-4 focus:ring-[#6d5bd6]/15"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[13px] font-medium text-[#151426] mb-1.5" htmlFor="signup-password">
                  Password
                </label>
                <div className="relative">
                  <Lock className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#8a89a0]" />
                  <input
                    id="signup-password"
                    type={showPassword ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="At least 6 characters"
                    autoComplete="new-password"
                    className="h-[46px] w-full rounded-[12px] border border-[#dedcec] bg-white pl-10 pr-10 text-[14px] text-[#151426] outline-none transition placeholder:text-[#a3a2b5] focus:border-[#6d5bd6] focus:ring-4 focus:ring-[#6d5bd6]/15"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-3.5 top-1/2 -translate-y-1/2 text-[#8a89a0] hover:text-[#151426]"
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>

              {error && (
                <div className="rounded-lg border border-[#efd9d6] bg-[#fdf2f1] px-3.5 py-2 text-[12.5px] text-[#a8571f]">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="group relative flex h-[46px] w-full items-center justify-center gap-2 overflow-hidden rounded-[12px] text-[14.5px] font-medium text-white shadow-[0_10px_24px_-8px_rgba(109,91,214,0.75),inset_0_1px_0_rgba(255,255,255,0.22)] transition duration-200 hover:-translate-y-0.5 hover:shadow-[0_14px_30px_-8px_rgba(109,91,214,0.85)] active:translate-y-0 disabled:opacity-70"
                style={{ background: ACCENT }}
              >
                {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                <span>Create Account</span>
                <ArrowRight className="h-4 w-4 transition-transform duration-200 group-hover:translate-x-0.5" />
              </button>
            </form>

            {/* Checklist */}
            <div className="mt-6 border-t border-[#f0eff6] pt-4 space-y-2 text-[12.5px] text-[#6c6c80]">
              <div className="flex items-center gap-2">
                <Check className="h-3.5 w-3.5 text-[#3f7a53] shrink-0" />
                <span>Instant access to audit orchestrator &amp; agents</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="h-3.5 w-3.5 text-[#3f7a53] shrink-0" />
                <span>No credit card required to start</span>
              </div>
              <div className="flex items-center gap-2">
                <Check className="h-3.5 w-3.5 text-[#3f7a53] shrink-0" />
                <span>Changes require your explicit approval</span>
              </div>
            </div>
          </div>

          {/* Bottom Link Back to Home */}
          <div className="mt-6 text-center">
            <Link to="/" className="text-[13px] text-[#6c6c80] hover:text-[#151426] transition-colors">
              &larr; Return to Homepage
            </Link>
          </div>
        </motion.div>
      </main>

      {/* Footer */}
      <footer className="w-full border-t border-[#ecebf3] py-4 text-center text-[12px] text-[#8a89a0]">
        &copy; {new Date().getFullYear()} SERP AI Platform. All rights reserved.
      </footer>
    </div>
  );
}
