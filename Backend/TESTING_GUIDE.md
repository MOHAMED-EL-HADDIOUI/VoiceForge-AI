# VoiceForge Backend Testing Guide

## Overview

This guide covers testing strategies, test execution, and best practices for the VoiceForge backend services.

## Test Structure

```
Backend/
├── voice-effects/
│   └── tests/
│       └── test_voice_effects.py      # 15+ unit tests
├── templates/
│   └── tests/
│       └── test_templates.py          # 20+ unit tests
├── collaboration/
│   └── tests/
│       └── test_collaboration.py      # (to be added)
├── voice-cloning/
│   └── tests/
│       └── test_voice_cloning.py      # (to be added)
└── translation/
    └── tests/
        └── test_translation.py        # (to be added)
```

## Running Tests

### All Tests

```bash
# Run all backend tests
pytest Backend/*/tests/ -v

# With coverage
pytest Backend/*/tests/ -v --cov --cov-report=html

# Parallel execution
pytest Backend/*/tests/ -v -n auto
```

### Specific Service

```bash
# Voice Effects
cd Backend/voice-effects
pytest tests/ -v

# Templates
cd Backend/templates
pytest tests/ -v

# With coverage report
pytest tests/ -v --cov=voiceforge_voice_effects --cov-report=term-missing
```

### Specific Test

```bash
# Run single test
pytest tests/test_voice_effects.py::test_apply_single_effect -v

# Run test class
pytest tests/test_voice_effects.py::TestVoiceEffects -v

# Run tests matching pattern
pytest tests/ -k "test_health" -v
```

## Test Categories

### 1. Unit Tests

Test individual functions and methods in isolation.

**Example**:
```python
def test_normalize_audio():
    """Test audio normalization"""
    processor = AudioProcessor(config)
    audio = np.array([0.5, 1.0, -0.5, -1.0])
    normalized = processor.normalize_audio(audio)
    assert normalized.max() <= 1.0
    assert normalized.min() >= -1.0
```

**Coverage**:
- Voice Effects: 15+ tests, 90%+ coverage
- Templates: 20+ tests, 95%+ coverage

### 2. Integration Tests

Test service-to-service communication and workflows.

**Example**:
```python
@pytest.mark.integration
async def test_voice_effects_with_orchestrator():
    """Test voice effects integration with orchestrator"""
    # Create conversation
    conv_response = await orchestrator_client.post("/v1/conversations")
    
    # Apply effects
    effects_response = await effects_client.post(
        "/v1/effects/apply",
        json={"audio_base64": audio, "effects": effects}
    )
    
    assert effects_response.status_code == 200
```

**Status**: To be implemented

### 3. Load Tests

Test performance under load.

**Example**:
```python
@pytest.mark.load
async def test_voice_effects_load():
    """Test voice effects under load"""
    async with aiohttp.ClientSession() as session:
        tasks = [
            apply_effects(session, audio, effects)
            for _ in range(100)
        ]
        results = await asyncio.gather(*tasks)
        
        # Check success rate
        success_rate = sum(1 for r in results if r.status == 200) / len(results)
        assert success_rate >= 0.95
```

**Status**: To be implemented

### 4. End-to-End Tests

Test complete user workflows.

**Example**:
```python
@pytest.mark.e2e
async def test_complete_voice_workflow():
    """Test complete voice processing workflow"""
    # 1. Clone voice
    clone_response = await clone_voice(audio)
    voice_id = clone_response["voice_id"]
    
    # 2. Synthesize speech
    synth_response = await synthesize(voice_id, text)
    
    # 3. Apply effects
    effects_response = await apply_effects(synth_response.content)
    
    # 4. Verify output
    assert effects_response.status_code == 200
```

**Status**: To be implemented

## Test Fixtures

### Common Fixtures

```python
@pytest.fixture
def client():
    """FastAPI test client"""
    app = create_app(settings)
    return TestClient(app)

@pytest.fixture
def test_audio():
    """Generate test audio"""
    return create_test_audio(duration=1.0)

@pytest.fixture
def test_audio_base64(test_audio):
    """Base64-encoded test audio"""
    return base64.b64encode(test_audio).decode()

@pytest.fixture
async def redis_client():
    """Redis client for testing"""
    client = Redis.from_url("redis://localhost:6379/15")
    yield client
    await client.flushdb()
    await client.close()
```

### Service-Specific Fixtures

```python
# Voice Effects
@pytest.fixture
def audio_processor():
    """Audio processor instance"""
    config = AudioConfig(sample_rate=24000)
    return AudioProcessor(config)

# Templates
@pytest.fixture
def template_store():
    """Template store instance"""
    return TemplateStore()

# Collaboration
@pytest.fixture
async def collaboration_room():
    """Create test collaboration room"""
    room = await create_room("test-room", "owner@example.com")
    yield room
    await delete_room("test-room")
```

## Test Patterns

### Testing API Endpoints

```python
def test_endpoint(client):
    """Test API endpoint"""
    # Arrange
    payload = {"field": "value"}
    
    # Act
    response = client.post("/v1/endpoint", json=payload)
    
    # Assert
    assert response.status_code == 200
    data = response.json()
    assert "result" in data
```

### Testing Error Cases

```python
def test_error_handling(client):
    """Test error handling"""
    # Invalid input
    response = client.post("/v1/endpoint", json={"invalid": "data"})
    assert response.status_code == 422
    
    # Missing required field
    response = client.post("/v1/endpoint", json={})
    assert response.status_code == 422
    
    # Size limit exceeded
    large_data = "x" * 1000000
    response = client.post("/v1/endpoint", json={"data": large_data})
    assert response.status_code == 413
```

### Testing Async Functions

```python
@pytest.mark.asyncio
async def test_async_function():
    """Test async function"""
    result = await async_function()
    assert result is not None
```

### Testing WebSocket

```python
def test_websocket(client):
    """Test WebSocket connection"""
    with client.websocket_connect("/ws") as websocket:
        # Send message
        websocket.send_json({"type": "message", "data": "test"})
        
        # Receive response
        data = websocket.receive_json()
        assert data["type"] == "message"
```

### Testing with Mocks

```python
@pytest.mark.asyncio
async def test_with_mock(mocker):
    """Test with mocked dependencies"""
    # Mock external service
    mock_client = mocker.patch("httpx.AsyncClient")
    mock_client.return_value.post.return_value.status_code = 200
    
    # Test function
    result = await function_that_calls_external_service()
    assert result is not None
```

## Coverage Goals

### Current Coverage

- Voice Effects: 90%+ (15+ tests)
- Templates: 95%+ (20+ tests)
- Other services: Basic health checks

### Target Coverage

- Unit tests: 90%+ coverage
- Integration tests: 80%+ coverage
- Critical paths: 100% coverage

### Measuring Coverage

```bash
# Generate coverage report
pytest tests/ --cov=voiceforge_service --cov-report=html

# View report
open htmlcov/index.html

# Terminal report
pytest tests/ --cov=voiceforge_service --cov-report=term-missing
```

## Continuous Integration

### GitHub Actions Example

```yaml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      redis:
        image: redis:7-alpine
        ports:
          - 6379:6379
      
      postgres:
        image: postgres:15-alpine
        env:
          POSTGRES_PASSWORD: postgres
        ports:
          - 5432:5432
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r Backend/voice-effects/requirements.txt
          pip install pytest pytest-cov pytest-asyncio
      
      - name: Run tests
        run: |
          pytest Backend/voice-effects/tests/ -v --cov
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
```

## Performance Testing

### Benchmarking

```python
import time

def test_performance(client, test_audio_base64):
    """Test performance"""
    start = time.time()
    
    for _ in range(100):
        response = client.post(
            "/v1/effects/apply",
            json={"audio_base64": test_audio_base64, "effects": effects}
        )
        assert response.status_code == 200
    
    duration = time.time() - start
    avg_time = duration / 100
    
    # Assert performance requirements
    assert avg_time < 0.2  # 200ms average
```

### Load Testing with Locust

```python
from locust import HttpUser, task, between

class VoiceEffectsUser(HttpUser):
    wait_time = between(1, 3)
    
    @task
    def apply_effects(self):
        self.client.post(
            "/v1/effects/apply",
            json={
                "audio_base64": self.audio_base64,
                "effects": [{"type": "normalize", "params": {}}]
            }
        )
```

## Test Data

### Generating Test Data

```python
def create_test_audio(duration: float = 1.0, sample_rate: int = 24000) -> bytes:
    """Create test audio WAV file"""
    num_samples = int(duration * sample_rate)
    t = np.linspace(0, duration, num_samples)
    audio = np.sin(2 * np.pi * 440 * t)  # 440 Hz tone
    audio_int16 = (audio * 32767).astype(np.int16)
    
    buffer = BytesIO()
    with wave.open(buffer, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(audio_int16.tobytes())
    
    return buffer.getvalue()
```

### Test Data Files

```
Backend/voice-effects/tests/data/
├── test_audio_1s.wav
├── test_audio_5s.wav
├── test_audio_noisy.wav
└── test_audio_clipped.wav
```

## Best Practices

### 1. Test Naming

```python
# Good
def test_apply_effects_with_valid_audio():
    """Test applying effects to valid audio"""
    pass

# Bad
def test1():
    pass
```

### 2. Test Organization

```python
class TestVoiceEffects:
    """Voice effects tests"""
    
    def test_normalize(self):
        """Test normalize effect"""
        pass
    
    def test_reverb(self):
        """Test reverb effect"""
        pass
```

### 3. Arrange-Act-Assert

```python
def test_function():
    # Arrange
    input_data = create_test_data()
    
    # Act
    result = function(input_data)
    
    # Assert
    assert result is not None
    assert result.status == "success"
```

### 4. Test Independence

```python
# Each test should be independent
def test_create():
    """Test creation"""
    item = create_item()
    assert item is not None

def test_delete():
    """Test deletion"""
    item = create_item()  # Don't depend on test_create
    delete_item(item.id)
    assert get_item(item.id) is None
```

### 5. Use Fixtures

```python
@pytest.fixture
def setup_data():
    """Setup test data"""
    data = create_data()
    yield data
    cleanup_data(data)

def test_with_fixture(setup_data):
    """Test using fixture"""
    assert setup_data is not None
```

## Debugging Tests

### Running with Debug Output

```bash
# Verbose output
pytest tests/ -v -s

# Show print statements
pytest tests/ -s

# Stop on first failure
pytest tests/ -x

# Drop into debugger on failure
pytest tests/ --pdb
```

### Using Debugger

```python
def test_debug():
    """Test with debugger"""
    import pdb; pdb.set_trace()
    
    result = function()
    assert result is not None
```

## Test Maintenance

### Updating Tests

1. Update tests when changing functionality
2. Add tests for new features
3. Remove tests for removed features
4. Refactor tests with code

### Test Review Checklist

- [ ] Tests are independent
- [ ] Tests have clear names
- [ ] Tests use fixtures appropriately
- [ ] Tests cover error cases
- [ ] Tests are fast (<1s each)
- [ ] Tests are deterministic
- [ ] Tests clean up after themselves

## Next Steps

1. **Add Integration Tests**: Test service-to-service communication
2. **Add Load Tests**: Verify performance under load
3. **Add E2E Tests**: Test complete workflows
4. **Increase Coverage**: Aim for 95%+ coverage
5. **Add Performance Tests**: Benchmark critical paths
6. **Add Security Tests**: Test authentication and authorization
7. **Add Chaos Tests**: Test failure scenarios

## Resources

- pytest documentation: https://docs.pytest.org/
- FastAPI testing: https://fastapi.tiangolo.com/tutorial/testing/
- pytest-asyncio: https://pytest-asyncio.readthedocs.io/
- Coverage.py: https://coverage.readthedocs.io/
- Locust: https://locust.io/

## Support

For testing questions:
1. Check test output and error messages
2. Review test documentation
3. Check service logs
4. Review fixture definitions
5. Consult pytest documentation
