"""
Tests for Darwin Debate Pattern Integration

Run with: pytest tests/debate/test_debate_integration.py -v
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))


def test_complexity_router_recognizes_debate():
    """Test that complexity router classifies debate as premium."""
    from darwin.routing.complexity import classify_subtask, PREMIUM
    
    # Test debate capability with various descriptions
    test_cases = [
        ("Debate whether to adopt microservices", "debate", "text", 0),
        ("Argument for and against migrating to cloud", "debate", "text", 0),
        ("Judge should evaluate both sides", "debate", "text", 0),
        ("Complex reasoning task with debate", "debate", "text", 2),
    ]
    
    for desc, cap, artifact, deps in test_cases:
        tier = classify_subtask(desc, cap, artifact, deps)
        assert tier == PREMIUM, f"Expected PREMIUM for '{desc}', got {tier}"
    
    print("[OK] complexity router recognizes debate as premium")


def test_reasoning_heavy_capabilities_includes_debate():
    """Test that debate is in REASONING_HEAVY_CAPABILITIES."""
    from darwin.routing.complexity import _REASONING_HEAVY_CAPABILITIES
    
    assert "debate" in _REASONING_HEAVY_CAPABILITIES
    print("[OK] debate in REASONING_HEAVY_CAPABILITIES")


def test_premium_keywords_includes_debate_terms():
    """Test that premium keywords include debate-related terms."""
    from darwin.routing.complexity import _PREMIUM_KEYWORDS
    
    test_terms = ["debate", "argument", "judge", "evaluate"]
    for term in test_terms:
        assert _PREMIUM_KEYWORDS.search(term), f"'{term}' not matched by premium keywords"
    
    print("[OK] premium keywords include debate terms")


def test_debate_module_imports():
    """Test that debate module can be imported."""
    from darwin import debate
    from darwin.debate import (
        DebateEngine,
        DebateConfig,
        DebateResult,
        create_debate_engine,
        quick_debate,
        DebateRunnable,
        DebateInput,
        DebateOutput,
        darwin_debate,
        DarwinDebateTool,
        create_debate_runnable,
        create_debate_tool,
        create_debate_pipeline,
    )
    
    print("[OK] debate module imports successfully")


def test_debate_config_creation():
    """Test DebateConfig creation with various options."""
    from darwin.debate import DebateConfig
    
    # Default config
    config = DebateConfig()
    assert config.max_rounds == 2
    assert config.proponent_tier == "premium"
    assert config.opponent_tier == "premium"
    assert config.judge_tier == "premium"
    
    # Custom config
    config = DebateConfig(
        proponent_agent="nvidia-llama4",
        opponent_agent="groq-gpt-oss-120b",
        judge_agent="nvidia-deepseek",
        max_rounds=3,
        proponent_temperature=0.7,
    )
    assert config.proponent_agent == "nvidia-llama4"
    assert config.max_rounds == 3
    assert config.proponent_temperature == 0.7
    
    # Invalid config
    try:
        DebateConfig(max_rounds=0)
        assert False, "Should have raised ValueError"
    except ValueError:
        pass
    
    print("[OK] DebateConfig creation works")


def test_agents_yaml_has_debate_capability():
    """Test that agents.yaml has debate capability on premium agents."""
    import yaml
    
    with open("config/agents.yaml") as f:
        cfg = yaml.safe_load(f)
    
    agents = cfg.get("agents", {})
    debate_agents = []
    
    for agent_id, info in agents.items():
        if "debate" in info.get("capabilities", []):
            debate_agents.append(agent_id)
    
    expected_agents = [
        "nvidia-llama4",
        "nvidia-deepseek",
        "openrouter-deepseek",
        "openrouter-nemotron-ultra",
        "groq-gpt-oss-120b",
    ]
    
    for agent in expected_agents:
        assert agent in debate_agents, f"Agent {agent} missing debate capability"
    
    print(f"[OK] agents with debate capability: {debate_agents}")


def test_debate_engine_creation():
    """Test DebateEngine creation with orchestrator."""
    from darwin.debate import DebateConfig, create_debate_engine
    from darwin.orchestrator.graph import build_darwin
    
    darwin = build_darwin("config/agents.yaml")
    
    # Test with specific agents
    engine = create_debate_engine(
        "Test proposition",
        proponent_agent="nvidia-llama4",
        opponent_agent="groq-gpt-oss-120b",
        judge_agent="nvidia-deepseek",
        max_rounds=2,
        orchestrator=darwin,
    )
    
    assert engine.proponent_spec.agent_id == "nvidia-llama4"
    assert engine.opponent_spec.agent_id == "groq-gpt-oss-120b"
    assert engine.judge_spec.agent_id == "nvidia-deepseek"
    assert engine.config.max_rounds == 2
    
    print("[OK] DebateEngine creation works")


def test_langchain_integration_imports():
    """Test LangChain integration imports."""
    from darwin.debate.langchain_integration import (
        DebateRunnable,
        DebateInput,
        DebateOutput,
        darwin_debate,
        DarwinDebateTool,
        create_debate_runnable,
        create_debate_tool,
        create_debate_pipeline,
    )
    
    print("[OK] LangChain integration imports work")


# Run tests
if __name__ == "__main__":
    print("Running Darwin Debate Integration Tests\n")
    
    test_complexity_router_recognizes_debate()
    test_reasoning_heavy_capabilities_includes_debate()
    test_premium_keywords_includes_debate_terms()
    test_debate_module_imports()
    test_debate_config_creation()
    test_agents_yaml_has_debate_capability()
    test_debate_engine_creation()
    test_langchain_integration_imports()
    
    print("\n[SUCCESS] All tests passed!")