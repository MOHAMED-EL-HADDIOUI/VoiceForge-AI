/**
 * Centralized API exports
 * Single entry point for all API clients
 */

export * from './voiceEffects';
export * from './templates';
export * from './collaboration';
export * from './voiceCloning';
export * from './translation';
export * from './organizations';

// Re-export API instances for convenience
export { voiceEffectsAPI } from './voiceEffects';
export { templatesAPI } from './templates';
export { collaborationAPI } from './collaboration';
export { voiceCloningAPI } from './voiceCloning';
export { translationAPI } from './translation';
export { organizationsAPI } from './organizations';

/**
 * Health check all services
 */
export async function healthCheckAll(): Promise<Record<string, boolean>> {
  const { voiceEffectsAPI } = await import('./voiceEffects');
  const { templatesAPI } = await import('./templates');
  const { collaborationAPI } = await import('./collaboration');
  const { voiceCloningAPI } = await import('./voiceCloning');
  const { translationAPI } = await import('./translation');

  const [voiceEffects, templates, collaboration, voiceCloning, translation] =
    await Promise.all([
      voiceEffectsAPI.healthCheck(),
      templatesAPI.healthCheck(),
      collaborationAPI.healthCheck(),
      voiceCloningAPI.healthCheck(),
      translationAPI.healthCheck(),
    ]);

  return {
    voiceEffects,
    templates,
    collaboration,
    voiceCloning,
    translation,
  };
}
