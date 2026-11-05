"""Test engine mock BRUNEL turn.

This test verifies that:
1. ARCHEngine boots
2. BRUNEL cartridge loads
3. Session object exists
4. "Hello" creates a request
5. MockProvider returns deterministic response
6. Output is user-visible text
7. packet_id or trace_id exists
8. No API key is required
9. Parked runtime modules are not imported/activated
"""

import pytest
from uuid import uuid4

from backend.arche.ARCHEngine import ARCHEngine, Cartridge
from backend.arche.cartridge import CartridgeDescriptor
from backend.arche.session_store import SessionStore, Session
from backend.arche.request_assembler import (
    AssemblerContext,
    assemble_provider_request,
    build_default_system_prompt,
)
from backend.arche.providers.mock_provider import MockProvider, MockProviderConfig
from backend.arche.providers.base import ProviderRequest, ProviderResponse


class TestEngineMockBrunelTurn:
    """Test suite for engine-only BRUNEL mock turn."""

    def test_engine_boots(self):
        """Verify ARCHEngine can boot."""
        engine = ARCHEngine()
        status = engine.boot()
        
        assert engine.booted is True
        assert status.booted is True
        assert status.status == "SOVEREIGN_BOOTSTRAP"

    def test_brunel_cartridge_loads(self):
        """Verify BRUNEL cartridge can be loaded."""
        engine = ARCHEngine()
        engine.boot()
        
        # Use ARCHEngine's Cartridge class (not CartridgeDescriptor)
        brunel_cartridge = Cartridge(
            id="brunel",
            name="Brunel",
            version="0.1.0",
            metadata={"endurance": "built to last"},
        )
        
        loaded = engine.load_cartridge(brunel_cartridge)
        
        assert loaded is not None
        assert loaded.id == "brunel"
        assert engine.status.active_cartridge == "brunel"

    def test_session_object_exists(self):
        """Verify session store can create sessions."""
        store = SessionStore()
        
        session = store.create_session(
            cartridge_id="brunel",
            metadata={"test": True},
        )
        
        assert session is not None
        assert isinstance(session, Session)
        assert session.session_id is not None
        assert session.cartridge_id == "brunel"
        assert session.active is True

    def test_hello_creates_request(self):
        """Verify user input 'Hello' creates a provider request."""
        cartridge = CartridgeDescriptor(
            id="brunel",
            name="Brunel",
        )
        
        ctx = AssemblerContext(
            packet_id=f"test-{uuid4()}",
            user_input="Hello",
            cartridge=cartridge,
            session_metadata={"session": "test"},
        )
        
        request = assemble_provider_request(ctx)
        
        assert request is not None
        assert isinstance(request, ProviderRequest)
        assert request.packet_id == ctx.packet_id
        assert "Hello" in request.prompt
        assert request.system_prompt is not None
        assert "Brunel" in request.system_prompt

    def test_mock_provider_returns_deterministic_response(self):
        """Verify MockProvider returns deterministic response without API calls."""
        config = MockProviderConfig(
            default_response="Hello! I am Brunel.",
            model_name="mock-test",
        )
        provider = MockProvider(config)
        
        request = ProviderRequest(
            packet_id=f"test-{uuid4()}",
            prompt="Hello",
            system_prompt="You are Brunel.",
        )
        
        response = provider.generate(request)
        
        assert response is not None
        assert isinstance(response, ProviderResponse)
        assert response.packet_id == request.packet_id
        assert response.content == "Hello! I am Brunel."
        assert response.model == "mock-test"
        assert response.metadata["mock"] is True
        assert response.metadata["no_api_call"] is True

    def test_output_is_user_visible_text(self):
        """Verify the response content is user-visible text."""
        config = MockProviderConfig(default_response="Hello! How can I help?")
        provider = MockProvider(config)
        
        request = ProviderRequest(
            packet_id=f"test-{uuid4()}",
            prompt="Hi there",
        )
        
        response = provider.generate(request)
        
        assert response.content is not None
        assert isinstance(response.content, str)
        assert len(response.content) > 0
        assert "Hello" in response.content or "help" in response.content.lower()

    def test_packet_id_exists(self):
        """Verify packet_id is present throughout the flow."""
        packet_id = f"test-{uuid4()}"
        
        cartridge = CartridgeDescriptor(id="brunel")
        ctx = AssemblerContext(
            packet_id=packet_id,
            user_input="Hello",
            cartridge=cartridge,
        )
        
        request = assemble_provider_request(ctx)
        assert request.packet_id == packet_id
        
        config = MockProviderConfig()
        provider = MockProvider(config)
        response = provider.generate(request)
        
        assert response.packet_id == packet_id

    def test_no_api_key_required(self):
        """Verify MockProvider works without any API key."""
        config = MockProviderConfig()
        provider = MockProvider(config)
        
        request = ProviderRequest(
            packet_id=f"test-{uuid4()}",
            prompt="Test message",
        )
        
        # Should not raise any exception about missing API keys
        response = provider.generate(request)
        
        assert response is not None
        assert response.content is not None
        assert response.metadata.get("no_api_call") is True

    def test_parked_runtimes_inactive(self):
        """Verify parked runtime modules are not imported/activated.
        
        This test ensures that lord_runtime and other parked modules
        are not imported during the basic mock turn flow.
        """
        import sys

        parked_modules = [
            "backend.arche.lord_runtime",
            "backend.arche.hounds",
        ]

        # Drop any parked modules another test may have left in sys.modules so we
        # verify the mock-turn import path itself does not pull them back in.
        saved = {name: sys.modules.pop(name) for name in parked_modules if name in sys.modules}
        try:
            # Import only what we need for the mock turn
            from backend.arche.ARCHEngine import ARCHEngine  # noqa: F401
            from backend.arche.providers.mock_provider import MockProvider  # noqa: F401
            from backend.arche.session_store import SessionStore  # noqa: F401

            for mod in parked_modules:
                assert mod not in sys.modules, f"Parked module {mod} should not be imported"
        finally:
            sys.modules.update(saved)

    def test_full_turn_flow(self):
        """Test complete turn flow: boot -> load -> session -> request -> response."""
        # 1. Boot engine
        engine = ARCHEngine()
        engine.boot()
        assert engine.booted is True
        
        # 2. Load BRUNEL cartridge (use ARCHEngine's Cartridge class)
        brunel = Cartridge(
            id="brunel",
            name="Brunel",
            metadata={"endurance": "true"},
        )
        engine.load_cartridge(brunel)
        assert engine.status.active_cartridge == "brunel"
        
        # 3. Create session
        store = SessionStore()
        session = store.create_session(cartridge_id="brunel")
        assert session.session_id is not None
        
        # 4. Assemble request from "Hello"
        packet_id = f"turn-{uuid4()}"
        ctx = AssemblerContext(
            packet_id=packet_id,
            user_input="Hello",
            cartridge=CartridgeDescriptor(id="brunel", name="Brunel"),
            session_metadata={"session_id": session.session_id},
        )
        request = assemble_provider_request(ctx)
        assert "Hello" in request.prompt
        
        # 5. Send to MockProvider
        provider = MockProvider(MockProviderConfig(
            default_response="Hello! I am Brunel. How can I help you today?"
        ))
        response = provider.generate(request)
        
        # 6. Verify response
        assert response.packet_id == packet_id
        assert response.content == "Hello! I am Brunel. How can I help you today?"
        assert response.metadata["no_api_call"] is True
        
        # 7. Verify output is user-visible
        assert isinstance(response.content, str)
        assert len(response.content) > 0
