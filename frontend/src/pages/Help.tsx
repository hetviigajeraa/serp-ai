import { Link } from "react-router-dom";
import { ArrowRight, BookOpen, HelpCircle, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader, PageHeader } from "@/components/ui/primitives";

const BASICS = [
  ["What is SERP AI?", "SERP AI is an autonomous SEO intelligence platform. It visits your website the way Google's crawler does, diagnoses technical and content issues that suppress organic visibility, and provides exact code patches and copy fixes prioritized by business impact."],
  ["Do I need to be an SEO expert to use this?", "No. SERP AI was designed specifically so non-technical founders, marketers, and developers can take immediate action. Every detected issue includes plain-language context, expected business impact, estimated time to fix, and whether you can resolve it yourself or should hand it to a developer."],
  ["Will SERP AI alter my website automatically?", "Never without your explicit approval. By default, SERP AI runs strictly read-only checks on your public pages. If you choose to approve a recommended fix, you can either download the code patch or deploy it directly if your CMS is connected. Every automated deployment creates an instant rollback snapshot."],
  ["Is the SEO Health Score an official Google metric?", "No. Google does not publish private website quality scores. SERP AI calculates its Health Score (0–100) using a multi-factor formula weighted across 60+ algorithmic criteria including technical crawlability, mobile responsiveness, semantic content depth, and Core Web Vitals."],
  ["How fast is a typical audit?", "A standard 50-page crawl finishes in roughly 60 to 90 seconds. Because processing happens asynchronously on our backend, you can safely navigate away or close your browser — your audit continues uninterrupted."],
  ["What are the 7 AI Agents?", "SERP AI deploys a coordinated multi-agent workforce powered by LangGraph: Crawl Specialist (A1), Technical Auditor (A2), Content Analyst (A3), Keyword Researcher (A4), PageSpeed Monitor (A5), Site Architecture Mapper (A6), and Master Synthesis & Reasoning (A7). Each agent specializes in one discipline before A7 calculates mathematical priority."],
];

const WORDS = [
  ["SEO (Search Engine Optimization)", "The discipline of enhancing website structure, speed, and content relevancy so search engines like Google surface your pages to high-intent searchers."],
  ["Web Crawling", "The automated process where search engine bots systematically request and render pages to discover links and index content."],
  ["XML Sitemap", "A machine-readable catalog of canonical URLs provided to search engines to guarantee complete discovery of all site pages."],
  ["robots.txt", "A text file located at your site root instructing search engine crawlers which directories or parameters they are permitted or forbidden to access."],
  ["Title Tag", "The primary HTML page title displayed in browser tabs and as the prominent clickable headline in search engine result pages."],
  ["Meta Description", "The short descriptive snippet appearing beneath the title tag in search results that drives click-through rate."],
  ["Heading Hierarchy (H1–H6)", "Semantic HTML tags establishing structured document outline. Each page should feature exactly one descriptive H1 heading."],
  ["Image Alt Text", "Descriptive alternative text rendered if images fail to load, read aloud by screen readers for accessibility, and parsed by image search algorithms."],
  ["Canonical URL", "An HTML link element specifying the definitive master URL when identical or near-duplicate content exists across multiple web addresses."],
  ["Noindex Directive", "A robots meta instruction commanding search engines to exclude a specific page from search indices (used for private or internal URLs)."],
  ["HTTP Redirect (301/302)", "Automated server routing from an old URL to a new destination. 301 designates permanent relocation; 302 designates temporary."],
  ["404 Not Found", "An HTTP client error status code indicating that the requested page URL does not exist or has been deleted without redirection."],
  ["HTTPS & SSL/TLS", "Encrypted communication protocol protecting visitor data. Google treats HTTPS as a standard baseline security signal."],
  ["Structured Data (JSON-LD)", "Standardized semantic metadata format (Schema.org) enabling search engines to generate rich result snippets with ratings, FAQs, and product details."],
  ["Core Web Vitals", "Google's quantitative user experience benchmarks measuring Largest Contentful Paint (loading), Interaction to Next Paint (responsiveness), and Cumulative Layout Shift (visual stability)."],
];

export default function Help() {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <PageHeader
        eyebrow="Documentation & FAQ"
        title="Knowledge & Help Center"
        description="Clear, non-technical explanations of SEO concepts, system architecture, and optimization workflows."
      />

      {/* Quick Launch Card */}
      <Card className="border-primary/40 bg-gradient-to-r from-card via-card to-violet-500/[0.05]">
        <CardBody className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 p-6">
          <div className="flex items-center gap-3.5">
            <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-violet-500/10 text-primary border border-violet-500/20">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold text-foreground">Ready to audit your website?</h3>
              <p className="text-xs text-muted-foreground mt-0.5">Run your first diagnostic crawl in under 90 seconds with zero configuration.</p>
            </div>
          </div>
          <Link to="/app/audits/new">
            <Button size="sm" className="gap-2">
              Launch Free Audit <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </CardBody>
      </Card>

      {/* Fundamentals FAQ */}
      <Card className="border-border/80">
        <CardHeader
          title={
            <span className="flex items-center gap-2">
              <HelpCircle className="h-4 w-4 text-primary" />
              Frequently Asked Questions
            </span>
          }
        />
        <CardBody className="divide-y divide-border/60 p-0">
          {BASICS.map(([q, a], idx) => (
            <div key={idx} className="p-5 hover:bg-muted/10 transition-colors">
              <p className="text-sm font-bold text-foreground">{q}</p>
              <p className="mt-2 text-xs leading-relaxed text-muted-foreground/90">{a}</p>
            </div>
          ))}
        </CardBody>
      </Card>

      {/* SEO Glossary */}
      <Card className="border-border/80">
        <CardHeader
          title={
            <span className="flex items-center gap-2">
              <BookOpen className="h-4 w-4 text-primary" />
              SEO Glossary & Technical Terminology
            </span>
          }
          description="Plain English definitions for common search engine terms"
        />
        <CardBody className="divide-y divide-border/60 p-0">
          {WORDS.map(([w, d], idx) => (
            <div key={idx} className="p-5 hover:bg-muted/10 transition-colors">
              <p className="text-xs font-bold text-primary font-mono">{w}</p>
              <p className="mt-1 text-xs leading-relaxed text-muted-foreground">{d}</p>
            </div>
          ))}
        </CardBody>
      </Card>
    </div>
  );
}
