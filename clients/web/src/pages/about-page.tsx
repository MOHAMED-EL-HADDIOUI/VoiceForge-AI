import { Brain, Zap, Shield, Users, Globe, Sparkles, Award, Target } from "lucide-react";

export default function AboutPage(): JSX.Element {
  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="pointer-events-none absolute -right-20 -top-20 h-96 w-96 rounded-full bg-brand/5 blur-3xl" />
        <div className="pointer-events-none absolute -left-10 bottom-0 h-60 w-60 rounded-full bg-purple-500/5 blur-2xl" />
        
        <div className="relative z-10 mx-auto max-w-4xl text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <Sparkles className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">About VoiceForge AI</span>
          </div>
          
          <h1 className="mb-6 text-5xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            Building the Future of{" "}
            <span className="bg-gradient-to-r from-brand to-purple-500 bg-clip-text text-transparent">
              Voice AI
            </span>
          </h1>
          
          <p className="mx-auto max-w-2xl text-xl text-zinc-600 dark:text-zinc-400">
            VoiceForge AI is a production-ready, multi-model voice orchestration platform powered by 
            PersonaPlex-7B, enabling real-time speech-to-speech conversational AI.
          </p>
        </div>
      </section>

      {/* Mission Section */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-6xl">
          <div className="grid gap-12 lg:grid-cols-2 lg:gap-16">
            <div>
              <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-brand/10 px-3 py-1">
                <Target className="h-3 w-3 text-brand" />
                <span className="text-xs font-bold uppercase tracking-wider text-brand">Our Mission</span>
              </div>
              <h2 className="mb-6 text-4xl font-black text-zinc-900 dark:text-zinc-100">
                Democratizing Voice AI Technology
              </h2>
              <p className="mb-4 text-lg text-zinc-600 dark:text-zinc-400">
                We believe that advanced voice AI should be accessible to everyone. VoiceForge AI 
                provides enterprise-grade voice technology with a developer-friendly platform that 
                scales from prototype to production.
              </p>
              <p className="text-lg text-zinc-600 dark:text-zinc-400">
                Our platform combines cutting-edge AI models with robust infrastructure, enabling 
                developers to build voice-first applications without the complexity of managing 
                multiple AI services.
              </p>
            </div>
            
            <div className="grid gap-6">
              <ValueCard
                icon={Brain}
                title="AI-Powered"
                description="Built on PersonaPlex-7B, NVIDIA's state-of-the-art speech-to-speech model"
              />
              <ValueCard
                icon={Zap}
                title="Real-Time"
                description="Sub-second latency with streaming responses and full-duplex communication"
              />
              <ValueCard
                icon={Shield}
                title="Enterprise-Ready"
                description="Production-grade security, compliance, and reliability built-in"
              />
            </div>
          </div>
        </div>
      </section>

      {/* Features Grid */}
      <section className="border-y border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-6xl">
          <div className="mb-12 text-center">
            <h2 className="mb-4 text-4xl font-black text-zinc-900 dark:text-zinc-100">
              What Makes Us Different
            </h2>
            <p className="mx-auto max-w-2xl text-lg text-zinc-600 dark:text-zinc-400">
              A comprehensive platform designed for developers who demand performance, 
              flexibility, and reliability.
            </p>
          </div>

          <div className="grid gap-8 md:grid-cols-2 lg:grid-cols-3">
            <FeatureCard
              icon={Brain}
              title="Multi-Model Routing"
              description="Dynamic model selection with cost-aware routing and automatic failover"
            />
            <FeatureCard
              icon={Zap}
              title="Streaming APIs"
              description="WebSocket streaming and REST endpoints with idempotent replay"
            />
            <FeatureCard
              icon={Shield}
              title="Semantic Caching"
              description="Context-aware response caching with similarity matching"
            />
            <FeatureCard
              icon={Users}
              title="Voice Cloning"
              description="Create custom voice profiles from audio samples with WavLM"
            />
            <FeatureCard
              icon={Globe}
              title="Multi-Language"
              description="Support for 12+ languages with real-time translation"
            />
            <FeatureCard
              icon={Award}
              title="Analytics"
              description="AI-powered insights with sentiment analysis and predictions"
            />
          </div>
        </div>
      </section>

      {/* Technology Stack */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-6xl">
          <div className="mb-12 text-center">
            <h2 className="mb-4 text-4xl font-black text-zinc-900 dark:text-zinc-100">
              Built on Modern Technology
            </h2>
            <p className="mx-auto max-w-2xl text-lg text-zinc-600 dark:text-zinc-400">
              We use the latest technologies to deliver a fast, reliable, and scalable platform.
            </p>
          </div>

          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            <TechCard title="PersonaPlex-7B" description="NVIDIA's speech-to-speech AI model" />
            <TechCard title="FastAPI" description="High-performance Python backend" />
            <TechCard title="React + TypeScript" description="Type-safe frontend framework" />
            <TechCard title="PostgreSQL" description="Reliable data persistence" />
            <TechCard title="Redis" description="High-speed caching layer" />
            <TechCard title="WebSocket" description="Real-time bidirectional communication" />
            <TechCard title="Docker + K8s" description="Container orchestration" />
            <TechCard title="Prometheus" description="Metrics and monitoring" />
          </div>
        </div>
      </section>

      {/* Team Section */}
      <section className="border-t border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-6xl text-center">
          <h2 className="mb-4 text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Built by Developers, for Developers
          </h2>
          <p className="mx-auto mb-12 max-w-2xl text-lg text-zinc-600 dark:text-zinc-400">
            Our team combines expertise in AI, distributed systems, and developer experience 
            to create the best voice AI platform.
          </p>

          <div className="grid gap-8 md:grid-cols-3">
            <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-8 dark:border-zinc-800 dark:bg-zinc-900">
              <div className="mb-4 text-4xl font-black text-brand">10+</div>
              <div className="text-sm font-bold text-zinc-900 dark:text-zinc-100">Years Combined Experience</div>
              <div className="mt-2 text-xs text-zinc-500">In AI and distributed systems</div>
            </div>
            
            <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-8 dark:border-zinc-800 dark:bg-zinc-900">
              <div className="mb-4 text-4xl font-black text-brand">99.9%</div>
              <div className="text-sm font-bold text-zinc-900 dark:text-zinc-100">Uptime SLA</div>
              <div className="mt-2 text-xs text-zinc-500">Enterprise-grade reliability</div>
            </div>
            
            <div className="rounded-2xl border border-zinc-200 bg-zinc-50 p-8 dark:border-zinc-800 dark:bg-zinc-900">
              <div className="mb-4 text-4xl font-black text-brand">24/7</div>
              <div className="text-sm font-bold text-zinc-900 dark:text-zinc-100">Support</div>
              <div className="mt-2 text-xs text-zinc-500">Always here to help</div>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-4xl text-center">
          <h2 className="mb-6 text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Ready to Get Started?
          </h2>
          <p className="mb-8 text-xl text-zinc-600 dark:text-zinc-400">
            Join developers building the next generation of voice-first applications.
          </p>
          <div className="flex flex-wrap justify-center gap-4">
            <button className="rounded-xl bg-brand px-8 py-4 font-bold text-white shadow-lg shadow-brand/30 transition-all hover:bg-brand/90 hover:shadow-xl">
              Start Building
            </button>
            <button className="rounded-xl border-2 border-zinc-200 bg-white px-8 py-4 font-bold text-zinc-900 transition-all hover:border-brand hover:bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100">
              View Documentation
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

function ValueCard({ icon: Icon, title, description }: { 
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
}): JSX.Element {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-brand/10 text-brand">
        <Icon className="h-6 w-6" />
      </div>
      <h3 className="mb-2 text-lg font-bold text-zinc-900 dark:text-zinc-100">{title}</h3>
      <p className="text-sm text-zinc-600 dark:text-zinc-400">{description}</p>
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
      <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-lg bg-brand/10 text-brand transition-transform group-hover:scale-110">
        <Icon className="h-5 w-5" />
      </div>
      <h3 className="mb-2 font-bold text-zinc-900 dark:text-zinc-100">{title}</h3>
      <p className="text-sm text-zinc-600 dark:text-zinc-400">{description}</p>
    </div>
  );
}

function TechCard({ title, description }: { title: string; description: string }): JSX.Element {
  return (
    <div className="rounded-xl border border-zinc-200 bg-white p-4 text-center dark:border-zinc-800 dark:bg-zinc-900">
      <div className="mb-2 font-mono text-sm font-bold text-brand">{title}</div>
      <div className="text-xs text-zinc-500">{description}</div>
    </div>
  );
}
