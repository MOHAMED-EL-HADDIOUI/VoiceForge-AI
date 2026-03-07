import { Book, Code, Zap, Shield, Users, ArrowRight } from "lucide-react";

const docSections = [
  {
    title: "Getting Started",
    icon: Zap,
    links: [
      { title: "Quick Start", href: "#" },
      { title: "Authentication", href: "#" },
      { title: "First API Call", href: "#" },
      { title: "SDK Installation", href: "#" },
    ],
  },
  {
    title: "API Reference",
    icon: Code,
    links: [
      { title: "REST API", href: "#" },
      { title: "WebSocket API", href: "#" },
      { title: "Voice Cloning", href: "#" },
      { title: "Translation", href: "#" },
    ],
  },
  {
    title: "Guides",
    icon: Book,
    links: [
      { title: "Building a Voice Assistant", href: "#" },
      { title: "Voice Cloning Workflow", href: "#" },
      { title: "Multi-language Support", href: "#" },
      { title: "Real-time Streaming", href: "#" },
    ],
  },
  {
    title: "Security",
    icon: Shield,
    links: [
      { title: "Authentication & Authorization", href: "#" },
      { title: "API Keys", href: "#" },
      { title: "Rate Limiting", href: "#" },
      { title: "Best Practices", href: "#" },
    ],
  },
];

export default function DocsPage(): JSX.Element {
  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      <section className="border-b border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-4xl text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <Book className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">Documentation</span>
          </div>
          
          <h1 className="mb-6 text-5xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            Developer{" "}
            <span className="bg-gradient-to-r from-brand to-purple-500 bg-clip-text text-transparent">
              Documentation
            </span>
          </h1>
          
          <p className="mx-auto max-w-2xl text-xl text-zinc-600 dark:text-zinc-400">
            Everything you need to integrate VoiceForge AI into your applications.
          </p>
        </div>
      </section>

      <section className="px-8 py-20">
        <div className="mx-auto max-w-6xl">
          <div className="grid gap-8 md:grid-cols-2">
            {docSections.map((section) => (
              <DocSection key={section.title} {...section} />
            ))}
          </div>
        </div>
      </section>

      <section className="border-t border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-6xl">
          <h2 className="mb-12 text-center text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Popular Resources
          </h2>

          <div className="grid gap-6 md:grid-cols-3">
            <ResourceCard
              title="Quick Start Guide"
              description="Get up and running in 5 minutes"
              icon={Zap}
            />
            <ResourceCard
              title="API Reference"
              description="Complete API documentation"
              icon={Code}
            />
            <ResourceCard
              title="Community"
              description="Join our developer community"
              icon={Users}
            />
          </div>
        </div>
      </section>
    </div>
  );
}

function DocSection({ title, icon: Icon, links }: {
  title: string;
  icon: React.ComponentType<{ className?: string }>;
  links: Array<{ title: string; href: string }>;
}): JSX.Element {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-8 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mb-6 flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand/10 text-brand">
          <Icon className="h-5 w-5" />
        </div>
        <h3 className="text-xl font-black text-zinc-900 dark:text-zinc-100">{title}</h3>
      </div>

      <div className="space-y-2">
        {links.map((link) => (
          <a
            key={link.title}
            href={link.href}
            className="group flex items-center justify-between rounded-lg px-4 py-3 transition-all hover:bg-zinc-50 dark:hover:bg-zinc-800"
          >
            <span className="text-sm font-medium text-zinc-700 dark:text-zinc-300">
              {link.title}
            </span>
            <ArrowRight className="h-4 w-4 text-zinc-400 opacity-0 transition-opacity group-hover:opacity-100" />
          </a>
        ))}
      </div>
    </div>
  );
}

function ResourceCard({ title, description, icon: Icon }: {
  title: string;
  description: string;
  icon: React.ComponentType<{ className?: string }>;
}): JSX.Element {
  return (
    <div className="group rounded-2xl border border-zinc-200 bg-zinc-50 p-6 transition-all hover:border-brand hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-brand/10 text-brand transition-transform group-hover:scale-110">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="mb-2 font-bold text-zinc-900 dark:text-zinc-100">{title}</h3>
      <p className="text-sm text-zinc-600 dark:text-zinc-400">{description}</p>
    </div>
  );
}
