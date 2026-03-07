import { Shield } from "lucide-react";

export default function PrivacyPage(): JSX.Element {
  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      <section className="border-b border-zinc-200 bg-white px-8 py-16 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="mx-auto max-w-4xl">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <Shield className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">Privacy</span>
          </div>
          <h1 className="mb-4 text-5xl font-black text-zinc-900 dark:text-zinc-100">
            Privacy Policy
          </h1>
          <p className="text-zinc-600 dark:text-zinc-400">
            Last updated: March 4, 2026
          </p>
        </div>
      </section>

      <section className="px-8 py-16">
        <div className="prose prose-zinc mx-auto max-w-4xl dark:prose-invert">
          <h2>1. Information We Collect</h2>
          <p>
            We collect information that you provide directly to us, including:
          </p>
          <ul>
            <li>Account information (name, email, password)</li>
            <li>Payment information (processed securely through Stripe)</li>
            <li>Voice data and audio samples you upload</li>
            <li>API usage data and logs</li>
            <li>Communication preferences</li>
          </ul>

          <h2>2. How We Use Your Information</h2>
          <p>
            We use the information we collect to:
          </p>
          <ul>
            <li>Provide, maintain, and improve our services</li>
            <li>Process transactions and send related information</li>
            <li>Send technical notices and support messages</li>
            <li>Respond to your comments and questions</li>
            <li>Monitor and analyze trends, usage, and activities</li>
            <li>Detect, prevent, and address technical issues</li>
          </ul>

          <h2>3. Data Storage and Security</h2>
          <p>
            We implement appropriate technical and organizational measures to protect your personal data:
          </p>
          <ul>
            <li>Encryption in transit (TLS 1.3) and at rest (AES-256)</li>
            <li>Regular security audits and penetration testing</li>
            <li>Access controls and authentication</li>
            <li>Secure data centers with SOC 2 Type II compliance</li>
            <li>Regular backups and disaster recovery procedures</li>
          </ul>

          <h2>4. Voice Data Processing</h2>
          <p>
            Voice data you provide is processed to deliver our services:
          </p>
          <ul>
            <li>Audio samples are used to create voice profiles</li>
            <li>Transcriptions are generated for conversation history</li>
            <li>Voice data is stored securely and encrypted</li>
            <li>You can delete your voice data at any time</li>
            <li>We do not sell or share your voice data with third parties</li>
          </ul>

          <h2>5. Data Retention</h2>
          <p>
            We retain your information for as long as your account is active or as needed to provide services. 
            You can request deletion of your data at any time through your account settings.
          </p>

          <h2>6. Your Rights</h2>
          <p>
            You have the right to:
          </p>
          <ul>
            <li>Access your personal data</li>
            <li>Correct inaccurate data</li>
            <li>Request deletion of your data</li>
            <li>Object to processing of your data</li>
            <li>Export your data in a portable format</li>
            <li>Withdraw consent at any time</li>
          </ul>

          <h2>7. GDPR Compliance</h2>
          <p>
            For users in the European Economic Area (EEA), we comply with GDPR requirements:
          </p>
          <ul>
            <li>Lawful basis for processing (consent, contract, legitimate interest)</li>
            <li>Data minimization and purpose limitation</li>
            <li>Right to be forgotten</li>
            <li>Data portability</li>
            <li>Privacy by design and default</li>
          </ul>

          <h2>8. CCPA Compliance</h2>
          <p>
            For California residents, we comply with CCPA requirements:
          </p>
          <ul>
            <li>Right to know what personal information is collected</li>
            <li>Right to delete personal information</li>
            <li>Right to opt-out of sale of personal information</li>
            <li>Right to non-discrimination for exercising privacy rights</li>
          </ul>

          <h2>9. Cookies and Tracking</h2>
          <p>
            We use cookies and similar tracking technologies to:
          </p>
          <ul>
            <li>Maintain your session and preferences</li>
            <li>Analyze usage patterns and improve our service</li>
            <li>Provide personalized content</li>
          </ul>
          <p>
            You can control cookies through your browser settings.
          </p>

          <h2>10. Third-Party Services</h2>
          <p>
            We use third-party services that may collect information:
          </p>
          <ul>
            <li>Stripe for payment processing</li>
            <li>AWS for cloud infrastructure</li>
            <li>Sentry for error tracking</li>
            <li>Google Analytics for usage analytics (anonymized)</li>
          </ul>

          <h2>11. International Data Transfers</h2>
          <p>
            Your information may be transferred to and processed in countries other than your own. 
            We ensure appropriate safeguards are in place for such transfers.
          </p>

          <h2>12. Children's Privacy</h2>
          <p>
            Our service is not intended for children under 13. We do not knowingly collect personal 
            information from children under 13.
          </p>

          <h2>13. Changes to This Policy</h2>
          <p>
            We may update this Privacy Policy from time to time. We will notify you of any material 
            changes by posting the new policy on this page and updating the "Last updated" date.
          </p>

          <h2>14. Contact Us</h2>
          <p>
            If you have questions about this Privacy Policy, please contact us at:
          </p>
          <ul>
            <li>Email: privacy@voiceforge.ai</li>
            <li>Address: 123 AI Street, Suite 100, San Francisco, CA 94105</li>
            <li>Data Protection Officer: dpo@voiceforge.ai</li>
          </ul>
        </div>
      </section>
    </div>
  );
}
