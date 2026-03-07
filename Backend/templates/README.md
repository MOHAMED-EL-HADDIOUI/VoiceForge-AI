# Templates

VoiceForge templates service provides conversation templates for different use cases like customer support, sales, and more.

## Endpoints

- `GET /health/live`
- `GET /health/ready`
- `GET /metrics` (Prometheus text format)
- `GET /v1/templates` - List templates with optional category filter
- `GET /v1/templates/categories` - List available categories
- `GET /v1/templates/{template_id}` - Get template details
- `POST /v1/templates` - Create a new template
- `DELETE /v1/templates/{template_id}` - Delete a template

## Template Categories

- **support** - Customer support templates
- **sales** - Sales and marketing templates
- **assistant** - Virtual assistant templates
- **custom** - User-created templates

## Template Structure

```json
{
  "template_id": "customer-support",
  "name": "Customer Support",
  "description": "Template for customer support conversations",
  "category": "support",
  "system_prompt": "You are a helpful customer support agent...",
  "voice_settings": {
    "speed": 1.0,
    "pitch": 1.0
  }
}
```

## Configuration

- `VOICEFORGE_TEMPLATES_PORT` - Service port (default: 8800)
- `VOICEFORGE_TEMPLATES_LOG_LEVEL` - Logging level
- `VOICEFORGE_TEMPLATES_DATABASE_URL` - PostgreSQL connection string

## Storage

- PostgreSQL for template persistence
- SQLite fallback for local development
