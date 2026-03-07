import { FileText } from "lucide-react";

export default function TermsPage(): JSX.Element {
  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      <section className="border-b border-zinc-200 bg-white px-8 py-16 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-4xl">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <FileText className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">Legal</span>
          </div>
          <h1 className="mb-4 text-5xl font-black text-zinc-900 dark:text-zinc-100">
            Terms of Service
          </h1>
          <p className="text-zinc-600 dark:text-zinc-400">
            Last updated: March 4, 2026
          </p>
        </div>
      </section>

      <section className="px-8 py-16">
        <div className="prose prose-zinc mx-auto max-w-4xl dark:prose-invert">
          <h2>1. Acceptance of Terms</h2>
          <p>
            By accessing and using VoiceForge AI ("Service"), you accept and agree to be bound by the terms 
            and provision of this agreement. If you do not agree to these Terms of Service, please do not use our Service.
          </p>

          <h2>2. Use License</h2>
          <p>
            Permission is granted to temporarily access the Service for personal or commercial use. This is the grant 
            of a license, not a transfer of title, and under this license you may not:
          </p>
          <ul>
            <li>Modify or copy the materials</li>
            <li>Use the materials for any commercial purpose without proper licensing</li>
            <li>Attempt to decompile or reverse engineer any software contained in the Service</li>
            <li>Remove any copyright or other proprietary notations from the materials</li>
            <li>Transfer the materials to another person or "mirror" the materials on any other server</li>
          </ul>

          <h2>3. API Usage</h2>
          <p>
            Your use of the VoiceForge AI API is subject to rate limits and usage quotas based on your subscription plan. 
            Excessive use beyond your plan limits may result in service interruption or additional charges.
          </p>

          <h2>4. User Accounts</h2>
          <p>
            You are responsible for maintaining the confidentiality of your account and password. You agree to accept 
            responsibility for all activities that occur under your account.
          </p>

          <h2>5. Payment Terms</h2>
          <p>
            Subscription fees are billed in advance on a monthly or annual basis. All fees are non-refundable except 
            as required by law or as explicitly stated in our refund policy.
          </p>

          <h2>6. Intellectual Property</h2>
          <p>
            The Service and its original content, features, and functionality are owned by VoiceForge AI and are 
            protected by international copyright, trademark, patent, trade secret, and other intellectual property laws.
          </p>

          <h2>7. Termination</h2>
          <p>
            We may terminate or suspend your account and bar access to the Service immediately, without prior notice 
            or liability, under our sole discretion, for any reason whatsoever, including without limitation if you 
            breach the Terms.
          </p>

          <h2>8. Limitation of Liability</h2>
          <p>
            In no event shall VoiceForge AI, nor its directors, employees, partners, agents, suppliers, or affiliates, 
            be liable for any indirect, incidental, special, consequential or punitive damages, including without 
            limitation, loss of profits, data, use, goodwill, or other intangible losses.
          </p>

          <h2>9. Changes to Terms</h2>
          <p>
            We reserve the right to modify or replace these Terms at any time. We will provide notice of any material 
            changes by posting the new Terms on this page and updating the "Last updated" date.
          </p>

          <h2>10. Contact Us</h2>
          <p>
            If you have any questions about these Terms, please contact us at legal@voiceforge.ai
          </p>
        </div>
      </section>
    </div>
  );
}
