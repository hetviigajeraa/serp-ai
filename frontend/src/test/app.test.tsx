import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import App from "@/App";
import { CurrentAuditProvider, ThemeProvider } from "@/hooks/app";
import { ToastProvider } from "@/components/ui/overlay";
import { auditSchema, normalizeUrl } from "@/pages/NewAudit";
import { shortUrl } from "@/lib/utils";

function renderAt(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <ThemeProvider><ToastProvider><CurrentAuditProvider>
        <MemoryRouter initialEntries={[path]}><App /></MemoryRouter>
      </CurrentAuditProvider></ToastProvider></ThemeProvider>
    </QueryClientProvider>,
  );
}

describe("routing", () => {
  it("renders the landing page with SERP AI branding", () => {
    renderAt("/");
    expect(screen.getByText(/Seven AI Agents/i)).toBeInTheDocument();
    expect(screen.getAllByText(/Start Free Audit/i).length).toBeGreaterThan(0);
  });
  it("renders the new audit form", () => {
    renderAt("/app/audits/new");
    expect(screen.getByLabelText(/Website URL/i)).toBeInTheDocument();
  });
  it("shows not found for unknown app routes", () => {
    renderAt("/app/does-not-exist");
    expect(screen.getByText(/Page not found/i)).toBeInTheDocument();
  });
  it("renders the dedicated login page", () => {
    renderAt("/login");
    expect(screen.getByRole("heading", { name: /Log in to SERP AI/i })).toBeInTheDocument();
  });
  it("renders the dedicated signup page", () => {
    renderAt("/signup");
    expect(screen.getByRole("heading", { name: /Create your account/i })).toBeInTheDocument();
  });
});

describe("audit form validation", () => {
  const base = { name: "", max_pages: 50, max_depth: 3, include_patterns: "", exclude_patterns: "", respect_robots: true, analyze_content: true, run_performance: true, ai_enabled: true };
  it("accepts valid URLs and normalizes them", () => {
    expect(auditSchema.safeParse({ ...base, url: "example.com" }).success).toBe(true);
    expect(normalizeUrl("example.com/a#x")).toBe("https://example.com/a");
  });
  it("rejects invalid URLs, page limits and regex patterns", () => {
    expect(auditSchema.safeParse({ ...base, url: "not a url" }).success).toBe(false);
    expect(auditSchema.safeParse({ ...base, url: "example.com", max_pages: 0 }).success).toBe(false);
    expect(auditSchema.safeParse({ ...base, url: "example.com", include_patterns: "([" }).success).toBe(false);
  });
});

describe("utils", () => {
  it("shortens URLs", () => {
    expect(shortUrl("https://www.example.com/")).toBe("example.com");
  });
});
