import { 
  Brain, Zap, Shield, Users, Globe, Sparkles, 
  Mic2, MessageSquare, BarChart3, Webhook, 
  Lock, Cpu, Radio 
} from "lucide-react";

const features = [
  {
    category: "Core AI",
    items: [
      {
        icon: Brain,
        title: "PersonaPlex-7B Integration",
        description: "Real-time speech-to-speech conversational AI powered by NVIDIA's state-of-the-art model",
      },
      {
        icon: Zap,
        title: "Multi-Model Routing",
        description: "Dynamic model selection with cost-aware routing and automatic failover",
      },
      {
        icon: Cpu,
        title: "Micro-Batching",
        description: "GPU-aware dynamic batching for optimal ASR/LLM/TTS performance",
      },
    ],
  },
  {
    category: "Voice Features",
    items: [
      {
        icon: Mic2,
        title: "Voice Cloning",
        description: "Create custom voice profiles from audio samples with WavLM embeddings",
      },
      {
        icon: Radio,
        title: "Real-Time Streaming",
        description: "WebSocket streaming with sub-second latency and full-duplex communication",
      },
      {
        icon: Globe,
        title: "Multi-Language Support",
        description: "Support for 12+ languages with real-time translation",
      },
    ],
  },
  {
    category: "Developer Tools",
    items: [
      {
        icon: MessageSquare,
        title: "REST & WebSocket APIs",
        description: "Comprehensive APIs with idempotent replay and streaming support",
      },
      {
        icon: Webhook,
        title: "Webhooks",
        description: "Event-driven integrations with secure HMAC signature verification",
      },
      {
        icon: Lock,
        title: "Semantic Caching",
        description: "Context-aware response caching with similarity matching",
      },
    ],
  },
  {
    category: "Enterprise",
    items: [
      {
        icon: Shield,
        title: "Enterprise Security",
        description: "SOC 2 Type II compliance, encryption at rest and in transit",
      },
      {
        icon: BarChart3,
        title: "Advanced Analytics",
        description: "AI-powered insights with sentiment analysis and predictions",
      },
      {
        icon: Users,
        title: "Real-Time Collaboration",
        description: "Multi-user voice sessions with up to 50 participants",
      },
    ],
  },
];

export default function FeaturesPage(): JSX.Element {
  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      {/* Hero */}
      <section className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="pointer-events-none absolute -right-20 -top-20 h-96 w-96 rounded-full bg-brand/5 blur-3xl" />
        
        <div className="relative z-10 mx-auto max-w-4xl text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <Sparkles className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">Platform Features</span>
          </div>
          
          <h1 className="mb-6 text-5xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            Everything You Need to Build{" "}
            <span className="bg-gradient-to-r from-brand to-purple-500 bg-clip-text text-transparent">
              Voice-First Apps
            </span>
          </h1>
          
          <p className="mx-auto max-w-2xl text-xl text-zinc-600 dark:text-zinc-400">
            A comprehensive platform with all the tools and features you need to create 
            production-ready voice AI applications.
          </p>
        </div>
      </section>

      {/* Features Grid */}
      {features.map((section, sectionIndex) => (
        <section
          key={section.category}
          className={`px-8 py-20 ${
            sectionIndex % 2 === 1
              ? "border-y border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900"
              : ""
          }`}
        >
          <div className="mx-auto max-w-6xl">
            <h2 className="mb-12 text-center text-3xl font-black text-zinc-900 dark:text-zinc-100">
              {section.category}
            </h2>

            <div className="grid gap-8 md:grid-cols-2 lg:grid-cols-3">
              {section.items.map((feature, index) => (
                <FeatureCard key={index} {...feature} />
              ))}
            </div>
          </div>
        </section>
      ))}

      {/* Performance Stats */}
      <section className="border-t border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-6xl">
          <h2 className="mb-12 text-center text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Built for Performance
          </h2>

          <div className="grid gap-8 md:grid-cols-4">
            <StatCard value="<500ms" label="Average Latency" />
            <StatCard value="99.9%" label="Uptime SLA" />
            <StatCard value="12+" label="Languages" />
            <StatCard value="24/7" label="Support" />
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-4xl text-center">
          <h2 className="mb-6 text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Ready to Get Started?
          </h2>
          <p className="mb-8 text-xl text-zinc-600 dark:text-zinc-400">
            Start building with VoiceForge AI today. No credit card required.
          </p>
          <div className="flex flex-wrap justify-center gap-4">
            <button className="rounded-xl bg-brand px-8 py-4 font-bold text-white shadow-lg shadow-brand/30 transition-all hover:bg-brand/90">
              Start Free Trial
            </button>
            <button className="rounded-xl border-2 border-zinc-200 bg-white px-8 py-4 font-bold text-zinc-900 transition-all hover:border-brand dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100">
              View Documentation
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

function FeatureCard({ icon: Icon, title, description }: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}): JSX.Element {
  return (
    <div className="group rounded-2xl border border-zinc-200 bg-zinc-50 p-6 transition-all hover:border-brand hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-brand/10 text-brand transition-transform group-hover:scale-110">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="mb-2 text-lg font-bold text-zinc-900 dark:text-zinc-100">{title}</h3>
      <p className="text-sm text-zinc-600 dark:text-zinc-400">{description}</p>
    </div>
  );
}

function StatCard({ value, label }: { value: string; label: string }): JSX.Element {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-8 text-center dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mb-2 text-4xl font-black text-brand">{value}</div>
      <div className="text-sm font-bold text-zinc-600 dark:text-zinc-400">{label}</div>
    </div>
  );
}
