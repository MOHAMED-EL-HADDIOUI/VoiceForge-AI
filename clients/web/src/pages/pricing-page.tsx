import { Check, Zap, HelpCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useState } from "react";

export default function PricingPage(): JSX.Element {
  const [billingCycle, setBillingCycle] = useState<"monthly" | "annual">("monthly");

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="pointer-events-none absolute -right-20 -top-20 h-96 w-96 rounded-full bg-brand/5 blur-3xl" />
        
        <div className="relative z-10 mx-auto max-w-4xl text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <Zap className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">Simple, Transparent Pricing</span>
          </div>
          
          <h1 className="mb-6 text-5xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            Choose the{" "}
            <span className="bg-gradient-to-r from-brand to-purple-500 bg-clip-text text-transparent">
              Perfect Plan
            </span>
          </h1>
          
          <p className="mx-auto mb-8 max-w-2xl text-xl text-zinc-600 dark:text-zinc-400">
            Start free, scale as you grow. No hidden fees, no surprises.
          </p>

          {/* Billing Toggle */}
          <div className="inline-flex items-center gap-3 rounded-full border border-zinc-200 bg-zinc-50 p-1 dark:border-zinc-800 dark:bg-zinc-900">
            <button
              onClick={() => setBillingCycle("monthly")}
              className={`rounded-full px-6 py-2 text-sm font-bold transition-all ${
                billingCycle === "monthly"
                  ? "bg-white text-zinc-900 shadow-sm dark:bg-zinc-800 dark:text-zinc-100"
                  : "text-zinc-500"
              }`}
            >
              Monthly
            </button>
            <button
              onClick={() => setBillingCycle("annual")}
              className={`rounded-full px-6 py-2 text-sm font-bold transition-all ${
                billingCycle === "annual"
                  ? "bg-white text-zinc-900 shadow-sm dark:bg-zinc-800 dark:text-zinc-100"
                  : "text-zinc-500"
              }`}
            >
              Annual
              <span className="ml-2 rounded-full bg-emerald-500 px-2 py-0.5 text-[10px] text-white">
                Save 20%
              </span>
            </button>
          </div>
        </div>
      </section>

      {/* Pricing Cards */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-7xl">
          <div className="grid gap-8 lg:grid-cols-3">

            {/* Starter Plan */}
            <PricingCard
              name="Starter"
              description="Perfect for trying out VoiceForge AI"
              price={billingCycle === "monthly" ? 0 : 0}
              period={billingCycle === "monthly" ? "/month" : "/year"}
              features={[
                "1,000 API calls/month",
                "Basic voice models",
                "Community support",
                "Standard latency",
                "Email support",
              ]}
              cta="Start Free"
              popular={false}
            />

            {/* Pro Plan */}
            <PricingCard
              name="Professional"
              description="For growing teams and applications"
              price={billingCycle === "monthly" ? 99 : 950}
              period={billingCycle === "monthly" ? "/month" : "/year"}
              features={[
                "100,000 API calls/month",
                "All voice models",
                "Priority support",
                "Low latency",
                "Custom voice cloning",
                "Advanced analytics",
                "Webhook integrations",
                "99.9% uptime SLA",
              ]}
              cta="Start Pro Trial"
              popular={true}
            />

            {/* Enterprise Plan */}
            <PricingCard
              name="Enterprise"
              description="For large-scale deployments"
              price={null}
              period="Custom"
              features={[
                "Unlimited API calls",
                "Dedicated infrastructure",
                "24/7 phone support",
                "Custom SLA",
                "On-premise deployment",
                "Custom model training",
                "Dedicated account manager",
                "Security audit",
              ]}
              cta="Contact Sales"
              popular={false}
            />
          </div>
        </div>
      </section>

      {/* Feature Comparison */}
      <section className="border-t border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-6xl">
          <h2 className="mb-12 text-center text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Compare Plans
          </h2>

          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr className="border-b border-zinc-200 dark:border-zinc-800">
                  <th className="pb-4 text-left text-sm font-bold text-zinc-900 dark:text-zinc-100">
                    Feature
                  </th>
                  <th className="pb-4 text-center text-sm font-bold text-zinc-900 dark:text-zinc-100">
                    Starter
                  </th>
                  <th className="pb-4 text-center text-sm font-bold text-zinc-900 dark:text-zinc-100">
                    Professional
                  </th>
                  <th className="pb-4 text-center text-sm font-bold text-zinc-900 dark:text-zinc-100">
                    Enterprise
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-200 dark:divide-zinc-800">
                <ComparisonRow
                  feature="API Calls"
                  starter="1,000/mo"
                  pro="100,000/mo"
                  enterprise="Unlimited"
                />
                <ComparisonRow
                  feature="Voice Models"
                  starter="Basic"
                  pro="All"
                  enterprise="All + Custom"
                />
                <ComparisonRow
                  feature="Support"
                  starter="Community"
                  pro="Priority"
                  enterprise="24/7 Dedicated"
                />
                <ComparisonRow
                  feature="Latency"
                  starter="Standard"
                  pro="Low"
                  enterprise="Ultra-low"
                />
                <ComparisonRow
                  feature="Voice Cloning"
                  starter={false}
                  pro={true}
                  enterprise={true}
                />
                <ComparisonRow
                  feature="Analytics"
                  starter="Basic"
                  pro="Advanced"
                  enterprise="Custom"
                />
                <ComparisonRow
                  feature="Webhooks"
                  starter={false}
                  pro={true}
                  enterprise={true}
                />
                <ComparisonRow
                  feature="SLA"
                  starter="Best effort"
                  pro="99.9%"
                  enterprise="Custom"
                />
              </tbody>
            </table>
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="px-8 py-20">
        <div className="mx-auto max-w-4xl">
          <h2 className="mb-12 text-center text-4xl font-black text-zinc-900 dark:text-zinc-100">
            Frequently Asked Questions
          </h2>

          <div className="space-y-6">
            <FAQItem
              question="Can I change plans later?"
              answer="Yes! You can upgrade or downgrade your plan at any time. Changes take effect immediately, and we'll prorate any charges."
            />
            <FAQItem
              question="What happens if I exceed my API limit?"
              answer="We'll notify you when you reach 80% of your limit. You can upgrade your plan or purchase additional API calls as needed."
            />
            <FAQItem
              question="Do you offer refunds?"
              answer="Yes, we offer a 30-day money-back guarantee for all paid plans. No questions asked."
            />
            <FAQItem
              question="Is there a free trial?"
              answer="The Starter plan is free forever. Professional plan includes a 14-day free trial with full access to all features."
            />
            <FAQItem
              question="What payment methods do you accept?"
              answer="We accept all major credit cards, PayPal, and wire transfers for Enterprise plans."
            />
          </div>
        </div>
      </section>
    </div>
  );
}

function PricingCard({
  name,
  description,
  price,
  period,
  features,
  cta,
  popular,
}: {
  name: string;
  description: string;
  price: number | null;
  period: string;
  features: string[];
  cta: string;
  popular: boolean;
}): JSX.Element {
  return (
    <div
      className={`relative rounded-3xl border p-8 ${
        popular
          ? "border-brand bg-gradient-to-br from-brand/5 to-purple-500/5 shadow-xl shadow-brand/10"
          : "border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900"
      }`}
    >
      {popular && (
        <div className="absolute -top-4 left-1/2 -translate-x-1/2">
          <div className="rounded-full bg-brand px-4 py-1 text-xs font-bold text-white shadow-lg">
            Most Popular
          </div>
        </div>
      )}

      <div className="mb-6">
        <h3 className="mb-2 text-2xl font-black text-zinc-900 dark:text-zinc-100">{name}</h3>
        <p className="text-sm text-zinc-600 dark:text-zinc-400">{description}</p>
      </div>

      <div className="mb-6">
        {price !== null ? (
          <div className="flex items-baseline gap-2">
            <span className="text-5xl font-black text-zinc-900 dark:text-zinc-100">${price}</span>
            <span className="text-zinc-500">{period}</span>
          </div>
        ) : (
          <div className="text-3xl font-black text-zinc-900 dark:text-zinc-100">{period}</div>
        )}
      </div>

      <Button
        className={`mb-8 w-full rounded-xl py-6 font-bold ${
          popular
            ? "bg-brand text-white shadow-lg shadow-brand/30 hover:bg-brand/90"
            : "border-2 border-zinc-200 bg-white text-zinc-900 hover:border-brand dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100"
        }`}
      >
        {cta}
      </Button>

      <div className="space-y-3">
        {features.map((feature, index) => (
          <div key={index} className="flex items-start gap-3">
            <Check className="h-5 w-5 shrink-0 text-emerald-500" />
            <span className="text-sm text-zinc-700 dark:text-zinc-300">{feature}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function ComparisonRow({
  feature,
  starter,
  pro,
  enterprise,
}: {
  feature: string;
  starter: string | boolean;
  pro: string | boolean;
  enterprise: string | boolean;
}): JSX.Element {
  const renderCell = (value: string | boolean) => {
    if (typeof value === "boolean") {
      return value ? (
        <Check className="mx-auto h-5 w-5 text-emerald-500" />
      ) : (
        <span className="text-zinc-300">—</span>
      );
    }
    return <span className="text-sm text-zinc-700 dark:text-zinc-300">{value}</span>;
  };

  return (
    <tr>
      <td className="py-4 text-sm font-medium text-zinc-900 dark:text-zinc-100">{feature}</td>
      <td className="py-4 text-center">{renderCell(starter)}</td>
      <td className="py-4 text-center">{renderCell(pro)}</td>
      <td className="py-4 text-center">{renderCell(enterprise)}</td>
    </tr>
  );
}

function FAQItem({ question, answer }: { question: string; answer: string }): JSX.Element {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="rounded-2xl border border-zinc-200 bg-white dark:border-zinc-800 dark:bg-zinc-900">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex w-full items-center justify-between p-6 text-left"
      >
        <span className="font-bold text-zinc-900 dark:text-zinc-100">{question}</span>
        <HelpCircle
          className={`h-5 w-5 text-zinc-400 transition-transform ${isOpen ? "rotate-180" : ""}`}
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
