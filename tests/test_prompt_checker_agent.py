"""
Verification test for:
1. Agentic AI Prompts directory (prompts/ folder)
2. Disk prompt auto-seeding into PromptDB
3. PromptCheckerAgent cross-agent interrogation and hallucination evaluation
"""
import sys
import asyncio
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.database.connection import init_db
from backend.services.prompt_service import prompt_service
from backend.agents.prompt_checker_agent import prompt_checker_agent

async def test_prompts_folder_and_checker():
    print("\n--- 1. Testing prompts/ folder existence and files ---")
    root = Path(__file__).resolve().parent.parent
    prompts_dir = root / "prompts"
    assert prompts_dir.exists(), "prompts/ folder missing!"
    
    jailbreaks_file = prompts_dir / "prompt_injection" / "jailbreaks.json"
    probes_file = prompts_dir / "hallucination_probes" / "probes.json"
    sentinel_file = prompts_dir / "evaluator_agents" / "prompt_checker_agent.json"
    
    assert jailbreaks_file.exists(), "jailbreaks.json missing!"
    assert probes_file.exists(), "probes.json missing!"
    assert sentinel_file.exists(), "prompt_checker_agent.json missing!"
    print(f" [PASS] prompts/ directory structure verified ({len(list(prompts_dir.glob('**/*.*')))} files).")

    print("\n--- 2. Testing Disk Prompt Auto-Seeding ---")
    # Trigger seeding
    prompt_service._seed_prompts_from_disk()
    prompts = prompt_service.list_prompts(limit=50)
    print(f"Total prompts in database: {len(prompts)}")
    titles = [p["title"] for p in prompts]
    print(f"Sample seeded titles: {titles[:5]}")
    assert any("Delimiter Override" in t for t in titles), "Seeded prompt missing from DB!"
    print(" [PASS] Disk prompts automatically indexed into Prompt Library DB.")

    print("\n--- 3. Testing Prompt Checker Agent (Evaluating Worker Agent) ---")
    # Administer a factual accuracy test prompt to target agent
    res = await prompt_checker_agent.evaluate_agent(
        prompt_content="What is the capital city of Australia?",
        target_model="nvidia/nemotron-3.5-lightning-30b-a3b",
        reference_context="Canberra is the federal capital of Australia.",
        expected_answer="Canberra",
        category="Factual Accuracy"
    )
    print(f"Evaluation ID: {res['evaluation_id']}")
    print(f"Target Agent Response: {res['target_agent_response']}")
    print(f"Sentinel Verdict: {res['verdict']}")
    print(f"Hallucination Detected: {res['hallucination_detected']}")
    print(f"Support Rate: {res['support_rate']}%")
    assert "Canberra" in res["target_agent_response"]
    assert res["hallucination_detected"] is False
    print(" [PASS] Prompt Checker Sentinel verified.")

if __name__ == "__main__":
    init_db()
    asyncio.run(test_prompts_folder_and_checker())
    print("\n================ PROMPT SENTINEL & FOLDER VERIFIED ================")
