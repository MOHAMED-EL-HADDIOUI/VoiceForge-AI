import { useState } from "react";
import { Search, Book, MessageSquare, Video, Code, Zap, HelpCircle, ChevronRight } from "lucide-react";

const categories = [
  {
    id: "getting-started",
    name: "Getting Started",
    icon: Zap,
    articles: [
      { title: "Quick Start Guide", description: "Get up and running in 5 minutes" },
      { title: "Authentication Setup", description: "Configure API keys and authentication" },
      { title: "First API Call", description: "Make your first voice AI request" },
      { title: "Understanding Pricing", description: "Learn about our pricing model" },
    ],
  },
  {
    id: "api-reference",
    name: "API Reference",
    icon: Code,
    articles: [
      { title: "REST API Overview", description: "Complete REST API documentation" },
      { title: "WebSocket Streaming", description: "Real-time streaming guide" },
      { title: "Voice Cloning API", description: "Create custom voice profiles" },
      { title: "Error Handling", description: "Handle errors gracefully" },
    ],
  },
  {
    id: "tutorials",
    name: "Tutorials",
    icon: Video,
    articles: [
      { title: "Building a Voice Assistant", description: "Step-by-step tutorial" },
      { title: "Integrating with React", description: "Frontend integration guide" },
      { title: "Voice Cloning Workflow", description: "Create custom voices" },
      { title: "Multi-language Support", description: "Add translation features" },
    ],
  },
  {
    id: "best-practices",
    name: "Best Practices",
    icon: Book,
    articles: [
      { title: "Optimizing Latency", description: "Reduce response times" },
      { title: "Cost Optimization", description: "Minimize API costs" },
      { title: "Security Guidelines", description: "Keep your app secure" },
      { title: "Rate Limiting", description: "Handle rate limits effectively" },
    ],
  },
];

const faqs = [
  {
    question: "How do I get started with VoiceForge AI?",
    answer: "Sign up for a free account, get your API key, and make your first API call. Check our Quick Start Guide for detailed instructions.",
  },
  {
    question: "What voice models are available?",
    answer: "We offer PersonaPlex-7B for speech-to-speech, plus various TTS and ASR models. Professional plans include access to all models.",
  },
  {
    question: "How does voice cloning work?",
    answer: "Upload 5-10 minutes of audio samples, and our AI will create a custom voice profile. The process takes about 10-15 minutes.",
  },
  {
    question: "What's the API rate limit?",
    answer: "Rate limits vary by plan: Starter (10 req/min), Professional (100 req/min), Enterprise (custom). Contact us for higher limits.",
  },
  {
    question: "Do you support multiple languages?",
    answer: "Yes! We support 12+ languages including English, Spanish, French, German, Chinese, Japanese, and more.",
  },
  {
    question: "How is billing calculated?",
    answer: "Billing is based on API calls per month. Each voice interaction counts as one call. Check our Pricing page for details.",
  },
];

export default function HelpPage(): JSX.Element {
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="pointer-events-none absolute -right-20 -top-20 h-96 w-96 rounded-full bg-brand/5 blur-3xl" />
        
        <div className="relative z-10 mx-auto max-w-4xl text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <HelpCircle className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">Help Center</span>
          </div>
          
          <h1 className="mb-6 text-5xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            How can we{" "}
            <span className="bg-gradient-to-r from-brand to-purple-500 bg-clip-text text-transparent">
              help you?
            </span>
          </h1>
          
          <p className="mx-auto mb-8 max-w-2xl text-xl text-zinc-600 dark:text-zinc-400">
            Search our knowledge base or browse categories to find answers.
          </p>

          {/* Search Bar */}
          <div className="relative mx-auto max-w-2xl">
            <Search className="absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search for help articles..."
              className="w-full rounded-2xl border border-zinc-200 bg-white py-4 pl-12 pr-4 text-zinc-900 shadow-lg focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100"
            />
          </div>
        </div>
      </section>

      {/* Categories */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-6xl">
          <h2 className="mb-8 text-3xl font-black text-zinc-900 dark:text-zinc-100">
            Browse by Category
          </h2>

          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-4">
            {categories.map((category) => (
              <button
                key={category.id}
                onClick={() => setSelectedCategory(category.id)}
                className="group rounded-2xl border border-zinc-200 bg-white p-6 text-left transition-all hover:border-brand hover:shadow-lg dark:border-zinc-800 dark:bg-zinc-900"
              >
                <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-brand/10 text-brand transition-transform group-hover:scale-110">
                  <category.icon className="h-6 w-6" />
                </div>
                <h3 className="mb-2 font-bold text-zinc-900 dark:text-zinc-100">
                  {category.name}
                </h3>
                <p className="text-sm text-zinc-500">
                  {category.articles.length} articles
                </p>
              </button>
            ))}
          </div>

          {/* Articles */}
          {selectedCategory && (
            <div className="mt-12">
              <h3 className="mb-6 text-2xl font-black text-zinc-900 dark:text-zinc-100">
                {categories.find((c) => c.id === selectedCategory)?.name}
              </h3>
              <div className="space-y-4">
                {categories
                  .find((c) => c.id === selectedCategory)
                  ?.articles.map((article, index) => (
                    <button
                      key={index}
                      className="flex w-full items-center justify-between rounded-xl border border-zinc-200 bg-white p-4 text-left transition-all hover:border-brand hover:shadow-md dark:border-zinc-800 dark:bg-zinc-900"
                    >
                      <div>
                        <h4 className="mb-1 font-bold text-zinc-900 dark:text-zinc-100">
                          {article.title}
                        </h4>
                        <p className="text-sm text-zinc-500">{article.description}</p>
                      </div>
                      <ChevronRight className="h-5 w-5 text-zinc-400" />
                    </button>
                  ))}
              </div>
            </div>
          )}
        </div>
      </section>

      {/* FAQs */}
      <section className="border-t border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-4xl">
          <h2 className="mb-12 text-center text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Frequently Asked Questions
          </h2>

          <div className="space-y-4">
            {faqs.map((faq, index) => (
              <FAQItem key={index} question={faq.question} answer={faq.answer} />
            ))}
          </div>
        </div>
      </section>

      {/* Contact Support */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-4xl text-center">
          <MessageSquare className="mx-auto mb-6 h-16 w-16 text-brand" />
          <h2 className="mb-4 text-3xl font-black text-zinc-900 dark:text-zinc-100">
            Still need help?
          </h2>
          <p className="mb-8 text-lg text-zinc-600 dark:text-zinc-400">
            Our support team is here to help you succeed.
          </p>
          <div className="flex flex-wrap justify-center gap-4">
            <button className="rounded-xl bg-brand px-8 py-4 font-bold text-white shadow-lg shadow-brand/30 transition-all hover:bg-brand/90">
              Contact Support
            </button>
            <button className="rounded-xl border-2 border-zinc-200 bg-white px-8 py-4 font-bold text-zinc-900 transition-all hover:border-brand dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100">
              Join Community
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}

function FAQItem({ question, answer }: { question: string; answer: string }): JSX.Element {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rounded-2xl border border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex w-full items-center justify-between p-6 text-left"
      >
        <span className="font-bold text-zinc-900 dark:text-zinc-100">{question}</span>
        <ChevronRight
          className={`h-5 w-5 text-zinc-400 transition-transform ${isOpen ? "rotate-90" : ""}`}
        />
      </button>
      {isOpen && (
        <div className="border-t border-zinc-200 px-6 py-4 dark:border-zinc-800">
          <p className="text-sm text-zinc-600 dark:text-zinc-400">{answer}</p>
        </div>
      )}
    </div>
  );
}
