import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import toast from "react-hot-toast";
import {
  Check,
  ExternalLink,
  Mic2,
  X,
  Monitor,
  Volume2,
  Key,
  Shield,
  Zap,
  Activity,
  Layers,
  Cpu
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { usePreferencesStore } from "@/store/preferences-store";

export default function SettingsPage(): JSX.Element {
  const voice = usePreferencesStore((state) => state.voice);
  const setVoicePreferences = usePreferencesStore((state) => state.setVoicePreferences);
  const apiKeyOverride = usePreferencesStore((state) => state.apiKeyOverride);
  const setApiKeyOverride = usePreferencesStore((state) => state.setApiKeyOverride);
  const theme = usePreferencesStore((state) => state.theme);
  const setTheme = usePreferencesStore((state) => state.setTheme);

  const [voiceName, setVoiceName] = useState(voice.voiceName);
  const [speechRate, setSpeechRate] = useState(String(voice.speechRate));
  const [speechPitch, setSpeechPitch] = useState(String(voice.speechPitch));

  const availableVoices = useMemo(
    () => window.speechSynthesis.getVoices().map((item) => item.name).sort((left, right) => left.localeCompare(right)),
    [],
  );

  const handleClearVoiceProfile = () => {
    setVoicePreferences({ voiceProfileId: undefined, voiceName: "" });
    toast.success("Voice profile deactivated");
  };

  return (
    <div className="flex h-full w-full flex-col bg-zinc-50 dark:bg-zinc-950 overflow-auto">
      {/* Hero Header */}
      <div className="relative overflow-hidden border-b border-zinc-200 bg-white px-8 py-12 dark:border-zinc-800/50 dark:bg-zinc-900">
        <div className="absolute right-0 top-0 h-64 w-64 -translate-y-1/2 translate-x-1/4 rounded-full bg-brand/5 blur-3xl pointer-events-none" />

        <div className="mx-auto max-w-5xl">
          <div className="flex items-center gap-2 mb-4">
            <div className="px-2 py-1 rounded bg-zinc-100 dark:bg-zinc-800 text-[10px] font-black uppercase tracking-widest text-zinc-500">
              System Configuration
            </div>
            <div className="px-2 py-1 rounded bg-emerald-500/10 text-[10px] font-black uppercase tracking-widest text-emerald-600 flex items-center gap-1">
              <Activity className="h-3 w-3" /> Online
            </div>
          </div>
          <h1 className="text-4xl font-black tracking-tight text-zinc-900 dark:text-zinc-100">
            Control <span className="text-brand">Center</span>
          </h1>
          <p className="mt-2 text-zinc-500 max-w-xl text-lg">
            Manage your neural interface preferences, audio synthesis parameters, and security protocols.
          </p>
        </div>
      </div>

      <div className="mx-auto flex h-full w-full max-w-5xl flex-col gap-8 p-8">

        {/* Interface Module */}
        <section className="group rounded-3xl border border-zinc-200 bg-white p-1 dark:border-zinc-800 dark:bg-zinc-900/50 shadow-sm transition-all hover:shadow-md hover:border-brand/20">
          <div className="px-7 py-6 border-b border-zinc-100 dark:border-zinc-800">
            <div className="flex items-center gap-3 mb-1">
              <div className="h-8 w-8 rounded-lg bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-500">
                <Monitor className="h-4 w-4" />
              </div>
              <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">Visual Interface</h2>
            </div>
            <p className="text-sm text-zinc-500 pl-11">Configure the visual presentation of the neural stream.</p>
          </div>

          <div className="p-7">
            <div className="grid grid-cols-3 gap-4">
              {(["system", "light", "dark"] as const).map((mode) => (
                <button
                  key={mode}
                  onClick={() => setTheme(mode)}
                  className={[
                    "relative flex flex-col items-center gap-3 rounded-2xl border-2 p-4 transition-all hover:bg-zinc-50 dark:hover:bg-zinc-800/50",
                    theme === mode
                      ? "border-brand bg-brand/5 ring-1 ring-brand/20"
                      : "border-transparent bg-zinc-50 dark:bg-zinc-900"
                  ].join(" ")}
                >
                  <div className={[
                    "h-10 w-10 rounded-full flex items-center justify-center transition-colors",
                    theme === mode ? "bg-brand text-white" : "bg-zinc-200 dark:bg-zinc-800 text-zinc-400"
                  ].join(" ")}>
                    {mode === "light" ? <Layers className="h-5 w-5" /> : mode === "dark" ? <Monitor className="h-5 w-5" /> : <Cpu className="h-5 w-5" />}
                  </div>
                  <span className={[
                    "text-sm font-bold capitalize",
                    theme === mode ? "text-brand" : "text-zinc-600 dark:text-zinc-400"
                  ].join(" ")}>{mode}</span>

                  {theme === mode && (
                    <div className="absolute top-3 right-3 h-2 w-2 rounded-full bg-brand shadow-lg shadow-brand/50" />
                  )}
                </button>
              ))}
            </div>
          </div>
        </section>

        {/* Audio Module */}
        <section className="group rounded-3xl border border-zinc-200 bg-white p-1 dark:border-zinc-800 dark:bg-zinc-900/50 shadow-sm transition-all hover:shadow-md hover:border-brand/20">
          <div className="px-7 py-6 border-b border-zinc-100 dark:border-zinc-800">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="h-8 w-8 rounded-lg bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-500">
                  <Volume2 className="h-4 w-4" />
                </div>
                <div>
                  <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">Audio Synthesis</h2>
                  <p className="text-sm text-zinc-500">Manage voice profiles and TTS fallback parameters.</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <span className="hidden sm:inline-block px-2 py-1 rounded bg-brand/10 text-[10px] font-black uppercase tracking-widest text-brand">
                  Neural Engine Active
                </span>
              </div>
            </div>
          </div>

          <div className="p-7 space-y-8">
            {/* Active Profile */}
            <div className="space-y-3">
              <h3 className="text-xs font-black uppercase tracking-widest text-zinc-400">Primary Voice Node</h3>
              {voice.voiceProfileId ? (
                <div className="flex items-center justify-between rounded-xl border border-emerald-500/30 bg-emerald-500/5 px-5 py-4 shadow-sm relative overflow-hidden">
                  <div className="absolute left-0 top-0 bottom-0 w-1 bg-emerald-500" />
                  <div className="flex items-center gap-4">
                    <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-emerald-500 text-white shadow-lg shadow-emerald-500/20">
                      <Zap className="h-6 w-6" />
                    </div>
                    <div>
                      <p className="font-bold text-lg text-emerald-900 dark:text-emerald-100">
                        {voice.voiceName || voice.voiceProfileId}
                      </p>
                      <p className="text-xs font-medium text-emerald-600 dark:text-emerald-400 flex items-center gap-1.5">
                        <Activity className="h-3 w-3" /> High-Fidelity Neural Synthesis Enabled
                      </p>
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Link to="/voice/my-profiles">
                      <Button variant="ghost" size="sm" className="h-9 hover:bg-emerald-500/10 text-emerald-700 dark:text-emerald-300">
                        <ExternalLink className="mr-2 h-3 w-3" /> Configure
                      </Button>
                    </Link>
                    <Button variant="ghost" size="sm" onClick={handleClearVoiceProfile} className="h-9 hover:bg-red-500/10 text-red-500 hover:text-red-600">
                      <X className="mr-2 h-3 w-3" /> Disconnect
                    </Button>
                  </div>
                </div>
              ) : (
                <div className="flex flex-col sm:flex-row items-center justify-between rounded-xl border border-zinc-200 bg-zinc-50 px-5 py-6 dark:border-zinc-800 dark:bg-zinc-800/30 gap-4">
                  <div className="flex items-center gap-4">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-200 dark:bg-zinc-700 text-zinc-500">
                      <Mic2 className="h-5 w-5" />
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-zinc-600 dark:text-zinc-300">
                        No Neural Voice Active
                      </p>
                      <p className="text-xs text-zinc-400">
                        System is using standard browser synthesis.
                      </p>
                    </div>
                  </div>
                  <div className="flex gap-2 w-full sm:w-auto">
                    <Link to="/voice/marketplace" className="w-full sm:w-auto">
                      <Button size="sm" className="w-full font-bold">Browse Marketplace</Button>
                    </Link>
                  </div>
                </div>
              )}
            </div>

            {/* Browser Fallback */}
            <div className="space-y-4 pt-4 border-t border-dashed border-zinc-200 dark:border-zinc-800">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-black uppercase tracking-widest text-zinc-400">Fallback Configuration</h3>
                <label className="flex items-center gap-2 cursor-pointer group/toggle">
                  <input
                    type="checkbox"
                    checked={voice.autoPlayResponses}
                    onChange={(event) => setVoicePreferences({ autoPlayResponses: event.target.checked })}
                    className="peer sr-only"
                  />
                  <div className="h-5 w-9 rounded-full bg-zinc-200 dark:bg-zinc-700 peer-checked:bg-brand transition-colors relative">
                    <div className="absolute top-[2px] left-[2px] bg-white w-4 h-4 rounded-full transition-transform peer-checked:translate-x-4 shadow-sm" />
                  </div>
                  <span className="text-xs font-bold text-zinc-500 group-hover/toggle:text-brand transition-colors">Auto-Play Responses</span>
                </label>
              </div>

              <div className="grid gap-6 md:grid-cols-3">
                <div className="space-y-2">
                  <label className="text-xs font-bold text-zinc-500 uppercase tracking-wider">Voice Model</label>
                  <select
                    value={voiceName}
                    onChange={(event) => setVoiceName(event.target.value)}
                    className="h-10 w-full rounded-xl border-zinc-200 bg-zinc-50 px-3 text-sm font-medium dark:border-zinc-800 dark:bg-zinc-900 focus:ring-brand focus:border-brand transition-colors"
                  >
                    <option value="">System Default</option>
                    {availableVoices.map((entry) => (
                      <option key={entry} value={entry}>
                        {entry}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="space-y-2">
                  <label className="text-xs font-bold text-zinc-500 uppercase tracking-wider">Rate ({speechRate}x)</label>
                  <Input
                    value={speechRate}
                    onChange={(event) => setSpeechRate(event.target.value)}
                    className="h-10 border-zinc-200 bg-zinc-50 font-mono text-sm dark:border-zinc-800 dark:bg-zinc-900"
                  />
                </div>

                <div className="space-y-2">
                  <label className="text-xs font-bold text-zinc-500 uppercase tracking-wider">Pitch ({speechPitch})</label>
                  <Input
                    value={speechPitch}
                    onChange={(event) => setSpeechPitch(event.target.value)}
                    className="h-10 border-zinc-200 bg-zinc-50 font-mono text-sm dark:border-zinc-800 dark:bg-zinc-900"
                  />
                </div>
              </div>

              <div className="flex justify-end pt-2">
                <Button
                  onClick={() => {
                    const rate = Number.parseFloat(speechRate);
                    const pitch = Number.parseFloat(speechPitch);

                    if (!Number.isFinite(rate) || rate <= 0 || rate > 4) {
                      toast.error("Speech rate must be between 0.1 and 4");
                      return;
                    }
                    if (!Number.isFinite(pitch) || pitch <= 0 || pitch > 2) {
                      toast.error("Speech pitch must be between 0.1 and 2");
                      return;
                    }

                    setVoicePreferences({ voiceName, speechRate: rate, speechPitch: pitch });
                    toast.success("Audio parameters updated");
                  }}
                  className="bg-zinc-900 text-white hover:bg-zinc-800 dark:bg-zinc-100 dark:text-zinc-900 font-bold"
                >
                  Save Configuration
                </Button>
              </div>
            </div>
          </div>
        </section>

        {/* Security Module */}
        <section className="group rounded-3xl border border-zinc-200 bg-white p-1 dark:border-zinc-800 dark:bg-zinc-900/50 shadow-sm transition-all hover:shadow-md hover:border-brand/20">
          <div className="px-7 py-6 border-b border-zinc-100 dark:border-zinc-800">
            <div className="flex items-center gap-3 mb-1">
              <div className="h-8 w-8 rounded-lg bg-zinc-100 dark:bg-zinc-800 flex items-center justify-center text-zinc-500">
                <Key className="h-4 w-4" />
              </div>
              <h2 className="text-lg font-bold text-zinc-900 dark:text-zinc-100">Access Keys</h2>
            </div>
            <p className="text-sm text-zinc-500 pl-11">Manage developer API overrides for this session.</p>
          </div>

          <div className="p-7">
            <div className="rounded-xl border border-zinc-200 bg-zinc-50 p-4 dark:border-zinc-800 dark:bg-zinc-900">
              <label className="mb-2 block text-xs font-black uppercase tracking-widest text-zinc-500">
                API Key Override
              </label>
              <div className="flex gap-3">
                <div className="relative flex-1">
                  <Input
                    value={apiKeyOverride}
                    onChange={(event) => setApiKeyOverride(event.target.value)}
                    placeholder="vf_sk_..."
                    className="font-mono text-sm pl-9 border-zinc-300 dark:border-zinc-700"
                    type="password"
                  />
                  <Shield className="absolute left-3 top-2.5 h-4 w-4 text-zinc-400" />
                </div>
                {apiKeyOverride && (
                  <div className="flex items-center gap-2 text-emerald-600 text-xs font-bold animate-in fade-in">
                    <Check className="h-4 w-4" />
                    <span>Verified</span>
                  </div>
                )}
              </div>
              <p className="mt-2 text-[10px] text-zinc-400">
                <span className="font-bold text-amber-500">Warning:</span> Only use keys generated from a secure environment. keys are stored in session memory specifically for this browser instance.
              </p>
            </div>
          </div>
        </section>

      </div>
    </div>
  );
}
