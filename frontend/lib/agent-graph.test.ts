import { describe, expect, it } from "vitest";

import type { ActivityEntry } from "@/lib/api";
import { graphStatus } from "@/lib/agent-graph";

/** Build activity entries the way useChatStream records them: an event plus a timestamp. */
function entries(...events: ActivityEntry["event"][]): ActivityEntry[] {
  return events.map((event) => ({ at: "2026-12-01T10:00:00Z", event }));
}

const step = (agent: string, title = "Working"): ActivityEntry["event"] => ({
  type: "agent_step",
  step_id: `${agent}-${title}`,
  agent,
  status: "completed",
  title,
  detail: null,
});

describe("graphStatus", () => {
  it("lights up each agent in order and records the hops between them", () => {
    const status = graphStatus(entries(step("memory"), step("router"), step("planner")), true, false);
    expect([...status.visited]).toEqual(["memory", "router", "planner"]);
    expect([...status.edges]).toEqual(["memory>router", "router>planner"]);
    expect(status.active).toBe("planner");
    expect(status.lastEdge).toBe("router>planner");
  });

  it("routes a handoff through the planner", () => {
    const status = graphStatus(entries(step("router"), step("planner", "Handoff to researcher")), true, false);
    expect(status.edges.has("router>planner")).toBe(true);
    expect(status.edges.has("planner>researcher")).toBe(true);
    expect(status.active).toBe("researcher");
  });

  it("makes the human the active node while an approval is waiting", () => {
    const approval: ActivityEntry["event"] = {
      type: "approval_request",
      approval_id: "a1",
      tool_name: "create_ticket",
      summary: "Open an IT ticket",
      payload: {},
    };
    const status = graphStatus(entries(step("action"), approval), true, true);
    expect(status.active).toBe("you");
    expect(status.edges.has("action>you")).toBe(true);
  });

  it("draws the same picture for a finished turn, with nothing animated", () => {
    const events = entries(step("memory"), step("router"), step("planner"));
    const finished = graphStatus(events, false, false);
    expect(finished.active).toBeNull();
    expect(finished.lastEdge).toBeNull();
    expect([...finished.visited]).toEqual([...graphStatus(events, true, false).visited]);
  });
});
