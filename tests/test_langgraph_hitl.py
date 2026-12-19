"""Integration test for LangGraph interrupt() pause-and-resume cycle with Command(resume=...)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from langgraph.types import Command
from sqlalchemy import select

from backend.app.db.models import PurchaseOrder
from backend.app.db.session import db_manager
from backend.app.graph.workflow import build_stockpulse_graph
from data.seed_qcom import seed_database


async def test_langgraph_hitl_interrupt_and_resume(tmp_path: Path) -> None:
    """Graph pauses at hitl_approval_gate on >₹50k PO and commits edited qty on Command(resume=...)."""
    db_path = tmp_path / "hitl_test.db"
    await db_manager.initialize(f"sqlite+aiosqlite:///{db_path}")
    try:
        assert db_manager.session_factory is not None
        async with db_manager.session_factory() as session:
            await seed_database(session, force=True)

        graph = build_stockpulse_graph(db_manager.checkpointer)
        thread_id = "test-hitl-thread-001"
        config: dict[str, Any] = {"configurable": {"thread_id": thread_id}}

        initial_state: dict[str, Any] = {
            "run_id": "RUN-TEST-01",
            "thread_id": thread_id,
            "target_stores": ["BLR-KRM-01"],
            "target_skus": ["SKU-COLA-ZERO", "SKU-MILK-500"],
            "covariate_overrides": {"is_match_night": True, "rain_mm": 6.0},
            "anomalies": [],
            "historical_incidents": [],
            "forecasts": [],
            "audit_log": [],
        }

        await graph.ainvoke(initial_state, config)

        # Verify graph paused at interrupt()
        snapshot = await graph.aget_state(config)
        assert snapshot.values.get("requires_hitl") is True
        pending_interrupts = [
            intr
            for task in (snapshot.tasks or ())
            for intr in (getattr(task, "interrupts", ()) or ())
        ]
        assert len(pending_interrupts) == 1
        interrupt_payload = pending_interrupts[0].value
        escalated = interrupt_payload["escalated_pos"]
        assert len(escalated) >= 1

        # Build human EDIT decision for the first escalated PO
        target_po = escalated[0]
        edited_qty = max(10, target_po["recommended_qty"] - 15)
        resume_payload = {
            "reviewer": "Test Ops Lead",
            "decisions": [
                {
                    "po_id": target_po["po_id"],
                    "action": "EDIT",
                    "approved_qty": edited_qty,
                }
            ],
        }

        final_state = await graph.ainvoke(Command(resume=resume_payload), config)
        committed = final_state["draft_pos"]
        assert any(
            po["po_id"] == target_po["po_id"]
            and po["approved_qty"] == edited_qty
            and po["status"] == "MODIFIED_APPROVED"
            for po in committed
        )

        # Verify persistence in database
        async with db_manager.session_factory() as session:
            saved = (
                await session.execute(
                    select(PurchaseOrder).where(PurchaseOrder.po_id == target_po["po_id"])
                )
            ).scalar_one()
            assert saved.approved_qty == edited_qty
            assert saved.status == "MODIFIED_APPROVED"
    finally:
        await db_manager.close()
