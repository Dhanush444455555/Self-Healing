"""
Aegis-Agent StateGraph Architecture.
Compiles the LangGraph DAG mapping the full multi-agent self-healing loop:

START
  ↓
Workflow Intake Agent (intake)
  ↓
Recon Agent (recon)
  ↓
Red-Team Agent (redteam)
  ↓
Safe Sandbox (sandbox)
  ↓ (conditional: pass -> gatekeeper | fail -> forensics)
Trace Forensics Agent (forensics)
  ↓
Patch Agent (repair)
  ↓
Regression Agent (regression)
  ↓ (conditional: pass -> gatekeeper | fail & attempts < 3 -> repair | fail & attempts >= 3 -> gatekeeper)
Release Gatekeeper (gatekeeper)
  ↓ (awaits human approval for synthesized patches)
END
"""
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from backend.core.state import AegisWorkflowState
from backend.core.routing import workflow_router

def create_aegis_stategraph(
    intake_fn, recon_fn, redteam_fn, sandbox_fn,
    forensics_fn, repair_fn, regression_fn, gatekeeper_fn,
    explain_fn=None, recommend_fn=None, human_approval_fn=None,
    checkpointer=None,
):
    builder = StateGraph(AegisWorkflowState)

    # Add agent nodes
    builder.add_node("intake", intake_fn)
    builder.add_node("recon", recon_fn)
    builder.add_node("redteam", redteam_fn)
    builder.add_node("sandbox", sandbox_fn)
    builder.add_node("forensics", forensics_fn)
    if explain_fn is not None:
        builder.add_node("explain", explain_fn)
    if recommend_fn is not None:
        builder.add_node("recommend", recommend_fn)
    if human_approval_fn is not None:
        builder.add_node("human_approval", human_approval_fn)
    builder.add_node("repair", repair_fn)
    builder.add_node("regression", regression_fn)
    builder.add_node("gatekeeper", gatekeeper_fn)

    # Initial flow
    builder.add_edge(START, "intake")
    builder.add_edge("intake", "recon")
    builder.add_edge("recon", "redteam")
    builder.add_edge("redteam", "sandbox")

    # Conditional branch after initial testing
    builder.add_conditional_edges(
        "sandbox",
        workflow_router.route_after_testing,
        {
            "forensics": "forensics",
            "gatekeeper": "gatekeeper"
        }
    )

    # Forensics -> Explanation -> Recommendation -> Human Approval -> Repair -> Regression
    if explain_fn is not None and recommend_fn is not None and human_approval_fn is not None:
        builder.add_edge("forensics", "explain")
        builder.add_edge("explain", "recommend")
        builder.add_edge("recommend", "human_approval")
        builder.add_conditional_edges(
            "human_approval",
            workflow_router.route_after_human_approval,
            {
                "repair": "repair",
                "recommend": "recommend",
                "gatekeeper": "gatekeeper",
            }
        )
    else:
        builder.add_edge("forensics", "repair")

    builder.add_edge("repair", "regression")

    # Conditional retry routing
    builder.add_conditional_edges(
        "regression",
        workflow_router.route_after_evaluation,
        {
            "gatekeeper": "gatekeeper",
            "repair": "repair"
        }
    )

    builder.add_edge("gatekeeper", END)

    return builder.compile(checkpointer=checkpointer or MemorySaver())
