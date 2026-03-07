"""
Unit tests for templates service
"""
import pytest
from fastapi.testclient import TestClient

from voiceforge_templates.main import create_app, TemplatesSettings


@pytest.fixture
def client():
    settings = TemplatesSettings(log_level="ERROR")
    app = create_app(settings)
    return TestClient(app)


def test_health_endpoints(client):
    """Test health check endpoints"""
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_metrics_endpoint(client):
    """Test metrics endpoint"""
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "voiceforge_templates_created_total" in response.text
    assert "voiceforge_templates_used_total" in response.text


def test_list_templates(client):
    """Test listing all templates"""
    response = client.get("/v1/templates")
    assert response.status_code == 200
    
    data = response.json()
    assert "count" in data
    assert "templates" in data
    assert data["count"] > 0
    assert len(data["templates"]) == data["count"]


def test_list_templates_by_category(client):
    """Test filtering templates by category"""
    response = client.get("/v1/templates?category=support")
    assert response.status_code == 200
    
    data = response.json()
    assert "templates" in data
    
    # All templates should be in support category
    for template in data["templates"]:
        assert template["category"] == "support"


def test_get_template(client):
    """Test getting a specific template"""
    response = client.get("/v1/templates/customer-support")
    assert response.status_code == 200
    
    data = response.json()
    assert data["template_id"] == "customer-support"
    assert "name" in data
    assert "description" in data
    assert "system_prompt" in data
    assert "starter_messages" in data
    assert "suggested_responses" in data


def test_get_nonexistent_template(client):
    """Test getting a template that doesn't exist"""
    response = client.get("/v1/templates/nonexistent-template")
    assert response.status_code == 404


def test_create_template(client):
    """Test creating a new template"""
    payload = {
        "name": "Test Template",
        "description": "A test template",
        "category": "test",
        "system_prompt": "You are a test assistant.",
        "starter_messages": ["Hello!", "How can I help?"],
        "suggested_responses": ["Sure!", "Let me check."],
        "voice_settings": {"speed": 1.0},
        "model_preferences": {"conversation": "personaplex-7b-v1"},
        "metadata": {"version": "1.0"},
        "is_public": True,
    }
    
    response = client.post("/v1/templates", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert "template_id" in data
    assert data["name"] == payload["name"]
    assert data["description"] == payload["description"]
    assert data["category"] == payload["category"]


def test_create_template_minimal(client):
    """Test creating a template with minimal fields"""
    payload = {
        "name": "Minimal Template",
        "description": "Minimal test",
        "category": "test",
        "system_prompt": "You are helpful.",
    }
    
    response = client.post("/v1/templates", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert data["name"] == payload["name"]
    assert data["starter_messages"] == []
    assert data["suggested_responses"] == []


def test_delete_template(client):
    """Test deleting a template"""
    # Create a template first
    payload = {
        "name": "Delete Me",
        "description": "Will be deleted",
        "category": "test",
        "system_prompt": "Test",
    }
    
    create_response = client.post("/v1/templates?owner=testuser", json=payload)
    assert create_response.status_code == 200
    template_id = create_response.json()["template_id"]
    
    # Delete it
    delete_response = client.delete(f"/v1/templates/{template_id}?owner=testuser")
    assert delete_response.status_code == 200
    assert delete_response.json()["ok"] is True


def test_delete_template_unauthorized(client):
    """Test deleting a template with wrong owner"""
    # Create a template
    payload = {
        "name": "Protected Template",
        "description": "Cannot delete",
        "category": "test",
        "system_prompt": "Test",
    }
    
    create_response = client.post("/v1/templates?owner=owner1", json=payload)
    template_id = create_response.json()["template_id"]
    
    # Try to delete with different owner
    delete_response = client.delete(f"/v1/templates/{template_id}?owner=owner2")
    assert delete_response.status_code == 404


def test_list_categories(client):
    """Test listing template categories"""
    response = client.get("/v1/templates/categories")
    assert response.status_code == 200
    
    data = response.json()
    assert "categories" in data
    assert len(data["categories"]) > 0
    
    # Check category structure
    category = data["categories"][0]
    assert "id" in category
    assert "name" in category
    assert "icon" in category


def test_default_templates_exist(client):
    """Test that default templates are loaded"""
    response = client.get("/v1/templates")
    data = response.json()
    
    template_ids = [t["template_id"] for t in data["templates"]]
    
    # Check for some default templates
    assert "customer-support" in template_ids
    assert "sales-assistant" in template_ids
    assert "technical-expert" in template_ids


def test_template_metrics_update(client):
    """Test that metrics are updated"""
    # Get initial metrics
    response = client.get("/metrics")
    initial_metrics = response.text
    
    # Create a template
    payload = {
        "name": "Metrics Test",
        "description": "Test",
        "category": "test",
        "system_prompt": "Test",
    }
    client.post("/v1/templates", json=payload)
    
    # Get a template
    client.get("/v1/templates/customer-support")
    
    # Check metrics updated
    response = client.get("/metrics")
    updated_metrics = response.text
    assert updated_metrics != initial_metrics


def test_template_validation(client):
    """Test template validation"""
    # Missing required fields
    payload = {
        "name": "Invalid",
        # Missing description, category, system_prompt
    }
    
    response = client.post("/v1/templates", json=payload)
    assert response.status_code == 422


def test_template_with_complex_metadata(client):
    """Test template with complex metadata"""
    payload = {
        "name": "Complex Template",
        "description": "Has complex metadata",
        "category": "test",
        "system_prompt": "You are helpful.",
        "metadata": {
            "version": "2.0",
            "tags": ["test", "complex"],
            "author": "Test User",
            "nested": {
                "key": "value",
                "list": [1, 2, 3]
            }
        }
    }
    
    response = client.post("/v1/templates", json=payload)
    assert response.status_code == 200
    
    data = response.json()
    assert data["metadata"] == payload["metadata"]
