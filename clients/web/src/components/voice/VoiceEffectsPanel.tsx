import { useState } from 'react';
import { Volume2, Zap } from 'lucide-react';

interface Effect {
  type: string;
  enabled: boolean;
  params: Record<string, number>;
}

export function VoiceEffectsPanel() {
  const [effects, setEffects] = useState<Effect[]>([
    {
      type: 'pitch_shift',
      enabled: false,
      params: { semitones: 0 },
    },
    {
      type: 'speed_change',
      enabled: false,
      params: { speed: 1.0 },
    },
    {
      type: 'reverb',
      enabled: false,
      params: { room_size: 0.5, damping: 0.5 },
    },
    {
      type: 'echo',
      enabled: false,
      params: { delay_ms: 300, decay: 0.5 },
    },
  ]);

  const toggleEffect = (index: number) => {
    setEffects(prev =>
      prev.map((effect, i) =>
        i === index ? { ...effect, enabled: !effect.enabled } : effect
      )
    );
  };

  const updateParam = (effectIndex: number, param: string, value: number) => {
    setEffects(prev =>
      prev.map((effect, i) =>
        i === effectIndex
          ? { ...effect, params: { ...effect.params, [param]: value } }
          : effect
      )
    );
  };

  return (
    <div className="bg-white dark:bg-gray-800 rounded-lg shadow-md p-6">
      <div className="flex items-center gap-2 mb-6">
        <Zap className="w-5 h-5 text-purple-600" />
        <h3 className="text-lg font-semibold text-gray-900 dark:text-white">
          Voice Effects
        </h3>
      </div>

      <div className="space-y-4">
        {effects.map((effect, index) => (
          <div
            key={effect.type}
            className={`p-4 rounded-lg border-2 transition-all ${
              effect.enabled
                ? 'border-purple-500 bg-purple-50 dark:bg-purple-900/20'
                : 'border-gray-200 dark:border-gray-700'
            }`}
          >
            <div className="flex items-center justify-between mb-3">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={effect.enabled}
                  onChange={() => toggleEffect(index)}
                  className="w-4 h-4 text-purple-600 rounded focus:ring-purple-500"
                />
                <span className="font-medium text-gray-900 dark:text-white capitalize">
                  {effect.type.replace('_', ' ')}
                </span>
              </label>
            </div>

            {effect.enabled && (
              <div className="space-y-3 pl-6">
                {Object.entries(effect.params).map(([param, value]) => (
                  <div key={param}>
                    <div className="flex items-center justify-between mb-1">
                      <label className="text-sm text-gray-600 dark:text-gray-400 capitalize">
                        {param.replace('_', ' ')}
                      </label>
                      <span className="text-sm font-medium text-gray-900 dark:text-white">
                        {value}
                      </span>
                    </div>
                    <input
                      type="range"
                      min={param === 'semitones' ? -12 : param.includes('ms') ? 50 : 0}
                      max={param === 'semitones' ? 12 : param.includes('ms') ? 1000 : param === 'speed' ? 2 : 1}
                      step={param.includes('ms') ? 10 : 0.1}
                      value={value}
                      onChange={(e) => updateParam(index, param, parseFloat(e.target.value))}
                      className="w-full h-2 bg-gray-200 rounded-lg appearance-none cursor-pointer dark:bg-gray-700"
                    />
                  </div>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <button className="w-full mt-6 px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white rounded-lg font-medium transition-colors flex items-center justify-center gap-2">
        <Volume2 className="w-4 h-4" />
        Apply Effects
      </button>
    </div>
  );
}
