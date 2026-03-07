# Secrets Rotation

VoiceForge supports automated secret rotation using either AWS Secrets Manager or HashiCorp Vault.

Script:

- `scripts/security/rotate_secrets.py`

## AWS Secrets Manager

```bash
python scripts/security/rotate_secrets.py \
  --provider aws \
  --target voiceforge/prod/runtime \
  --region us-east-1
```

## HashiCorp Vault

```bash
python scripts/security/rotate_secrets.py \
  --provider vault \
  --target voiceforge/prod/runtime \
  --vault-url https://vault.internal:8200 \
  --vault-token "$VAULT_TOKEN"
```

## Rotation Policy

- rotate API keys and auth signing secrets every 30 days
- rotate immediately after security incidents
- validate new secret rollout in staging before production promotion
