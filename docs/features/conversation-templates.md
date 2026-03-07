# Conversation Templates

Pre-built conversation templates for common use cases.

## Overview

Conversation templates provide ready-to-use configurations for different voice AI scenarios, including system prompts, starter messages, and voice settings.

## Built-in Templates

### Customer Support Agent
Professional customer service assistant.

**Features:**
- Friendly and helpful tone
- Problem-solving focus
- Empathetic responses

**Use Cases:**
- Help desk
- Technical support
- General inquiries

### Sales Assistant
Engaging sales and product expert.

**Features:**
- Enthusiastic tone
- Product knowledge
- Persuasive communication

**Use Cases:**
- E-commerce
- Product demos
- Lead qualification

### Technical Expert
Knowledgeable technical support specialist.

**Features:**
- Clear explanations
- Step-by-step guidance
- Technical accuracy

**Use Cases:**
- IT support
- Software troubleshooting
- Technical documentation

### Language Tutor
Patient language learning assistant.

**Features:**
- Encouraging feedback
- Pronunciation help
- Grammar correction

**Use Cases:**
- Language learning
- Pronunciation practice
- Conversation practice

### Meeting Assistant
Professional meeting facilitator.

**Features:**
- Agenda management
- Note-taking
- Action item tracking

**Use Cases:**
- Team meetings
- Client calls
- Workshops

### Creative Writing Partner
Imaginative storytelling assistant.

**Features:**
- Creative suggestions
- Character development
- Plot brainstorming

**Use Cases:**
- Content creation
- Storytelling
- Creative writing

## API Usage

### List Templates
```bash
GET /v1/templates
GET /v1/templates?category=support
```

Response:
```json
{
  "count": 6,
  "templates": [
    {
      "template_id": "customer-support",
      "name": "Customer Support Agent",
      "description": "Helpful customer service assistant",
      "category": "support",
      "system_prompt": "You are a friendly and professional customer support agent...",
      "starter_messages": [
        "Hello! How can I help you today?",
        "Welcome! What can I assist you with?"
      ],
      "suggested_responses": [
        "Can you tell me more about that?",
        "Let me look into that for you."
      ],
      "voice_settings": {
        "speed": 1.0,
        "pitch": 1.0
      },
      "model_preferences": {
        "conversation": "personaplex-7b-v1"
      }
    }
  ]
}
```

### Get Template
```bash
GET /v1/templates/{template_id}
```

### Create Custom Template
```bash
POST /v1/templates
{
  "name": "My Custom Assistant",
  "description": "Specialized assistant for my use case",
  "category": "custom",
  "system_prompt": "You are a specialized assistant...",
  "starter_messages": ["Hello!", "How can I help?"],
  "suggested_responses": ["Tell me more", "I understand"],
  "voice_settings": {"speed": 1.0, "pitch": 1.0},
  "model_preferences": {"conversation": "personaplex-7b-v1"},
  "is_public": false
}
```

### Delete Template
```bash
DELETE /v1/templates/{template_id}?owner=user@example.com
```

## Template Categories

- **Support**: Customer service and help desk
- **Sales**: Sales and marketing
- **Technical**: Technical support and IT
- **Education**: Teaching and training
- **Productivity**: Work and organization
- **Creative**: Content creation and writing
- **Healthcare**: Medical and wellness
- **Finance**: Financial services

## Integration Example

```typescript
// Load and use a template
const loadTemplate = async (templateId: string) => {
  const response = await fetch(
    `http://localhost:8800/v1/templates/${templateId}`
  );
  const template = await response.json();
  
  // Apply template to conversation
  return {
    systemPrompt: template.system_prompt,
    starterMessage: template.starter_messages[0],
    voiceSettings: template.voice_settings,
    modelPreferences: template.model_preferences,
  };
};

// Use in conversation
const config = await loadTemplate('customer-support');
const conversation = await startConversation({
  systemPrompt: config.systemPrompt,
  initialMessage: config.starterMessage,
  ...config.voiceSettings,
});
```

## Custom Template Best Practices

1. **Clear System Prompts**: Define role and behavior explicitly
2. **Relevant Starters**: Provide contextual opening messages
3. **Helpful Suggestions**: Include common response patterns
4. **Appropriate Voice**: Match voice settings to use case
5. **Test Thoroughly**: Validate template behavior

## Template Variables

Templates support dynamic variables:

```json
{
  "system_prompt": "You are a {{role}} assistant for {{company}}. Help users with {{task}}.",
  "metadata": {
    "variables": {
      "role": "customer support",
      "company": "Acme Corp",
      "task": "product questions"
    }
  }
}
```

## Use Cases

- **Rapid Prototyping**: Quick conversation setup
- **Consistency**: Standardized interactions
- **Best Practices**: Pre-configured optimal settings
- **Onboarding**: Easy starting point for new users
- **A/B Testing**: Compare different approaches
- **Multi-tenant**: Per-customer customization
