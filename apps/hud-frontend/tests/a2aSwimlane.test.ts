import { describe, it, expect } from "vitest";
import {
  formatArtifactUriLabel,
  groupA2AMessagesByThread,
  resolveRevertError,
  resolveRevertFeedback,
} from "../src/components/A2ASwimlaneTimeline";
import { normalizeAstSliceResponse } from "../src/components/views/ProjectsView";

describe("A2A swimlane grouping", () => {
  it("groups messages by thread_id and orders hops ascending", () => {
    const grouped = groupA2AMessagesByThread([
      {
        msg_id: "m2",
        thread_id: "t1",
        from_agent: "claude-code",
        to_agent: "homelab-qwen-35b",
        performative: "CRITIQUE",
        payload: { summary: "Check diff", artifact_uris: [] },
        guardrails: { hop_count: 2, max_hops: 4, remaining_token_budget: 9000 },
        created_at: "2026-12-12T10:02:00Z",
      },
      {
        msg_id: "m1",
        thread_id: "t1",
        from_agent: "homelab-qwen-35b",
        to_agent: "claude-code",
        performative: "ARTIFACT_HANDOFF",
        payload: { summary: "AST slice", artifact_uris: ["workspace://artifacts/t1/ast_slice.json"] },
        guardrails: { hop_count: 1, max_hops: 4, remaining_token_budget: 12000 },
        created_at: "2026-12-12T10:01:00Z",
      },
    ]);
    expect(grouped["t1"].map((m) => m.msg_id)).toEqual(["m1", "m2"]);
  });

  it("separates multiple threads and extracts concise artifact labels", () => {
    const grouped = groupA2AMessagesByThread([
      {
        msg_id: "m3",
        thread_id: "t2",
        from_agent: "hud-operator",
        to_agent: "claude-code",
        performative: "DELEGATE",
        payload: { summary: "Refactor auth", artifact_uris: [] },
        guardrails: { hop_count: 1, max_hops: 4, remaining_token_budget: 15000 },
        created_at: "2026-12-12T10:05:00Z",
      },
      {
        msg_id: "m1",
        thread_id: "t1",
        from_agent: "homelab-qwen-35b",
        to_agent: "claude-code",
        performative: "ESCALATE",
        payload: { summary: "Blocked on tier-2", artifact_uris: [] },
        guardrails: { hop_count: 1, max_hops: 4, remaining_token_budget: 8000 },
        created_at: "2026-12-12T10:01:00Z",
      },
    ]);
    expect(Object.keys(grouped).sort()).toEqual(["t1", "t2"]);
    expect(formatArtifactUriLabel("workspace://artifacts/t1/ast_slice.json")).toBe("ast_slice.json");
    expect(formatArtifactUriLabel("workspace://artifacts/t1/")).toBe("t1");
  });

  it("distinguishes failed and rejected thread reverts from success feedback", () => {
    expect(resolveRevertFeedback({ success: false, error: "Git conflict" })).toEqual({
      ok: false,
      message: "Git conflict",
    });
    expect(resolveRevertFeedback({ success: false })).toEqual({
      ok: false,
      message: "Revert failed",
    });
    expect(resolveRevertFeedback({ success: true, summary: "Restored 2 files" })).toEqual({
      ok: true,
      message: "Restored 2 files",
    });
    expect(resolveRevertError(new Error("Daemon offline"))).toEqual({
      ok: false,
      message: "Daemon offline",
    });
  });

  it("normalizes AST slice error payloads with omitted symbols safely", () => {
    const failed = normalizeAstSliceResponse({
      success: false,
      compressed_code: "def broken(:",
    });
    expect(failed.error).toBe("AST context slice failed (syntax or parser error).");
    expect(failed.result).toEqual({
      success: false,
      symbols: [],
      compressed_code: "def broken(:",
      original_length: undefined,
      compressed_length: undefined,
      compression_ratio_pct: undefined,
      error: undefined,
    });

    const succeeded = normalizeAstSliceResponse({
      success: true,
      symbols: ["ContextRouter"],
      compressed_code: "class ContextRouter: ...",
      compression_ratio_pct: 65,
    });
    expect(succeeded.error).toBeNull();
    expect(succeeded.result?.symbols).toEqual(["ContextRouter"]);
  });
});
