import { useState } from "react";
import { Mail, MessageSquare, Phone, MapPin, Send, CheckCircle2 } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function ContactPage(): JSX.Element {
  const [formData, setFormData] = useState({
    name: "",
    email: "",
    subject: "",
    message: "",
  });
  const [submitted, setSubmitted] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    
    // Simulate API call
    await new Promise((resolve) => setTimeout(resolve, 1000));
    
    setSubmitted(true);
    setLoading(false);
    setFormData({ name: "", email: "", subject: "", message: "" });
    
    setTimeout(() => setSubmitted(false), 5000);
  };

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setFormData((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  return (
    <div className="min-h-screen bg-zinc-50 dark:bg-zinc-950">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-20 dark:border-zinc-800 dark:bg-zinc-900">
        <div className="pointer-events-none absolute -right-20 -top-20 h-96 w-96 rounded-full bg-brand/5 blur-3xl" />
        
        <div className="relative z-10 mx-auto max-w-4xl text-center">
          <div className="mb-6 inline-flex items-center gap-2 rounded-full bg-brand/10 px-4 py-2">
            <MessageSquare className="h-4 w-4 text-brand" />
            <span className="text-sm font-bold text-brand">Get in Touch</span>
          </div>
          
          <h1 className="mb-6 text-5xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            Contact{" "}
            <span className="bg-gradient-to-r from-brand to-purple-500 bg-clip-text text-transparent">
              Our Team
            </span>
          </h1>
          
          <p className="mx-auto max-w-2xl text-xl text-zinc-600 dark:text-zinc-400">
            Have questions about VoiceForge AI? We're here to help. Reach out to our team 
            and we'll get back to you as soon as possible.
          </p>
        </div>
      </section>

      <section className="px-8 py-20">
        <div className="mx-auto max-w-6xl">
          <div className="grid gap-12 lg:grid-cols-2">
            {/* Contact Form */}
            <div>
              <h2 className="mb-6 text-3xl font-black text-zinc-900 dark:text-zinc-100">
                Send Us a Message
              </h2>
              
              {submitted ? (
                <div className="rounded-2xl border border-emerald-200 bg-emerald-50 p-8 dark:border-emerald-800 dark:bg-emerald-900/20">
                  <div className="flex items-center gap-3 text-emerald-600 dark:text-emerald-400">
                    <CheckCircle2 className="h-6 w-6" />
                    <div>
                      <p className="font-bold">Message sent successfully!</p>
                      <p className="text-sm">We'll get back to you within 24 hours.</p>
                    </div>
                  </div>
                </div>
              ) : (
                <form onSubmit={handleSubmit} className="space-y-6">
                  <div>
                    <label className="mb-2 block text-sm font-bold text-zinc-700 dark:text-zinc-300">
                      Name
                    </label>
                    <input
                      type="text"
                      name="name"
                      value={formData.name}
                      onChange={handleChange}
                      required
                      className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-zinc-900 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100"
                      placeholder="Your name"
                    />
                  </div>

                  
                  <div>
                    <label className="mb-2 block text-sm font-bold text-zinc-700 dark:text-zinc-300">
                      Email
                    </label>
                    <input
                      type="email"
                      name="email"
                      value={formData.email}
                      onChange={handleChange}
                      required
                      className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-zinc-900 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100"
                      placeholder="your@email.com"
                    />
                  </div>
                  
                  <div>
                    <label className="mb-2 block text-sm font-bold text-zinc-700 dark:text-zinc-300">
                      Subject
                    </label>
                    <input
                      type="text"
                      name="subject"
                      value={formData.subject}
                      onChange={handleChange}
                      required
                      className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-zinc-900 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100"
                      placeholder="How can we help?"
                    />
                  </div>
                  
                  <div>
                    <label className="mb-2 block text-sm font-bold text-zinc-700 dark:text-zinc-300">
                      Message
                    </label>
                    <textarea
                      name="message"
                      value={formData.message}
                      onChange={handleChange}
                      required
                      rows={6}
                      className="w-full rounded-xl border border-zinc-200 bg-white px-4 py-3 text-zinc-900 focus:border-brand focus:outline-none focus:ring-2 focus:ring-brand/20 dark:border-zinc-800 dark:bg-zinc-900 dark:text-zinc-100"
                      placeholder="Tell us more about your inquiry..."
                    />
                  </div>
                  
                  <Button
                    type="submit"
                    disabled={loading}
                    className="w-full rounded-xl bg-brand px-8 py-4 font-bold text-white shadow-lg shadow-brand/30 transition-all hover:bg-brand/90 hover:shadow-xl disabled:opacity-50"
                  >
                    {loading ? (
                      "Sending..."
                    ) : (
                      <>
                        <Send className="mr-2 h-4 w-4" />
                        Send Message
                      </>
                    )}
                  </Button>
                </form>
              )}
            </div>

            {/* Contact Info */}
            <div className="space-y-8">
              <div>
                <h2 className="mb-6 text-3xl font-black text-zinc-900 dark:text-zinc-100">
                  Other Ways to Reach Us
                </h2>
                <p className="text-zinc-600 dark:text-zinc-400">
                  Choose the method that works best for you. We're available through multiple channels.
                </p>
              </div>

              <div className="space-y-4">
                <ContactCard
                  icon={Mail}
                  title="Email"
                  content="support@voiceforge.ai"
                  description="We'll respond within 24 hours"
                />
                
                <ContactCard
                  icon={MessageSquare}
                  title="Live Chat"
                  content="Available 24/7"
                  description="Get instant help from our team"
                />
                
                <ContactCard
                  icon={Phone}
                  title="Phone"
                  content="+1 (555) 123-4567"
                  description="Mon-Fri, 9am-6pm EST"
                />
                
                <ContactCard
                  icon={MapPin}
                  title="Office"
                  content="San Francisco, CA"
                  description="123 AI Street, Suite 100"
                />
              </div>

              <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
                <h3 className="mb-4 font-bold text-zinc-900 dark:text-zinc-100">
                  Enterprise Support
                </h3>
                <p className="mb-4 text-sm text-zinc-600 dark:text-zinc-400">
                  Need dedicated support for your organization? Contact our enterprise team 
                  for custom SLAs and priority assistance.
                </p>
                <Button variant="outline" className="w-full">
                  Contact Enterprise Sales
                </Button>
              </div>
            </div>
          </div>
        </div>
      </section>
    </div>
  );
}

function ContactCard({ icon: Icon, title, content, description }: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  content: string;
  description: string;
}): JSX.Element {
  return (
    <div className="rounded-2xl border border-zinc-200 bg-white p-6 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="flex items-start gap-4">
        <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-brand/10 text-brand">
          <Icon className="h-6 w-6" />
        </div>
        <div>
          <h3 className="mb-1 font-bold text-zinc-900 dark:text-zinc-100">{title}</h3>
          <p className="mb-1 text-sm font-medium text-brand">{content}</p>
          <p className="text-xs text-zinc-500">{description}</p>
        </div>
      </div>
    </div>
  );
}
